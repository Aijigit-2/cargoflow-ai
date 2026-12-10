from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.shipments.serializers import ShipmentListSerializer

from . import services
from .models import Trip, TripShipment, TripStatusEvent
from .statuses import TripStatus

ACTION_CHOICES = [*TripStatus.choices, ("DEPART", "Отправить"), ("ARRIVE", "Прибыл"), ("CANCEL", "Отменить")]


class TripListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    shipments_count = serializers.IntegerField(read_only=True, default=0)
    total_weight_kg = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True, default=None)
    total_volume_m3 = serializers.DecimalField(max_digits=12, decimal_places=3, read_only=True, default=None)
    total_pieces = serializers.IntegerField(read_only=True, default=None)

    class Meta:
        model = Trip
        fields = [
            "id",
            "number",
            "origin_country",
            "origin_city",
            "destination_country",
            "destination_city",
            "planned_departure_at",
            "planned_arrival_at",
            "departed_at",
            "arrived_at",
            "vehicle_number",
            "driver_name",
            "status",
            "status_label",
            "shipments_count",
            "total_weight_kg",
            "total_volume_m3",
            "total_pieces",
            "max_weight_kg",
            "max_volume_m3",
        ]


class TripSerializer(TripListSerializer):
    allowed_actions = serializers.SerializerMethodField()

    class Meta(TripListSerializer.Meta):
        fields = [
            *TripListSerializer.Meta.fields,
            "carrier_name",
            "trailer_number",
            "driver_phone",
            "notes",
            "allowed_actions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "number", "status", "departed_at", "arrived_at", "created_at", "updated_at"]
        extra_kwargs = {
            "max_weight_kg": {"min_value": Decimal("0.1")},
            "max_volume_m3": {"min_value": Decimal("0.01")},
        }

    @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=ACTION_CHOICES)))
    def get_allowed_actions(self, trip) -> list[str]:
        return services.allowed_actions(trip)

    def validate(self, attrs):
        departure = attrs.get("planned_departure_at", getattr(self.instance, "planned_departure_at", None))
        arrival = attrs.get("planned_arrival_at", getattr(self.instance, "planned_arrival_at", None))
        if departure and arrival and arrival < departure:
            raise serializers.ValidationError({"planned_arrival_at": "Прибытие не может быть раньше отправления."})
        return attrs


class TripItemSerializer(serializers.ModelSerializer):
    shipment = ShipmentListSerializer(read_only=True)
    added_by_name = serializers.SerializerMethodField()

    class Meta:
        model = TripShipment
        fields = ["id", "shipment", "is_active", "added_by_name", "created_at"]

    def get_added_by_name(self, item) -> str | None:
        return (item.added_by.full_name or item.added_by.email) if item.added_by else None


class AddShipmentsSerializer(serializers.Serializer):
    shipment_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1, max_length=500)


class TripActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=ACTION_CHOICES)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class TripStatusEventSerializer(serializers.ModelSerializer):
    from_status_label = serializers.CharField(source="get_from_status_display", read_only=True)
    to_status_label = serializers.CharField(source="get_to_status_display", read_only=True)
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = TripStatusEvent
        fields = [
            "id",
            "from_status",
            "from_status_label",
            "to_status",
            "to_status_label",
            "comment",
            "user_name",
            "created_at",
        ]

    def get_user_name(self, event) -> str | None:
        return (event.user.full_name or event.user.email) if event.user else None
