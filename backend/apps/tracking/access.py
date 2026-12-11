"""Who is the client behind a portal request. Portal endpoints never use staff memberships."""

from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.permissions import BasePermission

from apps.organizations.models import Membership, Role
from apps.organizations.tenancy import ORGANIZATION_HEADER


def get_client_membership(request) -> Membership:
    cached = getattr(request, "_cargoflow_client_membership", None)
    if cached is not None:
        return cached
    user = request.user
    if not user or not user.is_authenticated:
        raise NotAuthenticated()
    memberships = Membership.objects.select_related("organization", "customer").filter(
        user=user, role=Role.CLIENT, is_active=True, organization__is_active=True, customer__isnull=False
    )
    slug = request.headers.get(ORGANIZATION_HEADER)
    found = list(memberships.filter(organization__slug=slug)[:1]) if slug else []
    if not found:
        # The header may point to a company where the user is staff; fall back to the only client access.
        found = list(memberships[:2])
        if len(found) != 1:
            raise PermissionDenied("Нет доступа к кабинету клиента.", code="no_client_access")
    request._cargoflow_client_membership = found[0]
    return found[0]


class IsPortalClient(BasePermission):
    message = "Нет доступа к кабинету клиента."

    def has_permission(self, request, view) -> bool:
        membership = get_client_membership(request)
        from apps.billing.services import require_feature

        require_feature(membership.organization, "has_client_portal")
        return True
