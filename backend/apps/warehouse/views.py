import re

import django_filters
from django.db.models import Count, ProtectedError, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.organizations.models import STAFF_ROLES, Role
from apps.organizations.viewsets import OrganizationScopedMixin, OrganizationScopedViewSet
from apps.shipments.models import Shipment
from apps.shipments.serializers import ShipmentSerializer

from . import services
from .models import WarehouseLocation
from .serializers import (
    DamageSerializer,
    MeasureSerializer,
    MoveSerializer,
    PhotoUploadSerializer,
    ReceiveSerializer,
    ShipmentPhotoSerializer,
    WarehouseEventSerializer,
    WarehouseLocationSerializer,
    WarehouseShipmentSerializer,
)

MANAGEMENT = {Role.OWNER, Role.MANAGER}
OPERATORS = MANAGEMENT | {Role.WAREHOUSE}
LABEL_RE = re.compile(r"^(?P<code>[A-Z0-9-]+?)(?:-(?P<seq>\d{1,4}))?$")


class WarehouseLocationViewSet(OrganizationScopedViewSet):
    """Storage cells. All staff can read; OWNER and MANAGER manage."""

    queryset = WarehouseLocation.objects.annotate(
        shipments_count=Count("shipments", filter=Q(shipments__status__in=services.ON_SITE))
    ).order_by("code")
    serializer_class = WarehouseLocationSerializer
    action_roles = {"create": MANAGEMENT, "update": MANAGEMENT, "partial_update": MANAGEMENT, "destroy": MANAGEMENT}
    filterset_fields = ["is_active"]
    search_fields = ["code", "name"]

    def perform_destroy(self, instance):
        if instance.shipments.exists():
            raise ValidationError({"detail": "В ячейке есть грузы — отключите её вместо удаления."}, "location_in_use")
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError(
                {"detail": "Ячейка есть в истории склада — отключите её вместо удаления."}, code="location_in_use"
            ) from None


class WarehouseShipmentFilter(django_filters.FilterSet):
    status = django_filters.MultipleChoiceFilter(choices=[(s, s.label) for s in services.ON_SITE])
    location = django_filters.NumberFilter(field_name="current_location")
    damaged = django_filters.BooleanFilter(field_name="damage_reported")
    destination_city = django_filters.CharFilter(lookup_expr="iexact")

    class Meta:
        model = Shipment
        fields = ["status", "location", "damaged", "destination_city"]


class WarehouseShipmentViewSet(OrganizationScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """Warehouse register (shipments physically on site) and warehouse operations on a shipment.

    Detail actions work on any shipment of the organization; the services check the status.
    """

    queryset = Shipment.objects.select_related("customer", "current_location")
    serializer_class = WarehouseShipmentSerializer
    action_roles = {
        "receive": OPERATORS,
        "move": OPERATORS,
        "measure": OPERATORS,
        "damage": OPERATORS,
        "photos": STAFF_ROLES,  # upload checked below
    }
    filterset_class = WarehouseShipmentFilter
    search_fields = ["tracking_number", "internal_number", "description", "recipient_name", "customer__name"]
    ordering_fields = ["received_at", "status_changed_at", "destination_city", "weight_kg"]
    ordering = ["-status_changed_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "list":
            queryset = queryset.filter(status__in=services.ON_SITE)
        return queryset

    def _detail(self, shipment):
        shipment.refresh_from_db()
        return Response(ShipmentSerializer(shipment, context=self.get_serializer_context()).data)

    @extend_schema(
        parameters=[OpenApiParameter("code", str, required=True, description="Трек-номер, № груза или этикетка")],
        responses=ShipmentSerializer,
    )
    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """Find a shipment by a scanned/typed code: tracking number, internal number or package label."""
        raw = (request.query_params.get("code") or "").strip().upper()
        if not raw:
            raise ValidationError({"code": "Введите или отсканируйте код."})
        candidates = {raw}
        match = LABEL_RE.match(raw)
        if match and match.group("seq"):
            candidates.add(match.group("code"))
        base = Shipment.objects.filter(organization=self.organization)
        shipment = base.filter(Q(tracking_number__in=candidates) | Q(internal_number__in=candidates)).first()
        if shipment is None:
            raise NotFound("Груз с таким кодом не найден.")
        return Response(ShipmentSerializer(shipment, context=self.get_serializer_context()).data)

    @extend_schema(request=ReceiveSerializer, responses=ShipmentSerializer)
    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        shipment = self.get_object()
        data = self._validated(ReceiveSerializer)
        services.receive_shipment(shipment=shipment, user=request.user, role=self.membership.role, **data)
        return self._detail(shipment)

    @extend_schema(request=MoveSerializer, responses=ShipmentSerializer)
    @action(detail=True, methods=["post"])
    def move(self, request, pk=None):
        shipment = self.get_object()
        services.move_shipment(shipment=shipment, user=request.user, **self._validated(MoveSerializer))
        return self._detail(shipment)

    @extend_schema(request=MeasureSerializer, responses=ShipmentSerializer)
    @action(detail=True, methods=["post"])
    def measure(self, request, pk=None):
        shipment = self.get_object()
        services.record_measurement(shipment=shipment, user=request.user, **self._validated(MeasureSerializer))
        return self._detail(shipment)

    @extend_schema(request=DamageSerializer, responses=ShipmentSerializer)
    @action(detail=True, methods=["post"])
    def damage(self, request, pk=None):
        shipment = self.get_object()
        services.report_damage(shipment=shipment, user=request.user, **self._validated(DamageSerializer))
        return self._detail(shipment)

    @extend_schema(responses=WarehouseEventSerializer(many=True))
    @action(detail=True, methods=["get"])
    def events(self, request, pk=None):
        events = self.get_object().warehouse_events.select_related("location", "user")
        return Response(WarehouseEventSerializer(events, many=True).data)

    @extend_schema(methods=["GET"], responses=ShipmentPhotoSerializer(many=True))
    @extend_schema(methods=["POST"], request=PhotoUploadSerializer, responses={201: ShipmentPhotoSerializer})
    @action(detail=True, methods=["get", "post"], parser_classes=[MultiPartParser, FormParser])
    def photos(self, request, pk=None):
        shipment = self.get_object()
        if request.method == "GET":
            photos = shipment.photos.select_related("uploaded_by")
            return Response(ShipmentPhotoSerializer(photos, many=True).data)
        if self.membership.role not in OPERATORS:
            self.permission_denied(request, message="Недостаточно прав для этого действия.")
        data = self._validated(PhotoUploadSerializer)
        photo = services.upload_photo(
            shipment=shipment, user=request.user, upload=data["file"], caption=data["caption"]
        )
        return Response(ShipmentPhotoSerializer(photo).data, status=status.HTTP_201_CREATED)

    def _validated(self, serializer_class) -> dict:
        serializer = serializer_class(data=self.request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data
