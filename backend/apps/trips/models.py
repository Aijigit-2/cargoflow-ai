from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.organizations.models import OrganizationScopedModel, RouteCountry

from .statuses import TripStatus


class Trip(OrganizationScopedModel):
    """A vehicle run (consolidated load) carrying several shipments."""

    number = models.CharField(max_length=32, editable=False)
    origin_country = models.CharField(max_length=2, choices=RouteCountry.choices)
    origin_city = models.CharField(max_length=100)
    destination_country = models.CharField(max_length=2, choices=RouteCountry.choices)
    destination_city = models.CharField(max_length=100)
    planned_departure_at = models.DateTimeField()
    planned_arrival_at = models.DateTimeField(null=True, blank=True)
    departed_at = models.DateTimeField(null=True, blank=True, editable=False)
    arrived_at = models.DateTimeField(null=True, blank=True, editable=False)

    carrier_name = models.CharField(max_length=200, blank=True)
    vehicle_number = models.CharField(max_length=32, blank=True)
    trailer_number = models.CharField(max_length=32, blank=True)
    driver_name = models.CharField(max_length=200, blank=True)
    driver_phone = models.CharField(max_length=32, blank=True)
    max_weight_kg = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)
    max_volume_m3 = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    status = models.CharField(max_length=16, choices=TripStatus.choices, default=TripStatus.PLANNED, editable=False)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-planned_departure_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "number"], name="uniq_trip_number"),
            models.CheckConstraint(
                condition=Q(planned_arrival_at__isnull=True)
                | Q(planned_arrival_at__gte=models.F("planned_departure_at")),
                name="trip_arrival_after_departure",
            ),
            models.CheckConstraint(
                condition=Q(max_weight_kg__isnull=True) | Q(max_weight_kg__gt=0), name="trip_max_weight_positive"
            ),
            models.CheckConstraint(
                condition=Q(max_volume_m3__isnull=True) | Q(max_volume_m3__gt=0), name="trip_max_volume_positive"
            ),
        ]
        indexes = [models.Index(fields=["organization", "status"])]

    def __str__(self) -> str:
        return f"{self.number} {self.origin_city} → {self.destination_city}"


class TripShipment(OrganizationScopedModel):
    """Shipment in a trip. A shipment can be in only ONE active trip at a time (DB-enforced).

    is_active: the trip is responsible for the shipment right now (assigned or on the road).
    removed_at: the shipment was taken off the trip before departure (kept for history).
    """

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="items")
    shipment = models.ForeignKey("shipments.Shipment", on_delete=models.PROTECT, related_name="trip_items")
    is_active = models.BooleanField(default=True)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    removed_at = models.DateTimeField(null=True, blank=True)
    removed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["shipment"], condition=Q(is_active=True), name="uniq_active_trip_per_shipment"
            ),
            models.CheckConstraint(
                condition=~(Q(is_active=True) & Q(removed_at__isnull=False)), name="trip_item_removed_not_active"
            ),
        ]


class TripStatusEvent(OrganizationScopedModel):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="status_events")
    from_status = models.CharField(max_length=16, choices=TripStatus.choices, blank=True)
    to_status = models.CharField(max_length=16, choices=TripStatus.choices)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    comment = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
