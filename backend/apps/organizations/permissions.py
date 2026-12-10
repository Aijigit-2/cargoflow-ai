from rest_framework.permissions import BasePermission

from .models import STAFF_ROLES
from .tenancy import get_membership


class OrganizationRolePermission(BasePermission):
    """Allows the request only if the user's role in the current organization is allowed for this action.

    Views declare `required_roles` (default: any staff role) and optionally `action_roles`
    ({"create": {Role.OWNER}, ...}) to narrow specific actions. CLIENT is never a staff role,
    so clients cannot use internal endpoints unless a view explicitly allows them.
    """

    message = "Недостаточно прав для этого действия."

    def has_permission(self, request, view) -> bool:
        membership = get_membership(request)
        action = getattr(view, "action", None) or request.method.lower()
        action_roles = getattr(view, "action_roles", {}) or {}
        allowed = action_roles.get(action, getattr(view, "required_roles", STAFF_ROLES))
        return membership.role in allowed
