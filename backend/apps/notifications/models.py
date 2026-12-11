"""In-app notifications and their delivery through other channels (email)."""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.organizations.models import OrganizationScopedModel


class Event(models.TextChoices):
    SHIPMENT_RECEIVED = "SHIPMENT_RECEIVED", "Груз принят"
    SHIPMENT_IN_WAREHOUSE = "SHIPMENT_IN_WAREHOUSE", "Груз на складе"
    SHIPMENT_ASSIGNED = "SHIPMENT_ASSIGNED", "Груз добавлен в рейс"
    SHIPMENT_DEPARTED = "SHIPMENT_DEPARTED", "Рейс отправлен"
    SHIPMENT_ARRIVED = "SHIPMENT_ARRIVED", "Рейс прибыл"
    SHIPMENT_OUT_FOR_DELIVERY = "SHIPMENT_OUT_FOR_DELIVERY", "Груз передан на доставку"
    SHIPMENT_DELIVERED = "SHIPMENT_DELIVERED", "Груз доставлен"
    SHIPMENT_EXCEPTION = "SHIPMENT_EXCEPTION", "Проблема с грузом"


class Notification(OrganizationScopedModel):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    event = models.CharField(max_length=32, choices=Event.choices)
    title = models.CharField(max_length=200)
    body = models.CharField(max_length=1000)
    link = models.CharField(max_length=300, blank=True, help_text="Путь во frontend, например /shipments/12")
    shipment = models.ForeignKey(
        "shipments.Shipment", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Same source event → same key: a re-delivered Celery task cannot create a second notification.
    dedup_key = models.CharField(max_length=100)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["recipient", "dedup_key"], name="uniq_notification_per_event"),
        ]
        indexes = [models.Index(fields=["recipient", "read_at", "created_at"])]

    def __str__(self) -> str:
        return f"{self.recipient_id}: {self.title}"


class Channel(models.TextChoices):
    EMAIL = "EMAIL", "Email"


class DeliveryStatus(models.TextChoices):
    PENDING = "PENDING", "В очереди"
    SENT = "SENT", "Отправлено"
    FAILED = "FAILED", "Ошибка"
    SKIPPED = "SKIPPED", "Не отправлялось"


class Delivery(models.Model):
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="deliveries")
    channel = models.CharField(max_length=16, choices=Channel.choices)
    status = models.CharField(max_length=16, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["notification", "channel"], name="uniq_delivery_channel"),
            models.CheckConstraint(
                condition=~Q(status="SENT") | Q(sent_at__isnull=False), name="delivery_sent_has_time"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.channel} {self.status}"


class Preference(models.Model):
    """Per-user channel settings. In-app notifications are always on."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_pref")
    email_enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.user_id}: email={'on' if self.email_enabled else 'off'}"
