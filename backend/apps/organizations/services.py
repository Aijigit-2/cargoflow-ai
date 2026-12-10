"""Business rules for organizations, members and invitations."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError

from apps.audit.services import Action, record

from .models import Counter, Invitation, Membership, Organization, Role

User = get_user_model()

INVITATION_TTL = timedelta(days=7)
ASSIGNABLE_STAFF_ROLES = {Role.OWNER, Role.MANAGER, Role.WAREHOUSE, Role.DISPATCHER}


def _unique_slug(name: str) -> str:
    base = slugify(name)[:40] or "org"
    while True:
        slug = f"{base}-{secrets.token_hex(3)}"
        if not Organization.objects.filter(slug=slug).exists():
            return slug


@transaction.atomic
def create_organization_with_owner(*, owner, name: str, country: str) -> Organization:
    organization = Organization.objects.create(name=name.strip(), slug=_unique_slug(name), country=country)
    Membership.objects.create(user=owner, organization=organization, role=Role.OWNER)
    from apps.billing.services import start_trial  # billing depends on organizations, not the other way

    start_trial(organization)
    return organization


def _active_owner_count(organization) -> int:
    return Membership.objects.filter(organization=organization, role=Role.OWNER, is_active=True).count()


@transaction.atomic
def update_membership(*, membership: Membership, actor_membership: Membership, role=None, is_active=None):
    if membership.pk == actor_membership.pk:
        raise ValidationError({"detail": "Нельзя изменить собственную роль или доступ."}, code="self_change")
    if role is not None and role not in ASSIGNABLE_STAFF_ROLES:
        raise ValidationError({"role": "Эту роль нельзя назначить сотруднику."}, code="invalid_role")

    # Lock owners of this org so two concurrent demotions cannot remove the last owner.
    list(Membership.objects.select_for_update().filter(organization=membership.organization, role=Role.OWNER))
    losing_owner = (
        membership.role == Role.OWNER
        and membership.is_active
        and ((role is not None and role != Role.OWNER) or is_active is False)
    )
    if losing_owner and _active_owner_count(membership.organization) <= 1:
        raise ValidationError({"detail": "В организации должен остаться хотя бы один владелец."}, code="last_owner")

    if role is not None:
        membership.role = role
    if is_active is not None:
        membership.is_active = is_active
    membership.save(update_fields=["role", "is_active", "updated_at"])
    record(
        membership.organization,
        actor_membership.user,
        Action.MEMBER_CHANGED,
        membership,
        label=membership.user.email,
        role=membership.role,
        is_active=membership.is_active,
    )
    return membership


def invitation_url(invitation: Invitation) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/invite/{invitation.token}"


@transaction.atomic
def create_invitation(*, organization, invited_by, email: str, role: str, customer=None) -> Invitation:
    """Invite an employee (staff role) or, with role CLIENT, a customer's contact into the client portal."""
    email = email.strip().lower()
    if role == Role.CLIENT:
        if customer is None or customer.organization_id != organization.id:
            raise ValidationError({"customer": "Клиент не найден."}, code="customer_required")
    elif role not in ASSIGNABLE_STAFF_ROLES:
        raise ValidationError({"role": "Эту роль нельзя назначить через приглашение."}, code="invalid_role")
    else:
        customer = None
    from apps.billing import services as billing

    if role == Role.CLIENT:
        billing.require_feature(organization, "has_client_portal")
    else:
        billing.check_staff_limit(organization)
    active = Membership.objects.filter(organization=organization, user__email=email, is_active=True).first()
    # A client may later be promoted to staff; a staff member is never turned into a client.
    if active is not None and (role == Role.CLIENT or active.role != Role.CLIENT):
        raise ValidationError({"email": "Этот пользователь уже в команде или в кабинете."}, code="already_member")
    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                organization=organization,
                email=email,
                role=role,
                customer=customer,
                invited_by=invited_by,
                expires_at=timezone.now() + INVITATION_TTL,
            )
    except IntegrityError:
        raise ValidationError({"email": "Приглашение на этот email уже отправлено."}, code="already_invited") from None

    record(organization, invited_by, Action.INVITATION_CREATED, invitation, label=email, role=role)
    transaction.on_commit(lambda: _send_invitation_email(invitation))
    return invitation


def _send_invitation_email(invitation: Invitation) -> None:
    where = "в личный кабинет клиента компании" if invitation.role == Role.CLIENT else "в компанию"
    send_mail(
        subject=f"Приглашение в {invitation.organization.name} — CargoFlow AI",
        message=(
            f"Вас пригласили {where} «{invitation.organization.name}» в CargoFlow AI.\n"
            f"Принять приглашение: {invitation_url(invitation)}\n"
            f"Ссылка действует до {timezone.localtime(invitation.expires_at):%d.%m.%Y %H:%M}."
        ),
        from_email=None,
        recipient_list=[invitation.email],
        fail_silently=False,
    )


def revoke_invitation(invitation: Invitation, actor=None) -> None:
    if invitation.accepted_at:
        raise ValidationError({"detail": "Приглашение уже принято."}, code="already_accepted")
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=["revoked_at", "updated_at"])
    record(invitation.organization, actor, Action.INVITATION_REVOKED, invitation, label=invitation.email)


def get_open_invitation(token: str) -> Invitation | None:
    return (
        Invitation.objects.select_related("organization")
        .filter(token=token, accepted_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now())
        .first()
    )


@transaction.atomic
def accept_invitation(*, invitation: Invitation, user) -> Membership:
    invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
    if invitation.accepted_at or invitation.revoked_at or invitation.expires_at <= timezone.now():
        raise ValidationError({"detail": "Приглашение недействительно."}, code="invitation_invalid")
    if user.email.lower() != invitation.email:
        raise ValidationError({"detail": "Приглашение выдано на другой email."}, code="email_mismatch")

    membership = Membership.objects.select_for_update().filter(user=user, organization=invitation.organization).first()
    if membership is None:
        membership = Membership.objects.create(
            user=user, organization=invitation.organization, role=invitation.role, customer=invitation.customer
        )
    else:
        if invitation.role == Role.CLIENT and membership.is_active and membership.role != Role.CLIENT:
            raise ValidationError({"detail": "Вы уже сотрудник этой компании."}, code="already_member")
        membership.role = invitation.role
        membership.customer = invitation.customer
        membership.is_active = True
        membership.save(update_fields=["role", "customer", "is_active", "updated_at"])
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_at", "updated_at"])
    record(
        invitation.organization,
        user,
        Action.INVITATION_ACCEPTED,
        invitation,
        label=invitation.email,
        role=invitation.role,
    )
    return membership


def next_number(organization, key: str) -> int:
    """Gap-free per-organization counter; must run inside the caller's transaction."""
    counter, _ = Counter.objects.select_for_update().get_or_create(organization=organization, key=key)
    counter.value += 1
    counter.save(update_fields=["value"])
    return counter.value
