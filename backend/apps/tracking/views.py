"""Public tracking page API and the staff side: tracking links and client-portal access."""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.customers.models import Customer
from apps.organizations import services as org_services
from apps.organizations.models import STAFF_ROLES, Role
from apps.organizations.viewsets import OrganizationScopedMixin
from apps.shipments.models import Shipment

from . import services
from .serializers import (
    ClientInviteSerializer,
    PortalAccessSerializer,
    PublicTrackingSerializer,
    TrackingLinkSerializer,
)

MANAGEMENT = {Role.OWNER, Role.MANAGER}
LINK_ROLES = MANAGEMENT | {Role.DISPATCHER}


class PublicTrackingView(APIView):
    """Anyone with the link. Unknown, revoked and disabled links all return the same 404."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "tracking"

    @extend_schema(responses=PublicTrackingSerializer, auth=[])
    def get(self, request, token):
        shipment = services.find_public_shipment(token)
        if shipment is None:
            raise NotFound("Ссылка недействительна или отслеживание отключено.")
        response = Response(PublicTrackingSerializer(shipment).data)
        response["Cache-Control"] = "no-store"
        response["X-Robots-Tag"] = "noindex, nofollow"
        response["Referrer-Policy"] = "no-referrer"
        return response


class ShipmentTrackingLinkView(OrganizationScopedMixin, GenericAPIView):
    """The public link of a shipment. Staff can see it; OWNER, MANAGER, DISPATCHER create and revoke it."""

    queryset = Shipment.objects.select_related("organization")
    serializer_class = TrackingLinkSerializer
    required_roles = STAFF_ROLES
    action_roles = {"post": LINK_ROLES, "delete": LINK_ROLES}

    def get(self, request, pk):
        shipment = self.get_object()
        return Response(TrackingLinkSerializer.build(shipment, services.active_link(shipment)))

    @extend_schema(request=None)
    def post(self, request, pk):
        shipment = self.get_object()
        link = services.get_or_create_link(shipment=shipment, user=request.user)
        return Response(TrackingLinkSerializer.build(shipment, link))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.revoke_link(self.get_object(), actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class _CustomerScoped(OrganizationScopedMixin, GenericAPIView):
    queryset = Customer.objects.all()
    required_roles = MANAGEMENT

    def access_data(self, customer) -> dict:
        return PortalAccessSerializer(
            {
                "members": services.client_memberships(customer),
                "invitations": services.open_client_invitations(customer),
            }
        ).data


class CustomerPortalAccessView(_CustomerScoped):
    """Who of this customer can sign in to the client portal; invite a new contact by email."""

    serializer_class = PortalAccessSerializer

    def get(self, request, pk):
        return Response(self.access_data(self.get_object()))

    @extend_schema(request=ClientInviteSerializer, responses={201: PortalAccessSerializer})
    def post(self, request, pk):
        customer = self.get_object()
        serializer = ClientInviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.invite_client(customer=customer, email=serializer.validated_data["email"], invited_by=request.user)
        return Response(self.access_data(customer), status=status.HTTP_201_CREATED)


class CustomerPortalMemberView(_CustomerScoped):
    serializer_class = PortalAccessSerializer

    @extend_schema(responses={204: None})
    def delete(self, request, pk, member_id):
        membership = get_object_or_404(services.client_memberships(self.get_object()), pk=member_id)
        services.revoke_client_access(membership, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomerPortalInvitationView(_CustomerScoped):
    serializer_class = PortalAccessSerializer

    @extend_schema(responses={204: None})
    def delete(self, request, pk, invitation_id):
        invitation = get_object_or_404(services.open_client_invitations(self.get_object()), pk=invitation_id)
        org_services.revoke_invitation(invitation, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
