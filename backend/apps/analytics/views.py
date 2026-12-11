from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import Action, record
from apps.billing import services as billing
from apps.organizations.models import STAFF_ROLES, Role
from apps.organizations.permissions import OrganizationRolePermission
from apps.organizations.tenancy import get_membership

from . import export, metrics
from .period import parse_period
from .serializers import DashboardSerializer, ReportSerializer

PERIOD_PARAMS = [
    OpenApiParameter("period", str, enum=["today", "week", "month", "custom"], description="По умолчанию month"),
    OpenApiParameter("date_from", OpenApiTypes.DATE, description="Для custom"),
    OpenApiParameter("date_to", OpenApiTypes.DATE, description="Для custom"),
]
MANAGEMENT = {Role.OWNER, Role.MANAGER}


class _AnalyticsView(APIView):
    permission_classes = [IsAuthenticated, OrganizationRolePermission]

    @property
    def organization(self):
        return get_membership(self.request).organization


class _PaidAnalyticsView(_AnalyticsView):
    """Reports and exports are a plan feature (Business/Pro); the operational Dashboard is in every plan."""

    required_roles = MANAGEMENT

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        billing.require_feature(self.organization, "has_analytics")


class DashboardView(_AnalyticsView):
    """Operational numbers for every staff role. No money here."""

    required_roles = STAFF_ROLES

    @extend_schema(parameters=PERIOD_PARAMS, responses=DashboardSerializer)
    def get(self, request):
        data = metrics.dashboard(self.organization, parse_period(request.query_params))
        return Response(DashboardSerializer(data).data)


class ReportView(_PaidAnalyticsView):
    """Analytics for the owner and managers."""

    @extend_schema(parameters=PERIOD_PARAMS, responses=ReportSerializer)
    def get(self, request):
        data = metrics.report(self.organization, parse_period(request.query_params))
        return Response(ReportSerializer(data).data)


class ShipmentsExportView(_PaidAnalyticsView):
    @extend_schema(parameters=PERIOD_PARAMS, responses={(200, "text/csv"): OpenApiTypes.STR})
    def get(self, request):
        period = parse_period(request.query_params)
        response = HttpResponse(export.shipments_csv(self.organization, period), content_type="text/csv; charset=utf-8")
        name = f"shipments_{period.first_day:%Y%m%d}-{period.last_day:%Y%m%d}.csv"
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        record(self.organization, request.user, Action.DATA_EXPORTED, label=name)
        return response
