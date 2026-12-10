import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.customers.models import Customer
from apps.organizations.models import Currency, OrganizationScopedModel, RouteCountry

from .statuses import ShipmentStatus

# Unambiguous alphabet: no 0/O, 1/I/L.
_TRACKING_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def generate_tracking_number() -> str:
    return "CF" + "".join(secrets.choice(_TRACKING_ALPHABET) for _ in range(10))


class CargoType(models.TextChoices):
    GENERAL = "GENERAL", "Генеральный груз"
    FRAGILE = "FRAGILE", "Хрупкий"
    DOCUMENTS = "DOCUMENTS", "Документы"
    ELECTRONICS = "ELECTRONICS", "Электроника"
    TEXTILE = "TEXTILE", "Текстиль, одежда"
    FOOD = "FOOD", "Продукты"
    DANGEROUS = "DANGEROUS", "Опасный"
    OTHER = "OTHER", "Другое"


class Shipment(OrganizationScopedModel):
    """A cargo order. Units: dimensions in cm, weight in kg, volume in m³ (computed)."""

    tracking_number = models.CharField(max_length=16, unique=True, default=generate_tracking_number, editable=False)
    internal_number = models.CharField(max_length=32, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="shipments")
    description = models.CharField(max_length=300)
    cargo_type = models.CharField(max_length=16, choices=CargoType.choices, default=CargoType.GENERAL)

    sender_name = models.CharField(max_length=200)
    sender_phone = models.CharField(max_length=32, blank=True)
    recipient_name = models.CharField(max_length=200)
    recipient_phone = models.CharField(max_length=32)
    recipient_address = models.CharField(max_length=300, blank=True)

    origin_country = models.CharField(max_length=2, choices=RouteCountry.choices)
    origin_city = models.CharField(max_length=100)
    destination_country = models.CharField(max_length=2, choices=RouteCountry.choices)
    destination_city = models.CharField(max_length=100)

    weight_kg = models.DecimalField(max_digits=10, decimal_places=3)
    length_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    width_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    volume_m3 = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True, editable=False)
    pieces = models.PositiveIntegerField(default=1)

    price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, help_text="Стоимость перевозки")
    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.KGS)
    notes = models.TextField(blank=True, help_text="Внутреннее примечание (не видно клиенту)")

    status = models.CharField(max_length=24, choices=ShipmentStatus.choices, default=ShipmentStatus.CREATED)
    status_changed_at = models.DateTimeField(auto_now_add=True)
    planned_delivery_date = models.DateField(null=True, blank=True)

    # Warehouse state (changed only by apps.warehouse.services)
    current_location = models.ForeignKey(
        "warehouse.WarehouseLocation", on_delete=models.SET_NULL, null=True, blank=True, related_name="shipments"
    )
    received_at = models.DateTimeField(null=True, blank=True)
    damage_reported = models.BooleanField(default=False)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "internal_number"], name="uniq_shipment_internal_number"),
            models.CheckConstraint(condition=Q(weight_kg__gte=0), name="shipment_weight_non_negative"),
            models.CheckConstraint(condition=Q(pieces__gte=1), name="shipment_pieces_positive"),
            models.CheckConstraint(
                condition=Q(price__isnull=True) | Q(price__gte=0), name="shipment_price_non_negative"
            ),
            models.CheckConstraint(
                condition=(Q(length_cm__isnull=True) | Q(length_cm__gt=0))
                & (Q(width_cm__isnull=True) | Q(width_cm__gt=0))
                & (Q(height_cm__isnull=True) | Q(height_cm__gt=0)),
                name="shipment_dimensions_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "created_at"]),
            models.Index(fields=["organization", "destination_city"]),
        ]

    def __str__(self) -> str:
        return f"{self.tracking_number} ({self.get_status_display()})"


class Package(OrganizationScopedModel):
    """One physical piece (box, bag, pallet) of a shipment. When packages exist, they define the shipment totals."""

    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="packages")
    seq = models.PositiveIntegerField()
    description = models.CharField(max_length=200, blank=True)
    weight_kg = models.DecimalField(max_digits=10, decimal_places=3)
    length_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    width_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)
    volume_m3 = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True, editable=False)

    class Meta:
        ordering = ["seq"]
        constraints = [
            models.UniqueConstraint(fields=["shipment", "seq"], name="uniq_package_seq"),
            models.CheckConstraint(condition=Q(weight_kg__gte=0), name="package_weight_non_negative"),
        ]

    @property
    def label(self) -> str:
        return f"{self.shipment.tracking_number}-{self.seq}"


class StatusEvent(OrganizationScopedModel):
    """Immutable history of every shipment status change."""

    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="status_events")
    from_status = models.CharField(max_length=24, choices=ShipmentStatus.choices, blank=True)
    to_status = models.CharField(max_length=24, choices=ShipmentStatus.choices)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    comment = models.CharField(max_length=500, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["shipment", "created_at"])]
