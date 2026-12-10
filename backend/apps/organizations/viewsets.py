from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import STAFF_ROLES
from .permissions import OrganizationRolePermission
from .tenancy import get_membership


class OrganizationScopedMixin:
    """Every queryset is filtered by the current organization; creates are bound to it.

    Objects of other organizations are invisible (404), never 403, so their IDs leak nothing.
    """

    permission_classes = [IsAuthenticated, OrganizationRolePermission]
    required_roles = STAFF_ROLES
    action_roles: dict = {}
    organization_field = "organization"

    @property
    def membership(self):
        return get_membership(self.request)

    @property
    def organization(self):
        return self.membership.organization

    def get_queryset(self):
        return super().get_queryset().filter(**{self.organization_field: self.organization})

    def perform_create(self, serializer):
        serializer.save(**{self.organization_field: self.organization})


class OrganizationScopedViewSet(OrganizationScopedMixin, viewsets.ModelViewSet):
    pass
