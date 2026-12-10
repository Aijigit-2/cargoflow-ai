from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Invoice, Plan


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = [
            "code",
            "name",
            "price_month",
            "currency",
            "max_staff",
            "max_shipments_month",
            "has_ocr",
            "has_analytics",
            "has_client_portal",
        ]


class UsageSerializer(serializers.Serializer):
    shipments_this_month = serializers.IntegerField()
    staff_seats = serializers.IntegerField()


class SubscriptionSerializer(serializers.Serializer):
    plan = PlanSerializer()
    status = serializers.ChoiceField(choices=["TRIAL", "ACTIVE", "GRACE", "EXPIRED", "CANCELLED"])
    is_working = serializers.BooleanField()
    ends_at = serializers.DateTimeField(allow_null=True)
    days_left = serializers.IntegerField(allow_null=True)
    requested_plan = PlanSerializer(allow_null=True)
    requested_at = serializers.DateTimeField(allow_null=True)
    usage = UsageSerializer()


class InvoiceSerializer(serializers.ModelSerializer):
    plan_name = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "number",
            "plan_name",
            "period_start",
            "period_end",
            "amount",
            "currency",
            "status",
            "paid_at",
            "payment_reference",
        ]

    @extend_schema_field(serializers.CharField())
    def get_plan_name(self, obj) -> str:
        return obj.plan.name


class PlanRequestSerializer(serializers.Serializer):
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.filter(is_public=True))
