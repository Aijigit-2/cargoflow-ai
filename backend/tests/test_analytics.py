"""Dashboard and analytics: numbers from the database only, per company, per period, by role."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.organizations.models import Role
from apps.shipments.models import Shipment, StatusEvent
from apps.shipments.services import change_status
from apps.trips.models import Trip

from .factories import make_shipment
from .notifications_helpers import advance

pytestmark = pytest.mark.django_db
DASHBOARD = reverse("analytics-dashboard")
REPORT = reverse("analytics-report")
EXPORT = reverse("analytics-export")


@pytest.fixture
def owner(org_a, member):
    return member(org_a, Role.OWNER)


def backdate(shipment, days: int):
    moment = timezone.now() - timedelta(days=days)
    Shipment.objects.filter(pk=shipment.pk).update(created_at=moment)
    StatusEvent.objects.filter(shipment=shipment, to_status="CREATED").update(created_at=moment)


def test_dashboard_counts_current_state_and_period(client_for, org_a, org_b, owner):
    user = owner.user
    make_shipment(org_a, user)  # CREATED
    advance(make_shipment(org_a, user), user, "IN_WAREHOUSE")
    advance(make_shipment(org_a, user), user, "ASSIGNED_TO_TRIP")
    advance(make_shipment(org_a, user), user, "IN_TRANSIT")
    advance(make_shipment(org_a, user), user, "DELIVERED")
    problem = make_shipment(org_a, user)
    advance(problem, user, "RECEIVED")
    change_status(shipment=problem, to_status="EXCEPTION", user=user, role=Role.OWNER, comment="Повреждение")
    late = make_shipment(org_a, user, planned_delivery_date=timezone.localdate() - timedelta(days=2))
    old = make_shipment(org_a, user)
    backdate(old, 45)  # outside the 30-day period
    for _ in range(3):
        make_shipment(org_b)  # another company: never counted
    for number, status in (("T-1", "LOADING"), ("T-2", "COMPLETED")):
        Trip.objects.create(organization=org_a, number=number, origin_country="KG", origin_city="Бишкек",
                            destination_country="KZ", destination_city="Алматы",
                            planned_departure_at=timezone.now(), status=status)  # fmt: skip

    body = client_for(user).get(DASHBOARD).json()
    assert body["kpi"] == {
        "created": 7,
        "delivered": 1,
        "in_warehouse": 1,
        "awaiting_dispatch": 1,
        "on_the_way": 1,
        "exceptions": 1,
        "active_trips": 1,
        "overdue": 1,
    }
    assert len(body["series"]) == 30
    today = body["series"][-1]
    assert today["date"] == timezone.localdate().isoformat()
    assert today == {"date": today["date"], "created": 7, "delivered": 1}
    assert body["alerts"]["overdue"][0]["internal_number"] == late.internal_number
    assert body["alerts"]["exceptions"][0]["id"] == problem.pk
    recent = [(a["internal_number"], a["to_status"]) for a in body["recent_activity"]]
    assert recent[0] == (late.internal_number, "CREATED")  # newest first
    assert (problem.internal_number, "EXCEPTION") in recent
    assert len(body["recent_activity"]) == 10

    # A wider custom period includes the old shipment.
    since = (timezone.localdate() - timedelta(days=60)).isoformat()
    custom = client_for(user).get(
        DASHBOARD, {"period": "custom", "date_from": since, "date_to": timezone.localdate().isoformat()}
    )
    assert custom.json()["kpi"]["created"] == 8
    assert client_for(user).get(DASHBOARD, {"period": "today"}).json()["kpi"]["created"] == 7


@pytest.mark.parametrize(
    "params",
    [
        {"period": "year"},
        {"period": "custom", "date_from": "2026-12-10", "date_to": "2026-12-01"},
        {"period": "custom", "date_from": "2024-01-01", "date_to": "2026-12-01"},
        {"period": "custom", "date_from": "10.12.2026", "date_to": "2026-12-01"},
    ],
)
def test_invalid_periods_are_rejected(client_for, owner, params):
    response = client_for(owner.user).get(DASHBOARD, params)
    assert response.status_code == 400
    assert response.json()["error"]["reason"] in {"invalid_period", "invalid_date"}


def test_empty_company_gets_zeros_not_made_up_numbers(client_for, owner):
    body = client_for(owner.user).get(DASHBOARD, {"period": "week"}).json()
    assert set(body["kpi"].values()) == {0}
    assert len(body["series"]) == 7 and all(p["created"] == 0 for p in body["series"])
    report = client_for(owner.user).get(REPORT).json()
    assert report["avg_delivery_hours"] is None and report["avg_warehouse_hours"] is None
    assert report["delivered_price_by_currency"] == []


def test_report_times_delays_and_prices_per_currency(client_for, org_a, owner):
    user = owner.user
    fast = make_shipment(org_a, user, price="1000.00", currency="KGS", planned_delivery_date=timezone.localdate())
    slow = make_shipment(
        org_a, user, price="50.00", currency="USD", planned_delivery_date=timezone.localdate() - timedelta(days=1)
    )
    for shipment, created_days_ago in ((fast, 2), (slow, 6)):
        advance(shipment, user, "DELIVERED")
        backdate(shipment, created_days_ago)
    # Received 3 days ago, departed 1 day ago → 2 days in the warehouse for `slow`.
    Shipment.objects.filter(pk__in=[fast.pk, slow.pk]).update(received_at=timezone.now() - timedelta(days=3))
    StatusEvent.objects.filter(shipment__in=[fast, slow], to_status="IN_TRANSIT").update(
        created_at=timezone.now() - timedelta(days=1)
    )

    body = client_for(user).get(REPORT).json()
    assert body["delivered"] == 2
    assert body["avg_delivery_hours"] == pytest.approx(96.0, abs=0.5)
    assert body["avg_warehouse_hours"] == pytest.approx(48.0, abs=0.5)
    assert body["delivered_late"] == 1
    assert body["delivered_price_by_currency"] == [
        {"currency": "KGS", "total": "1000.00", "shipments": 1},
        {"currency": "USD", "total": "50.00", "shipments": 1},
    ]
    assert body["by_destination"] == [{"destination_country": "KG", "destination_city": "Бишкек", "count": 2}]
    assert body["by_month"][-1] == {"month": timezone.localdate().strftime("%Y-%m"), "count": 2}
    assert sum(Decimal(r["total"]) for r in body["delivered_price_by_currency"]) == Decimal(
        "1050.00"
    )  # per currency, never summed in UI


@pytest.mark.parametrize(
    ("role", "dashboard", "report"),
    [
        (Role.OWNER, 200, 200),
        (Role.MANAGER, 200, 200),
        (Role.DISPATCHER, 200, 403),
        (Role.WAREHOUSE, 200, 403),
        (Role.CLIENT, 403, 403),
    ],
)
def test_analytics_roles(client_for, org_a, member, role, dashboard, report):
    client = client_for(member(org_a, role).user)
    assert client.get(DASHBOARD).status_code == dashboard
    assert client.get(REPORT).status_code == report
    assert client.get(EXPORT).status_code == report


def test_csv_export_contains_only_own_shipments_of_the_period(client_for, org_a, org_b, owner):
    mine = make_shipment(org_a, owner.user, price="1500.50")
    old = make_shipment(org_a, owner.user)
    backdate(old, 40)
    make_shipment(org_b)
    response = client_for(owner.user).get(EXPORT, {"period": "month"})
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert "attachment" in response["Content-Disposition"]
    text = response.content.decode("utf-8")
    assert text.startswith("﻿Трек-номер;")
    rows = text.strip().splitlines()
    assert len(rows) == 2
    assert mine.tracking_number in rows[1] and "1500,50" in rows[1]
