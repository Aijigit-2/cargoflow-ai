import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.organizations.models import OrganizationScopedModel


class WarehouseLocation(OrganizationScopedModel):
    """A storage place: zone, rack or cell (e.g. "A-01")."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_location_code")]

    def __str__(self) -> str:
        return self.code


class WarehouseEventType(models.TextChoices):
    RECEIVED = "RECEIVED", "Приём"
    MEASURED = "MEASURED", "Замер"
    MOVED = "MOVED", "Перемещение"
    DAMAGE = "DAMAGE", "Повреждение"
    PHOTO = "PHOTO", "Фото"


class WarehouseEvent(OrganizationScopedModel):
    """Immutable log of warehouse operations on a shipment."""

    shipment = models.ForeignKey("shipments.Shipment", on_delete=models.CASCADE, related_name="warehouse_events")
    type = models.CharField(max_length=16, choices=WarehouseEventType.choices)
    location = models.ForeignKey(WarehouseLocation, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    weight_kg = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    length_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    width_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    is_damaged = models.BooleanField(default=False)
    comment = models.CharField(max_length=500, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["shipment", "created_at"])]


def photo_path(instance, filename: str) -> str:
    # Random, non-guessable key; the original filename is never used in the path.
    folder = f"org-{instance.organization_id}/shipments/{instance.shipment_id}/photos"
    return f"{folder}/{uuid.uuid4().hex}.{instance.extension}"


class ShipmentPhoto(OrganizationScopedModel):
    """Photo taken during warehouse operations. Stored in the private bucket; served via short-lived signed URLs."""

    shipment = models.ForeignKey("shipments.Shipment", on_delete=models.CASCADE, related_name="photos")
    event = models.ForeignKey(WarehouseEvent, on_delete=models.SET_NULL, null=True, blank=True, related_name="photos")
    file = models.FileField(upload_to=photo_path, max_length=255)
    content_type = models.CharField(max_length=32)
    extension = models.CharField(max_length=8)
    size = models.PositiveIntegerField()
    caption = models.CharField(max_length=200, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.CheckConstraint(condition=Q(size__gt=0), name="photo_size_positive")]
