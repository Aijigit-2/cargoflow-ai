from decimal import Decimal

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.storage import presigned_url
from apps.organizations.tenancy import get_membership
from apps.shipments.serializers import ShipmentListSerializer

from .models import ShipmentPhoto, WarehouseEvent, WarehouseLocation

DIM = {"min_value": Decimal("0.1"), "max_digits": 7, "decimal_places": 1, "required": False, "allow_null": True}


class WarehouseLocationSerializer(serializers.ModelSerializer):
    shipments_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = WarehouseLocation
        fields = ["id", "code", "name", "is_active", "shipments_count", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_code(self, value: str) -> str:
        value = value.strip().upper()
        organization = get_membership(self.context["request"]).organization
        clash = WarehouseLocation.objects.filter(organization=organization, code=value)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("Ячейка с таким кодом уже есть.")
        return value


@extend_schema_field(OpenApiTypes.INT)
class LocationField(serializers.PrimaryKeyRelatedField):
    def get_queryset(self):
        organization = get_membership(self.context["request"]).organization
        return WarehouseLocation.objects.filter(organization=organization, is_active=True)


class MeasurementMixin(serializers.Serializer):
    weight_kg = serializers.DecimalField(
        max_digits=10, decimal_places=3, min_value=Decimal("0"), required=False, allow_null=True
    )
    length_cm = serializers.DecimalField(**DIM)
    width_cm = serializers.DecimalField(**DIM)
    height_cm = serializers.DecimalField(**DIM)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        dims = [attrs.pop(f, None) for f in ("length_cm", "width_cm", "height_cm")]
        if any(d is not None for d in dims) and not all(d is not None for d in dims):
            raise serializers.ValidationError({"length_cm": "Укажите все три размера или ни одного."})
        attrs["dims"] = tuple(dims) if dims[0] is not None else None
        return attrs


class ReceiveSerializer(MeasurementMixin):
    location = LocationField(required=False, allow_null=True)
    is_damaged = serializers.BooleanField(default=False)


class MeasureSerializer(MeasurementMixin):
    pass


class MoveSerializer(serializers.Serializer):
    location = LocationField()
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class DamageSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=500)


class PhotoUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    caption = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class ShipmentPhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(help_text="Короткоживущая подписанная ссылка")
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ShipmentPhoto
        fields = ["id", "url", "content_type", "size", "caption", "uploaded_by_name", "created_at"]

    def get_url(self, photo) -> str:
        return presigned_url(photo.file.name)

    def get_uploaded_by_name(self, photo) -> str | None:
        user = photo.uploaded_by
        return (user.full_name or user.email) if user else None


class WarehouseEventSerializer(serializers.ModelSerializer):
    type_label = serializers.CharField(source="get_type_display", read_only=True)
    location_code = serializers.CharField(source="location.code", read_only=True, default=None)
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = WarehouseEvent
        fields = [
            "id",
            "type",
            "type_label",
            "location_code",
            "weight_kg",
            "length_cm",
            "width_cm",
            "height_cm",
            "is_damaged",
            "comment",
            "user_name",
            "created_at",
        ]

    def get_user_name(self, event) -> str | None:
        return (event.user.full_name or event.user.email) if event.user else None


class WarehouseShipmentSerializer(ShipmentListSerializer):
    location_code = serializers.CharField(source="current_location.code", read_only=True, default=None)

    class Meta(ShipmentListSerializer.Meta):
        fields = [*ShipmentListSerializer.Meta.fields, "location_code", "received_at", "damage_reported"]
