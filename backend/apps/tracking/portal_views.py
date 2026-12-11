"""Client portal (/api/v1/portal/): a CLIENT sees only the shipments of the customer bound to their access."""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.documents.serializers import FileLinkSerializer
from apps.shipments.models import Shipment

from . import services
from .access import IsPortalClient, get_client_membership
from .serializers import (
    PortalMeSerializer,
    PortalShipmentListSerializer,
    PortalShipmentSerializer,
    TrackingLinkSerializer,
)


class PortalMeView(APIView):
    permission_classes = [IsAuthenticated, IsPortalClient]

    @extend_schema(responses=PortalMeSerializer)
    def get(self, request):
        return Response(PortalMeSerializer(get_client_membership(request)).data)


class PortalShipmentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated, IsPortalClient]
    lookup_field = "tracking_number"
    lookup_value_regex = "[A-Z0-9]{4,16}"
    filterset_fields = ["status"]
    search_fields = ["tracking_number", "description", "destination_city", "recipient_name"]
    ordering_fields = ["created_at", "status_changed_at", "planned_delivery_date"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # schema generation has no client
            return Shipment.objects.none()
        membership = get_client_membership(self.request)
        return (
            Shipment.objects.select_related("organization")
            .filter(organization=membership.organization, customer=membership.customer)
            .order_by("-created_at", "-id")
        )

    def get_serializer_class(self):
        return PortalShipmentListSerializer if self.action == "list" else PortalShipmentSerializer

    @extend_schema(request=None, responses=TrackingLinkSerializer)
    @action(detail=True, methods=["get", "post"], url_path="tracking-link")
    def tracking_link(self, request, tracking_number=None):
        """The shareable public link; POST creates it if the company allows public tracking."""
        shipment = self.get_object()
        if request.method == "POST":
            link = services.get_or_create_link(shipment=shipment, user=request.user)
        else:
            link = services.active_link(shipment)
        return Response(TrackingLinkSerializer.build(shipment, link))

    @extend_schema(responses=FileLinkSerializer)
    @action(detail=True, methods=["get"], url_path=r"documents/(?P<document_id>\d+)/file")
    def document_file(self, request, tracking_number=None, document_id=None):
        """Signed link to a document the company shared with the client. Anything else is 404."""
        shipment = self.get_object()
        document = get_object_or_404(shipment.documents.filter(visible_to_client=True), pk=document_id)
        return Response(FileLinkSerializer.for_document(document))
