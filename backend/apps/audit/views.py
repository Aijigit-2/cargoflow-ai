import django_filters
from rest_framework import mixins
from rest_framework.viewsets import GenericViewSet

from apps.organizations.models import Role
from apps.organizations.viewsets import OrganizationScopedMixin

from .models import Action, AuditLog
from .serializers import AuditLogSerializer


class AuditFilter(django_filters.FilterSet):
    action = django_filters.ChoiceFilter(choices=Action.choices)
    date_from = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = AuditLog
        fields = ["action"]


class AuditLogViewSet(OrganizationScopedMixin, mixins.ListModelMixin, GenericViewSet):
    """Read-only for the owner. Nobody can edit or delete entries through the API."""

    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    filterset_class = AuditFilter
    required_roles = {Role.OWNER}
