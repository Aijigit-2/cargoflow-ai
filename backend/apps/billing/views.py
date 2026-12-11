from drf_spectacular.utils import extend_schema
from rest_framework import mixins
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet

from apps.organizations.models import STAFF_ROLES, Role
from apps.organizations.permissions import OrganizationRolePermission
from apps.organizations.tenancy import get_membership
from apps.organizations.viewsets import OrganizationScopedMixin

from . import services
from .models import Invoice, Plan
from .serializers import InvoiceSerializer, PlanRequestSerializer, PlanSerializer, SubscriptionSerializer


def subscription_payload(organization) -> dict:
    subscription = services.get_subscription(organization)
    effective = services.state(subscription)
    return {
        "plan": subscription.plan,
        "status": effective.state,
        "is_working": effective.is_working,
        "ends_at": effective.ends_at,
        "days_left": effective.days_left,
        "requested_plan": subscription.requested_plan,
        "requested_at": subscription.requested_at,
        "usage": services.usage(organization),
    }


class _BillingView(APIView):
    permission_classes = [IsAuthenticated, OrganizationRolePermission]


class SubscriptionView(_BillingView):
    """Current plan and state. Every employee sees it (the UI hides unavailable features)."""

    required_roles = STAFF_ROLES

    @extend_schema(responses=SubscriptionSerializer)
    def get(self, request):
        organization = get_membership(request).organization
        return Response(SubscriptionSerializer(subscription_payload(organization)).data)


class PlanListView(_BillingView):
    required_roles = STAFF_ROLES

    @extend_schema(responses=PlanSerializer(many=True))
    def get(self, request):
        return Response(PlanSerializer(Plan.objects.filter(is_public=True), many=True).data)


class PlanRequestView(_BillingView):
    """The owner asks for a plan; the platform admin activates it after the payment arrives."""

    required_roles = {Role.OWNER}

    @extend_schema(request=PlanRequestSerializer, responses=SubscriptionSerializer)
    def post(self, request):
        membership = get_membership(request)
        serializer = PlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_plan_change(
            organization=membership.organization, plan=serializer.validated_data["plan"], user=request.user
        )
        return Response(SubscriptionSerializer(subscription_payload(membership.organization)).data)


class InvoiceViewSet(OrganizationScopedMixin, mixins.ListModelMixin, GenericViewSet):
    """Billing history — owner only."""

    queryset = Invoice.objects.select_related("plan")
    serializer_class = InvoiceSerializer
    required_roles = {Role.OWNER}
