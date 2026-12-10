from django.db.models import Count, ProtectedError
from rest_framework.exceptions import ValidationError

from apps.organizations.models import Role
from apps.organizations.viewsets import OrganizationScopedViewSet

from .models import Customer
from .serializers import CustomerSerializer

MANAGEMENT = {Role.OWNER, Role.MANAGER}


class CustomerViewSet(OrganizationScopedViewSet):
    """Clients of the company. Any staff member can read; OWNER and MANAGER can change."""

    queryset = Customer.objects.annotate(shipments_count=Count("shipments")).order_by("name", "id")
    serializer_class = CustomerSerializer
    action_roles = {"create": MANAGEMENT, "update": MANAGEMENT, "partial_update": MANAGEMENT, "destroy": MANAGEMENT}
    filterset_fields = ["is_active", "country", "city"]
    search_fields = ["name", "company_name", "phone", "email", "city"]
    ordering_fields = ["name", "created_at", "shipments_count"]

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError(
                {"detail": "У клиента есть грузы. Вместо удаления отключите его (неактивный)."}, code="customer_in_use"
            ) from None
