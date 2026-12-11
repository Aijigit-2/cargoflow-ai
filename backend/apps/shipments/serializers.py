from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.organizations.models import Role
from apps.organizations.tenancy import get_membership

from . import services
from .models import Package, Shipment, StatusEvent
from .statuses import ShipmentStatus

FINANCIAL_FIELDS = ("price", "currency")
# Warehouse staff see what they need for handling cargo, not prices.
ROLES_WITHOUT_FINANCE = {Role.WAREHOUSE}


class CustomerBriefField(serializers.PrimaryKeyRelatedField):
    def get_queryset(self):
        from apps.customers.models import Customer

        request = self.context["request"]
        return Customer.objects.filter(organization=get_membership(request).organization)


class CurrentTripSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.CharField()
    status = serializers.CharField()
    status_label = serializers.CharField(source="get_status_display")


class ShipmentListSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.__str__", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Shipment
        fields = [
            "id",
            "tracking_number",
            "internal_number",
            "customer",
            "customer_name",
            "description",
            "origin_city",
            "destination_city",
            "weight_kg",
            "volume_m3",
            "pieces",
            "price",
            "currency",
            "status",
            "status_label",
            "planned_delivery_date",
            "created_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and get_membership(request).role in ROLES_WITHOUT_FINANCE:
            for field in FINANCIAL_FIELDS:
                data.pop(field, None)
        return data


class ShipmentSerializer(ShipmentListSerializer):
    customer = CustomerBriefField()
    allowed_transitions = serializers.SerializerMethodField()
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True, default=None)
    has_packages = serializers.SerializerMethodField()
    location_code = serializers.CharField(source="current_location.code", read_only=True, default=None)
    current_trip = serializers.SerializerMethodField()

    class Meta(ShipmentListSerializer.Meta):
        fields = [
            *ShipmentListSerializer.Meta.fields,
            "cargo_type",
            "sender_name",
            "sender_phone",
            "recipient_name",
            "recipient_phone",
            "recipient_address",
            "origin_country",
            "destination_country",
            "length_cm",
            "width_cm",
            "height_cm",
            "notes",
            "status_changed_at",
            "created_by_email",
            "allowed_transitions",
            "has_packages",
            "location_code",
            "received_at",
            "damage_reported",
            "current_trip",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "tracking_number",
            "internal_number",
            "volume_m3",
            "status",
            "status_changed_at",
            "received_at",
            "damage_reported",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "weight_kg": {"min_value": 0},
            "length_cm": {"min_value": Decimal("0.1")},
            "width_cm": {"min_value": Decimal("0.1")},
            "height_cm": {"min_value": Decimal("0.1")},
            "pieces": {"min_value": 1},
            "price": {"min_value": 0},
        }

    @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=ShipmentStatus.choices)))
    def get_allowed_transitions(self, shipment) -> list[str]:
        return services.manual_targets(shipment, get_membership(self.context["request"]).role)

    @extend_schema_field(CurrentTripSerializer(allow_null=True))
    def get_current_trip(self, shipment):
        item = shipment.trip_items.filter(is_active=True).select_related("trip").first()
        return CurrentTripSerializer(item.trip).data if item else None

    def get_has_packages(self, shipment) -> bool:
        return shipment.packages.exists()

    def validate(self, attrs):
        dims = [attrs.get(f, getattr(self.instance, f, None)) for f in ("length_cm", "width_cm", "height_cm")]
        if any(d is not None for d in dims) and not all(d is not None for d in dims):
            raise serializers.ValidationError({"length_cm": "Укажите все три размера или ни одного."})
        return attrs

    def validate_price(self, value):
        if value is not None and get_membership(self.context["request"]).role in ROLES_WITHOUT_FINANCE:
            raise serializers.ValidationError("Нет прав на изменение стоимости.")
        return value


class StatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ShipmentStatus.choices)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class StatusEventSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    from_status_label = serializers.CharField(source="get_from_status_display", read_only=True)
    to_status_label = serializers.CharField(source="get_to_status_display", read_only=True)

    class Meta:
        model = StatusEvent
        fields = [
            "id",
            "from_status",
            "from_status_label",
            "to_status",
            "to_status_label",
            "comment",
            "user_name",
            "metadata",
            "created_at",
        ]

    def get_user_name(self, event) -> str | None:
        if event.user is None:
            return None
        return event.user.full_name or event.user.email


class PackageSerializer(serializers.ModelSerializer):
    label = serializers.CharField(read_only=True)

    class Meta:
        model = Package
        fields = ["id", "seq", "label", "description", "weight_kg", "length_cm", "width_cm", "height_cm", "volume_m3"]
        read_only_fields = ["id", "seq", "label", "volume_m3"]
        extra_kwargs = {
            "weight_kg": {"min_value": 0},
            "length_cm": {"min_value": Decimal("0.1")},
            "width_cm": {"min_value": Decimal("0.1")},
            "height_cm": {"min_value": Decimal("0.1")},
        }
