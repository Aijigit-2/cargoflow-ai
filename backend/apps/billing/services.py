"""Subscriptions: trial, effective state, plan limits and manual activation.

There is no payment gateway (see ADR in docs/architecture.md). A platform admin records a payment
(bank transfer, cash) with activate(); that creates a PAID invoice and extends the paid period.
Reading data is never blocked; an inactive subscription blocks creating new work.
"""

import logging
import math
import smtplib
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import Action, record
from apps.core.exceptions import PlanRestriction
from apps.organizations.models import STAFF_ROLES, Invitation, Membership
from apps.organizations.services import next_number

from .models import Invoice, InvoiceStatus, Plan, Subscription, SubscriptionStatus

logger = logging.getLogger(__name__)

TRIAL_DAYS = 14
TRIAL_PLAN = "business"  # the trial shows every feature so the company can judge the product
GRACE_DAYS = 7  # after the paid period ends, work continues for a week while the payment arrives
MAX_MONTHS = 12

FEATURE_NAMES = {
    "has_ocr": "Распознавание документов (OCR)",
    "has_analytics": "Аналитика и экспорт",
    "has_client_portal": "Кабинет клиента",
}


class State:
    TRIAL = "TRIAL"
    ACTIVE = "ACTIVE"
    GRACE = "GRACE"  # paid period over, grace days left
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


WORKING_STATES = {State.TRIAL, State.ACTIVE, State.GRACE}


@dataclass(frozen=True)
class EffectiveState:
    state: str
    ends_at: datetime | None  # end of trial / paid period / grace period, whichever applies now

    @property
    def is_working(self) -> bool:
        return self.state in WORKING_STATES

    @property
    def days_left(self) -> int | None:
        if self.ends_at is None or not self.is_working:
            return None
        seconds = (self.ends_at - timezone.now()).total_seconds()
        return max(0, math.ceil(seconds / 86400))  # 13.9 days left reads as 14


def start_trial(organization) -> Subscription:
    """Called when a company is created; also used lazily for companies created before billing existed."""
    plan = Plan.objects.get(code=TRIAL_PLAN)
    subscription, _ = Subscription.objects.get_or_create(
        organization=organization,
        defaults={
            "plan": plan,
            "status": SubscriptionStatus.TRIAL,
            "trial_ends_at": timezone.now() + timedelta(days=TRIAL_DAYS),
        },
    )
    return subscription


def get_subscription(organization) -> Subscription:
    try:
        return Subscription.objects.select_related("plan", "requested_plan").get(organization=organization)
    except Subscription.DoesNotExist:
        try:
            with transaction.atomic():
                start_trial(organization)
        except IntegrityError:  # created concurrently
            pass
        return Subscription.objects.select_related("plan", "requested_plan").get(organization=organization)


def state(subscription: Subscription, now: datetime | None = None) -> EffectiveState:
    now = now or timezone.now()
    if subscription.status == SubscriptionStatus.CANCELLED:
        return EffectiveState(State.CANCELLED, None)
    if subscription.status == SubscriptionStatus.TRIAL:
        ends = subscription.trial_ends_at
        return EffectiveState(State.TRIAL if ends > now else State.EXPIRED, ends)
    period_end = subscription.current_period_end
    if period_end > now:
        return EffectiveState(State.ACTIVE, period_end)
    grace_end = period_end + timedelta(days=GRACE_DAYS)
    return EffectiveState(State.GRACE if grace_end > now else State.EXPIRED, grace_end)


def _month_start(now: datetime) -> datetime:
    local = timezone.localtime(now)
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def shipments_this_month(organization) -> int:
    from apps.shipments.models import Shipment

    return Shipment.objects.filter(organization=organization, created_at__gte=_month_start(timezone.now())).count()


def staff_seats_used(organization) -> int:
    """Active employees plus open staff invitations (an invitation reserves a seat)."""
    members = Membership.objects.filter(organization=organization, is_active=True, role__in=STAFF_ROLES).count()
    invites = Invitation.objects.filter(
        organization=organization,
        role__in=STAFF_ROLES,
        accepted_at__isnull=True,
        revoked_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).count()
    return members + invites


def usage(organization) -> dict:
    return {"shipments_this_month": shipments_this_month(organization), "staff_seats": staff_seats_used(organization)}


# --- Checks used by other modules' services -------------------------------------------------------


def require_active(organization) -> Subscription:
    subscription = get_subscription(organization)
    if not state(subscription).is_working:
        raise PlanRestriction(
            "Подписка неактивна. Продлите тариф, чтобы продолжить работу — данные доступны для просмотра.",
            code="subscription_inactive",
        )
    return subscription


def require_feature(organization, feature: str) -> Subscription:
    subscription = require_active(organization)
    if not getattr(subscription.plan, feature):
        raise PlanRestriction(
            f"«{FEATURE_NAMES[feature]}» недоступно на тарифе {subscription.plan.name}.", code="feature_unavailable"
        )
    return subscription


def has_feature(organization, feature: str) -> bool:
    subscription = get_subscription(organization)
    return state(subscription).is_working and bool(getattr(subscription.plan, feature))


