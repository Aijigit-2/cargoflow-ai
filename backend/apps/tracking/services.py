"""Tracking links, the public tracking view of a shipment and client-portal access."""

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import Action, record
from apps.organizations import services as org_services
from apps.organizations.models import Invitation, Membership, Role

from .models import TrackingToken


def tracking_url(link: TrackingToken) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}/t/{link.token}"


def active_link(shipment) -> TrackingToken | None:
    return TrackingToken.objects.filter(shipment=shipment, is_active=True).first()


def get_or_create_link(*, shipment, user) -> TrackingToken:
    if not shipment.organization.public_tracking_enabled:
        raise ValidationError(
            {"detail": "Публичное отслеживание отключено владельцем компании."}, code="public_tracking_disabled"
        )
    link = active_link(shipment)
    if link is not None:
        return link
    try:
        with transaction.atomic():
            link = TrackingToken.objects.create(organization=shipment.organization, shipment=shipment, created_by=user)
            record(shipment.organization, user, Action.TRACKING_LINK_CREATED, shipment, label=shipment.internal_number)
            return link
    except IntegrityError:  # a concurrent request created it first
        return active_link(shipment)


@transaction.atomic
def revoke_link(shipment, actor=None) -> int:
    """The old URL stops working immediately; a new link gets a new token."""
    revoked = TrackingToken.objects.filter(shipment=shipment, is_active=True).update(
        is_active=False, revoked_at=timezone.now()
    )
    if revoked:
        record(shipment.organization, actor, Action.TRACKING_LINK_REVOKED, shipment, label=shipment.internal_number)
    return revoked


def find_public_shipment(token: str):
    """Shipment for a public token, or None. Disabled tracking, revoked links and inactive companies look the same."""
    if not token or len(token) > 64:
        return None
    link = (
        TrackingToken.objects.select_related("shipment", "organization")
        .filter(
            token=token,
            is_active=True,
            organization__is_active=True,
            organization__public_tracking_enabled=True,
        )
        .first()
    )
    return link.shipment if link else None


def timeline(shipment) -> list[dict]:
    """Status history without internal comments or employee names."""
    return [
        {"status": e.to_status, "status_label": e.get_to_status_display(), "at": e.created_at}
        for e in shipment.status_events.order_by("created_at", "id")
    ]


# --- Client portal access (managed by OWNER/MANAGER from the customer card) ---


def invite_client(*, customer, email: str, invited_by) -> Invitation:
    if not customer.is_active:
        raise ValidationError({"detail": "Клиент отключён. Включите его, чтобы дать доступ."}, code="customer_inactive")
    return org_services.create_invitation(
        organization=customer.organization, invited_by=invited_by, email=email, role=Role.CLIENT, customer=customer
    )


def client_memberships(customer):
    return Membership.objects.select_related("user").filter(customer=customer, role=Role.CLIENT)


def open_client_invitations(customer):
    return Invitation.objects.filter(
        customer=customer,
        role=Role.CLIENT,
        accepted_at__isnull=True,
        revoked_at__isnull=True,
        expires_at__gt=timezone.now(),
    )


@transaction.atomic
def revoke_client_access(membership: Membership, actor=None) -> None:
    if membership.role != Role.CLIENT:
        raise ValidationError({"detail": "Это не доступ клиента."}, code="not_client")
    membership.is_active = False
    membership.save(update_fields=["is_active", "updated_at"])
    record(membership.organization, actor, Action.CLIENT_ACCESS_REVOKED, membership, label=membership.user.email)
