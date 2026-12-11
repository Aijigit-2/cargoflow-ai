import django_filters
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core.pdf import PDF_RESPONSE, pdf_response
from apps.organizations.models import STAFF_ROLES, Role
from apps.organizations.viewsets import OrganizationScopedViewSet

from . import services
from .models import Trip
from .pdf import render_manifest
from .serializers import (
    AddShipmentsSerializer,
    TripActionSerializer,
    TripItemSerializer,
    TripListSerializer,
    TripSerializer,
    TripStatusEventSerializer,
)
from .statuses import TripStatus

DISPATCH = {Role.OWNER, Role.MANAGER, Role.DISPATCHER}


class TripFilter(django_filters.FilterSet):
    status = django_filters.MultipleChoiceFilter(choices=TripStatus.choices)
    departure_from = django_filters.DateFilter(field_name="planned_departure_at", lookup_expr="date__gte")
    departure_to = django_filters.DateFilter(field_name="planned_departure_at", lookup_expr="date__lte")
    destination_city = django_filters.CharFilter(lookup_expr="iexact")

    class Meta:
        model = Trip
        fields = ["status", "destination_country"]


class TripViewSet(OrganizationScopedViewSet):
    """Trips (vehicle runs). OWNER, MANAGER and DISPATCHER manage; WAREHOUSE can view and print the manifest."""

    queryset = services.with_totals(Trip.objects.order_by("-planned_departure_at", "-id"))
    serializer_class = TripSerializer
    action_roles = {
        "create": DISPATCH,
        "update": DISPATCH,
        "partial_update": DISPATCH,
        "destroy": DISPATCH,
        "shipments": STAFF_ROLES,  # changes checked below
        "remove_shipment": DISPATCH,
        "trip_action": DISPATCH,
    }
    filterset_class = TripFilter
    search_fields = ["number", "vehicle_number", "driver_name", "carrier_name", "destination_city"]
    ordering_fields = ["planned_departure_at", "number", "status", "created_at"]

    def get_serializer_class(self):
        return TripListSerializer if self.action == "list" else super().get_serializer_class()

    def perform_create(self, serializer):
        serializer.instance = services.create_trip(
            organization=self.organization, user=self.request.user, **serializer.validated_data
        )

    def perform_update(self, serializer):
        serializer.instance = services.update_trip(trip=serializer.instance, **serializer.validated_data)

    def perform_destroy(self, instance):
        if instance.status != TripStatus.PLANNED or instance.items.exists():
            raise ValidationError({"detail": "В рейсе уже были грузы — отмените его вместо удаления."}, "trip_in_use")
        instance.delete()

    def _fresh(self, trip):
        trip = self.get_queryset().get(pk=trip.pk)
        return Response(TripSerializer(trip, context=self.get_serializer_context()).data)

    @extend_schema(methods=["GET"], responses=TripItemSerializer(many=True))
    @extend_schema(methods=["POST"], request=AddShipmentsSerializer, responses={201: TripItemSerializer(many=True)})
    @action(detail=True, methods=["get", "post"])
    def shipments(self, request, pk=None):
        trip = self.get_object()
        context = self.get_serializer_context()
        if request.method == "GET":
            items = services.current_items(trip).select_related("added_by")
            return Response(TripItemSerializer(items, many=True, context=context).data)
        if self.membership.role not in DISPATCH:
            self.permission_denied(request, message="Недостаточно прав для этого действия.")
        serializer = AddShipmentsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        items = services.add_shipments(trip=trip, user=request.user, **serializer.validated_data)
        return Response(TripItemSerializer(items, many=True, context=context).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None})
    @action(detail=True, methods=["delete"], url_path=r"shipments/(?P<shipment_id>\d+)")
    def remove_shipment(self, request, pk=None, shipment_id=None):
        trip = self.get_object()
        item = get_object_or_404(trip.items.filter(is_active=True), shipment_id=shipment_id)
        services.remove_shipment(trip=trip, shipment=item.shipment, user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=TripActionSerializer, responses=TripSerializer)
    @action(detail=True, methods=["post"], url_path="action")
    def trip_action(self, request, pk=None):
        trip = self.get_object()
        serializer = TripActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name, comment = serializer.validated_data["action"], serializer.validated_data["comment"]
        handlers = {"DEPART": services.depart, "ARRIVE": services.arrive, "CANCEL": services.cancel}
        if name in handlers:
            handlers[name](trip=trip, user=request.user, comment=comment)
        else:
            services.set_status(trip=trip, to_status=name, user=request.user, comment=comment)
        return self._fresh(trip)

    @extend_schema(responses=TripStatusEventSerializer(many=True))
    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        events = self.get_object().status_events.select_related("user")
        return Response(TripStatusEventSerializer(events, many=True).data)

    @extend_schema(responses=PDF_RESPONSE)
    @action(detail=True, methods=["get"])
    def manifest(self, request, pk=None):
        trip = self.get_object()
        return pdf_response(render_manifest(trip), f"manifest-{trip.number}.pdf")