def check_shipment_limit(organization) -> None:
    subscription = require_active(organization)
    if shipments_this_month(organization) >= subscription.plan.max_shipments_month:
        raise PlanRestriction(
            f"Достигнут лимит тарифа: {subscription.plan.max_shipments_month} новых грузов в месяц.",
            code="plan_limit",
        )


def check_staff_limit(organization) -> None:
    subscription = require_active(organization)
    if staff_seats_used(organization) >= subscription.plan.max_staff:
        raise PlanRestriction(
            f"Достигнут лимит тарифа: {subscription.plan.max_staff} сотрудников (вместе с приглашениями).",
            code="plan_limit",
        )


# --- Owner and platform admin actions -------------------------------------------------------------


def request_plan_change(*, organization, plan: Plan, user) -> Subscription:
    """The owner asks to switch/extend. Nothing changes until the platform admin records the payment."""
    if not plan.is_public:
        raise ValidationError({"plan": "Тариф не найден."}, code="plan_not_found")
    subscription = get_subscription(organization)
    subscription.requested_plan = plan
    subscription.requested_at = timezone.now()
    subscription.save(update_fields=["requested_plan", "requested_at", "updated_at"])
    record(organization, user, Action.PLAN_REQUESTED, label=plan.name, plan=plan.code)
    admin_email = settings.BILLING_ADMIN_EMAIL
    if admin_email:
        transaction.on_commit(lambda: _notify_admin(subscription, user, admin_email))
    else:
        logger.warning("BILLING_ADMIN_EMAIL is empty; plan request of %s is visible only in the admin", organization)
    return subscription


def _notify_admin(subscription: Subscription, user, admin_email: str) -> None:
    plan = subscription.requested_plan
    try:
        _send_admin_mail(subscription, plan, user, admin_email)
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not email plan request of %s; it is still visible in the admin", subscription)


def _send_admin_mail(subscription, plan, user, admin_email) -> None:
    send_mail(
        subject=f"Запрос тарифа {plan.name}: {subscription.organization.name}",
        message=(
            f"Компания «{subscription.organization.name}» ({subscription.organization.slug}) запросила тариф "
            f"{plan.name} — {plan.price_month} {plan.currency}/мес.\nЗапросил: {user.email}\n"
            "Активация после оплаты: админка → Подписки, или manage.py activate_subscription."
        ),
        from_email=None,
        recipient_list=[admin_email],
    )


@transaction.atomic
def activate(
    *, organization, plan: Plan, months: int, payment_reference: str, user=None, amount: Decimal | None = None
) -> Invoice:
    """Record a received payment: PAID invoice + paid period. Extends from the current period end if still paid."""
    if not 1 <= months <= MAX_MONTHS:
        raise ValidationError({"months": f"От 1 до {MAX_MONTHS} месяцев."}, code="invalid_months")
    if not payment_reference.strip():
        raise ValidationError({"payment_reference": "Укажите номер платежа."}, code="payment_reference_required")
    amount = plan.price_month * months if amount is None else amount
    if amount < 0:
        raise ValidationError({"amount": "Сумма не может быть отрицательной."}, code="invalid_amount")

    get_subscription(organization)
    subscription = Subscription.objects.select_for_update().get(organization=organization)
    now = timezone.now()
    paid_until = subscription.current_period_end
    start = paid_until if subscription.status == SubscriptionStatus.ACTIVE and paid_until and paid_until > now else now
    end = start + timedelta(days=30 * months)

    invoice = Invoice.objects.create(
        organization=organization,
        number=f"CF-{organization.pk}-{next_number(organization, 'invoice'):05d}",
        plan=plan,
        period_start=start,
        period_end=end,
        amount=amount,
        currency=plan.currency,
        status=InvoiceStatus.PAID,
        paid_at=now,
        payment_reference=payment_reference.strip(),
        created_by=user,
    )
    subscription.plan = plan
    subscription.status = SubscriptionStatus.ACTIVE
    subscription.current_period_end = end
    if subscription.requested_plan_id == plan.pk:
        subscription.requested_plan = None
        subscription.requested_at = None
    subscription.save()
    record(
        organization,
        user,
        Action.SUBSCRIPTION_ACTIVATED,
        invoice,
        label=invoice.number,
        plan=plan.code,
        months=months,
        amount=str(amount),
        currency=plan.currency,
        payment_reference=invoice.payment_reference,
    )
    return invoice


@transaction.atomic
def cancel_invoice(invoice: Invoice, actor=None) -> Invoice:
    """Undo a wrongly recorded payment: the paid period shrinks back by this invoice."""
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status == InvoiceStatus.CANCELLED:
        return invoice
    invoice.status = InvoiceStatus.CANCELLED
    invoice.save(update_fields=["status", "updated_at"])
    subscription = Subscription.objects.select_for_update().get(organization_id=invoice.organization_id)
    latest = (
        Invoice.objects.filter(organization_id=invoice.organization_id, status=InvoiceStatus.PAID)
        .order_by("-period_end")
        .first()
    )
    if latest is None:
        subscription.status = SubscriptionStatus.CANCELLED
    else:
        subscription.plan_id = latest.plan_id
        subscription.current_period_end = latest.period_end
    subscription.save()
    record(invoice.organization, actor, Action.INVOICE_CANCELLED, invoice, label=invoice.number)
    return invoice
