"""Resolve the organization a request acts on, from the authenticated user's memberships.

The organization is NEVER taken from the request body. With several memberships the client
chooses one with the `X-Organization` header (organization slug); otherwise the single
active membership is used.
"""

from rest_framework.exceptions import NotAuthenticated, PermissionDenied, ValidationError

from .models import Membership

ORGANIZATION_HEADER = "X-Organization"


def get_membership(request) -> Membership:
    cached = getattr(request, "_cargoflow_membership", None)
    if cached is not None:
        return cached

    user = request.user
    if not user or not user.is_authenticated:
        raise NotAuthenticated()

    memberships = Membership.objects.select_related("organization").filter(
        user=user, is_active=True, organization__is_active=True
    )
    slug = request.headers.get(ORGANIZATION_HEADER)
    if slug:
        membership = memberships.filter(organization__slug=slug).first()
        if membership is None:
            raise PermissionDenied("Нет доступа к этой организации.", code="organization_forbidden")
    else:
        found = list(memberships[:2])
        if not found:
            raise PermissionDenied("Пользователь не состоит ни в одной организации.", code="no_organization")
        if len(found) > 1:
            raise ValidationError(
                {"organization": f"Укажите организацию в заголовке {ORGANIZATION_HEADER}."},
                code="organization_required",
            )
        membership = found[0]

    request._cargoflow_membership = membership
    return membership
