import django_filters

from .models import Shipment
from .statuses import ShipmentStatus


class ShipmentFilter(django_filters.FilterSet):
    status = django_filters.MultipleChoiceFilter(choices=ShipmentStatus.choices)
    created_from = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    created_to = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    planned_from = django_filters.DateFilter(field_name="planned_delivery_date", lookup_expr="gte")
    planned_to = django_filters.DateFilter(field_name="planned_delivery_date", lookup_expr="lte")
    origin_city = django_filters.CharFilter(lookup_expr="iexact")
    destination_city = django_filters.CharFilter(lookup_expr="iexact")

    class Meta:
        model = Shipment
        fields = ["status", "customer", "cargo_type", "origin_country", "destination_country", "currency"]
