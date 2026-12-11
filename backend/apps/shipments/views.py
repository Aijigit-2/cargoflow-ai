from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.pdf import PDF_RESPONSE, pdf_response
from apps.organizations.models import STAFF_ROLES, Role
from apps.organizations.viewsets import OrganizationScopedViewSet

from . import services
from .filters import ShipmentFilter
from .labels import render_labels
from .models import Shipment
from .serializers import (
    PackageSerializer,
    ShipmentListSerializer,
    ShipmentSerializer,
    StatusChangeSerializer,
    StatusEventSerializer,
)

MANAGEMENT = {Role.OWNER, Role.MANAGER}
PACKAGE_EDITORS = MANAGEMENT | {Role.WAREHOUSE}


class ShipmentViewSet(OrganizationScopedViewSet):
    """Shipments (cargo orders) of the current organization."""

    queryset = Shipment.objects.select_related("customer", "created_by")
    serializer_class = ShipmentSerializer
    action_roles = {
        "create": MANAGEMENT,
        "update": MANAGEMENT,
        "partial_update": MANAGEMENT,
        "destroy": MANAGEMENT,
        "change_status": STAFF_ROLES,  # per-status rules are enforced in services.change_status
        "packages": STAFF_ROLES,
        "delete_package": PACKAGE_EDITORS,
        "labels": STAFF_ROLES,
    }
    filterset_class = ShipmentFilter
    search_fields = [
        "tracking_number",
        "internal_number",
        "description",
        "sender_name",
        "sender_phone",
        "recipient_name",
        "recipient_phone",
        "customer__name",
        "customer__company_name",
    ]
    ordering_fields = ["created_at", "planned_delivery_date", "weight_kg", "status", "internal_number"]

    def get_serializer_class(self):
        if self.action == "list":
            return ShipmentListSerializer
        return super().get_serializer_class()

    def perform_create(self, serializer):
        serializer.instance = services.create_shipment(
            organization=self.organization, user=self.request.user, **serializer.validated_data
        )

    def perform_update(self, serializer):
        serializer.instance = services.update_shipment(shipment=serializer.instance, **serializer.validated_data)

    def perform_destroy(self, instance):
        services.delete_shipment(instance, actor=self.request.user)

    @extend_schema(request=StatusChangeSerializer, responses=ShipmentSerializer)
    @action(detail=True, methods=["post"], url_path="status")
    def change_status(self, request, pk=None):
        shipment = self.get_object()
        serializer = StatusChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_status(
            shipment=shipment,
            to_status=serializer.validated_data["status"],
            comment=serializer.validated_data["comment"],
            user=request.user,
            role=self.membership.role,
        )
        shipment.refresh_from_db()
        return Response(ShipmentSerializer(shipment, context=self.get_serializer_context()).data)

    @extend_schema(responses=StatusEventSerializer(many=True))
    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        events = self.get_object().status_events.select_related("user")
        return Response(StatusEventSerializer(events, many=True).data)

    @extend_schema(methods=["GET"], responses=PackageSerializer(many=True))
    @extend_schema(methods=["POST"], request=PackageSerializer, responses={201: PackageSerializer})
    @action(detail=True, methods=["get", "post"])
    def packages(self, request, pk=None):
        shipment = self.get_object()
        if request.method == "GET":
            return Response(PackageSerializer(shipment.packages.all(), many=True).data)
        if self.membership.role not in PACKAGE_EDITORS:
            self.permission_denied(request, message="Недостаточно прав для этого действия.")
        serializer = PackageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        package = services.add_package(shipment=shipment, **serializer.validated_data)
        return Response(PackageSerializer(package).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None})
    @action(detail=True, methods=["delete"], url_path=r"packages/(?P<package_id>\d+)")
    def delete_package(self, request, pk=None, package_id=None):
        shipment = self.get_object()
        services.delete_package(get_object_or_404(shipment.packages, pk=package_id))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses=PDF_RESPONSE)
    @action(detail=True, methods=["get"])
    def labels(self, request, pk=None):
        """Printable 100×150 mm labels: one per package (or per piece when there are no packages)."""
        shipment = self.get_object()
        return pdf_response(render_labels(shipment), f"labels-{shipment.internal_number}.pdf")
