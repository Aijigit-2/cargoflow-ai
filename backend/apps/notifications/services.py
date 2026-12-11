"""Who is notified about what, idempotent creation and email delivery with retries."""

import logging
import smtplib

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.organizations.models import Membership, Role
from apps.shipments.models import StatusEvent

from .models import Channel, Delivery, DeliveryStatus, Event, Notification, Preference
from .templates import STATUS_EVENTS, render

logger = logging.getLogger(__name__)

MAX_EMAIL_ATTEMPTS = 4
# Staff get only what needs attention; clients get every step of their own shipments.
STAFF_EVENTS: dict[str, set[str]] = {
    Event.SHIPMENT_EXCEPTION: {Role.OWNER, Role.MANAGER, Role.DISPATCHER},
    Event.SHIPMENT_DELIVERED: {Role.OWNER, Role.MANAGER},
}


def on_status_event(event: StatusEvent) -> None:
    """Called by shipments.change_status inside its transaction; work starts only after commit."""
    if event.to_status not in STATUS_EVENTS:
        return
    from .tasks import dispatch_status_event_task

    transaction.on_commit(lambda: dispatch_status_event_task.delay(event.pk))


def _recipients(event: StatusEvent, kind: str):
    shipment = event.shipment
    staff_roles = STAFF_EVENTS.get(kind, set())
    memberships = Membership.objects.select_related("user").filter(
        organization_id=shipment.organization_id, is_active=True, user__is_active=True
    )
    for m in memberships.filter(role__in=staff_roles).exclude(user_id=event.user_id):
        yield m.user, True, f"/shipments/{shipment.pk}"
    for m in memberships.filter(role=Role.CLIENT, customer_id=shipment.customer_id):
        yield m.user, False, f"/portal/shipments/{shipment.tracking_number}"


def email_enabled_for(user) -> bool:
    if not settings.NOTIFY_BY_EMAIL or not user.email:
        return False
    pref = Preference.objects.filter(user=user).first()
    return pref.email_enabled if pref else True


@transaction.atomic
def dispatch_status_event(event_id: int) -> list[Notification]:
    """Create notifications for one status change. Safe to run twice: (recipient, dedup_key) is unique."""
    event = StatusEvent.objects.select_related("shipment__organization").filter(pk=event_id).first()
    kind = STATUS_EVENTS.get(event.to_status) if event else None
    if kind is None:
        return []
    result = []
    for user, for_staff, link in _recipients(event, kind):
        title, body = render(kind, event.shipment, for_staff=for_staff, comment=event.comment)
        notification, _ = Notification.objects.get_or_create(
            recipient=user,
            dedup_key=f"status-event:{event.pk}",
            defaults={
                "organization_id": event.organization_id,
                "event": kind,
                "title": title,
                "body": body,
                "link": link,
                "shipment": event.shipment,
            },
        )
        result.append(notification)
        if email_enabled_for(user):
            delivery, _ = Delivery.objects.get_or_create(notification=notification, channel=Channel.EMAIL)
            if delivery.status == DeliveryStatus.PENDING:
                _enqueue_email(delivery.pk)
    return result


def _enqueue_email(delivery_id: int) -> None:
    from .tasks import send_email_task

    transaction.on_commit(lambda: send_email_task.delay(delivery_id))


def _email_text(notification: Notification) -> str:
    url = f"{settings.FRONTEND_URL.rstrip('/')}{notification.link}" if notification.link else ""
    return (
        f"{notification.body}\n\n"
        + (f"Подробнее: {url}\n\n" if url else "")
        + "Письма можно отключить в настройках уведомлений.\n— CargoFlow AI"
    )


def send_email(delivery_id: int) -> str:
    """Send one email delivery. Returns the resulting status; "retry" means: try again later.

    The row is locked while sending, so a duplicate task waits and then sees SENT and does nothing.
    """
    with transaction.atomic():
        delivery = (
            Delivery.objects.select_for_update()
            .select_related("notification__recipient", "notification__organization")
            .filter(pk=delivery_id)
            .first()
        )
        if delivery is None or delivery.status != DeliveryStatus.PENDING:
            return delivery.status if delivery else "missing"
        notification = delivery.notification
        delivery.attempts += 1
        try:
            send_mail(
                subject=f"{notification.title} — {notification.organization.name}",
                message=_email_text(notification),
                from_email=None,
                recipient_list=[notification.recipient.email],
                fail_silently=False,
            )
        except (OSError, smtplib.SMTPException) as exc:  # network/SMTP: record, retry, never lose it
            delivery.last_error = f"{type(exc).__name__}: {exc}"[:500]
            final = delivery.attempts >= MAX_EMAIL_ATTEMPTS
            delivery.status = DeliveryStatus.FAILED if final else DeliveryStatus.PENDING
            delivery.save(update_fields=["attempts", "last_error", "status", "updated_at"])
            logger.warning("email delivery %s failed (attempt %s): %s", delivery.pk, delivery.attempts, exc)
            return DeliveryStatus.FAILED if final else "retry"
        delivery.status = DeliveryStatus.SENT
        delivery.sent_at = timezone.now()
        delivery.last_error = ""
        delivery.save(update_fields=["attempts", "status", "sent_at", "last_error", "updated_at"])
        return DeliveryStatus.SENT


def mark_read(queryset) -> int:
    return queryset.filter(read_at__isnull=True).update(read_at=timezone.now())
