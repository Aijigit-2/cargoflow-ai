"""All numbers come from the database of one organization. Nothing here is estimated or invented."""

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Min, OuterRef, Q, Subquery, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone

from apps.shipments.models import Shipment, StatusEvent
from apps.shipments.statuses import FINAL_STATUSES
from apps.shipments.statuses import ShipmentStatus as S
from apps.trips.models import Trip
from apps.trips.statuses import TripStatus as T

from .period import Period

IN_WAREHOUSE = [S.RECEIVED, S.IN_WAREHOUSE]
AWAITING_DISPATCH = [S.READY_FOR_DISPATCH, S.ASSIGNED_TO_TRIP]
ON_THE_WAY = [S.IN_TRANSIT, S.ARRIVED_AT_DESTINATION, S.OUT_FOR_DELIVERY]
ACTIVE_TRIPS = [T.PLANNED, T.LOADING, T.IN_TRANSIT, T.DELAYED]


def _shipments(org):
    return Shipment.objects.filter(organization=org)


def _events(org, period: Period, status):
    return StatusEvent.objects.filter(
        organization=org, to_status=status, created_at__gte=period.start, created_at__lt=period.end
    )


def overdue(org):
    """Planned delivery date has passed and the shipment is still not delivered or cancelled."""
    return _shipments(org).filter(planned_delivery_date__lt=timezone.localdate()).exclude(status__in=FINAL_STATUSES)


def _per_day(queryset, field: str, period: Period) -> dict:
    rows = queryset.annotate(day=TruncDate(field)).values("day").annotate(n=Count("id"))
    return {row["day"]: row["n"] for row in rows}


def dashboard(org, period: Period) -> dict:
    shipments = _shipments(org)
    current = shipments.aggregate(
        in_warehouse=Count("id", filter=Q(status__in=IN_WAREHOUSE)),
        awaiting_dispatch=Count("id", filter=Q(status__in=AWAITING_DISPATCH)),
        on_the_way=Count("id", filter=Q(status__in=ON_THE_WAY)),
        exceptions=Count("id", filter=Q(status=S.EXCEPTION)),
    )
    created = shipments.filter(created_at__gte=period.start, created_at__lt=period.end)
    delivered = _events(org, period, S.DELIVERED)
    created_by_day = _per_day(created, "created_at", period)
    delivered_by_day = _per_day(delivered, "created_at", period)
    recent = (
        StatusEvent.objects.filter(organization=org).select_related("shipment", "user").order_by("-created_at", "-id")
    )
    return {
        "period": {"date_from": period.first_day, "date_to": period.last_day},
        "kpi": {
            "created": created.count(),
            "delivered": delivered.count(),
            **current,
            "active_trips": Trip.objects.filter(organization=org, status__in=ACTIVE_TRIPS).count(),
            "overdue": overdue(org).count(),
        },
        "series": [
            {"date": day, "created": created_by_day.get(day, 0), "delivered": delivered_by_day.get(day, 0)}
            for day in period.days
        ],
        "recent_activity": [
            {
                "shipment_id": e.shipment_id,
                "internal_number": e.shipment.internal_number,
                "to_status": e.to_status,
                "to_status_label": e.get_to_status_display(),
                "user_name": (e.user.full_name or e.user.email) if e.user else None,
                "created_at": e.created_at,
            }
            for e in recent[:10]
        ],
        "alerts": {
            "overdue": list(overdue(org).order_by("planned_delivery_date").values(
                "id", "internal_number", "destination_city", "planned_delivery_date", "status"
            )[:5]),
            "exceptions": list(shipments.filter(status=S.EXCEPTION).order_by("-status_changed_at").values(
                "id", "internal_number", "destination_city", "status_changed_at"
            )[:5]),
        },
    }  # fmt: skip


def _avg_hours(queryset, start: str, end: str) -> float | None:
    duration = ExpressionWrapper(F(end) - F(start), output_field=DurationField())
    value = queryset.aggregate(avg=Avg(duration, output_field=DurationField()))["avg"]
    return round(value.total_seconds() / 3600, 1) if value is not None else None


def report(org, period: Period) -> dict:
    shipments = _shipments(org)
    first_departure = StatusEvent.objects.filter(shipment=OuterRef("pk"), to_status=S.IN_TRANSIT).values("shipment")
    first_departure = first_departure.annotate(at=Min("created_at")).values("at")
    delivered_at = StatusEvent.objects.filter(shipment=OuterRef("pk"), to_status=S.DELIVERED).values("shipment")
    delivered_at = delivered_at.annotate(at=Min("created_at")).values("at")

    delivered = shipments.annotate(delivered_at=Subquery(delivered_at)).filter(
        delivered_at__gte=period.start, delivered_at__lt=period.end
    )
    departed = shipments.annotate(departed_at=Subquery(first_departure)).filter(
        departed_at__gte=period.start, departed_at__lt=period.end, received_at__isnull=False
    )
    created = shipments.filter(created_at__gte=period.start, created_at__lt=period.end)
    late = [
        s for s in delivered.filter(planned_delivery_date__isnull=False).only("planned_delivery_date")
        if timezone.localtime(s.delivered_at).date() > s.planned_delivery_date
    ]  # fmt: skip
    today = timezone.localdate()
    months_back = today.year * 12 + today.month - 1 - 11  # this month and the 11 before it
    since = today.replace(year=months_back // 12, month=months_back % 12 + 1, day=1)
    return {
        "period": {"date_from": period.first_day, "date_to": period.last_day},
        "created": created.count(),
        "delivered": delivered.count(),
        "avg_delivery_hours": _avg_hours(delivered, "created_at", "delivered_at"),
        "avg_warehouse_hours": _avg_hours(departed, "received_at", "departed_at"),
        "delivered_late": len(late),
        "exceptions": _events(org, period, S.EXCEPTION).values("shipment").distinct().count(),
        "overdue_now": overdue(org).count(),
        "by_destination": list(
            created.values("destination_country", "destination_city")
            .annotate(count=Count("id"))
            .order_by("-count", "destination_city")[:10]
        ),
        "by_month": [
            {"month": row["month"].strftime("%Y-%m"), "count": row["count"]}
            for row in shipments.filter(created_at__date__gte=since)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(count=Count("id"))
            .order_by("month")
        ],
        # Transport price of shipments delivered in the period, per currency. Not revenue: payments are not tracked.
        "delivered_price_by_currency": list(
            delivered.filter(price__isnull=False)
            .values("currency")
            .annotate(total=Sum("price"), shipments=Count("id"))
            .order_by("currency")
        ),
    }  # fmt: skip
