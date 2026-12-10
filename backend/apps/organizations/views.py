from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import Action, record

from . import services
from .models import STAFF_ROLES, Invitation, Membership, Role
from .permissions import OrganizationRolePermission
from .serializers import InvitationSerializer, MemberSerializer, OrganizationSerializer
from .tenancy import get_membership
from .viewsets import OrganizationScopedMixin


class CurrentOrganizationView(RetrieveUpdateAPIView):
    """The organization of the current request. Any staff member can read; only the OWNER can edit."""

    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated, OrganizationRolePermission]
    required_roles = STAFF_ROLES
    action_roles = {"patch": {Role.OWNER}, "put": {Role.OWNER}}
    http_method_names = ["get", "patch"]

    def get_object(self):
        return get_membership(self.request).organization

    def perform_update(self, serializer):
        before = {f: getattr(serializer.instance, f) for f in serializer.validated_data}
        organization = serializer.save()
        changed = {f: str(getattr(organization, f)) for f, old in before.items() if getattr(organization, f) != old}
        if changed:
            record(organization, self.request.user, Action.SETTINGS_CHANGED, organization, **changed)


class MemberViewSet(
    OrganizationScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Staff of the current organization. OWNER and MANAGER can view; only OWNER can change roles or access."""

    queryset = Membership.objects.select_related("user").exclude(role=Role.CLIENT)
    serializer_class = MemberSerializer
    required_roles = {Role.OWNER, Role.MANAGER}
    action_roles = {"update": {Role.OWNER}, "partial_update": {Role.OWNER}}
    http_method_names = ["get", "patch"]
    filterset_fields = ["role", "is_active"]
    search_fields = ["user__email", "user__full_name"]
    ordering_fields = ["created_at", "role"]

    def perform_update(self, serializer):
        services.update_membership(
            membership=serializer.instance,
            actor_membership=self.membership,
            role=serializer.validated_data.get("role"),
            is_active=serializer.validated_data.get("is_active"),
        )


class InvitationViewSet(
    OrganizationScopedMixin,
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Invite employees by email. OWNER only."""

    # Client-portal invitations are managed from the customer card (apps.tracking).
    queryset = Invitation.objects.select_related("invited_by", "organization").exclude(role=Role.CLIENT)
    serializer_class = InvitationSerializer
    required_roles = {Role.OWNER}

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("status") == "open":
            qs = qs.filter(accepted_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now())
        return qs

    def perform_create(self, serializer):
        serializer.instance = services.create_invitation(
            organization=self.organization,
            invited_by=self.request.user,
            email=serializer.validated_data["email"],
            role=serializer.validated_data["role"],
        )

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        services.revoke_invitation(self.get_object(), actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
