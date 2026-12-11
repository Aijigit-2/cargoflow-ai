"""Response schemas (for OpenAPI and the frontend types)."""

from rest_framework import serializers


class PeriodSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()


class KpiSerializer(serializers.Serializer):
    created = serializers.IntegerField(help_text="Создано грузов за период")
    delivered = serializers.IntegerField(help_text="Доставлено за период")
    in_warehouse = serializers.IntegerField(help_text="Сейчас: принят или на складе")
    awaiting_dispatch = serializers.IntegerField(help_text="Сейчас: готов к отправке или назначен в рейс")
    on_the_way = serializers.IntegerField(help_text="Сейчас: в пути, прибыл, на доставке")
    exceptions = serializers.IntegerField(help_text="Сейчас в статусе «Проблема»")
    active_trips = serializers.IntegerField()
    overdue = serializers.IntegerField(help_text="Плановая дата прошла, груз не доставлен")


class SeriesPointSerializer(serializers.Serializer):
    date = serializers.DateField()
    created = serializers.IntegerField()
    delivered = serializers.IntegerField()


class ActivitySerializer(serializers.Serializer):
    shipment_id = serializers.IntegerField()
    internal_number = serializers.CharField()
    to_status = serializers.CharField()
    to_status_label = serializers.CharField()
    user_name = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()


class OverdueSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    internal_number = serializers.CharField()
    destination_city = serializers.CharField()
    planned_delivery_date = serializers.DateField()
    status = serializers.CharField()


class ExceptionAlertSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    internal_number = serializers.CharField()
    destination_city = serializers.CharField()
    status_changed_at = serializers.DateTimeField()


class AlertsSerializer(serializers.Serializer):
    overdue = OverdueSerializer(many=True)
    exceptions = ExceptionAlertSerializer(many=True)


class DashboardSerializer(serializers.Serializer):
    period = PeriodSerializer()
    kpi = KpiSerializer()
    series = SeriesPointSerializer(many=True)
    recent_activity = ActivitySerializer(many=True)
    alerts = AlertsSerializer()


class DestinationSerializer(serializers.Serializer):
    destination_country = serializers.CharField()
    destination_city = serializers.CharField()
    count = serializers.IntegerField()


class MonthSerializer(serializers.Serializer):
    month = serializers.CharField(help_text="ГГГГ-ММ")
    count = serializers.IntegerField()


class PriceTotalSerializer(serializers.Serializer):
    currency = serializers.CharField()
    total = serializers.DecimalField(max_digits=16, decimal_places=2)
    shipments = serializers.IntegerField()


class ReportSerializer(serializers.Serializer):
    period = PeriodSerializer()
    created = serializers.IntegerField()
    delivered = serializers.IntegerField()
    avg_delivery_hours = serializers.FloatField(allow_null=True, help_text="От создания до «Доставлен», часы")
    avg_warehouse_hours = serializers.FloatField(allow_null=True, help_text="От приёма до отправки рейсом, часы")
    delivered_late = serializers.IntegerField()
    exceptions = serializers.IntegerField()
    overdue_now = serializers.IntegerField()
    by_destination = DestinationSerializer(many=True)
    by_month = MonthSerializer(many=True)
    delivered_price_by_currency = PriceTotalSerializer(many=True)
