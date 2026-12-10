import pytest
from django.urls import reverse
from rest_framework.exceptions import ValidationError

from apps.organizations.models import Role
from apps.shipments import services
from apps.shipments.statuses import TRANSITIONS, ShipmentStatus

from .factories import make_shipment

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    shipment = make_shipment(org_a)

    def move(status, comment="", user=manager.user):
        return client_for(user).post(
            reverse("shipment-change-status", args=[shipment.pk]), {"status": status, "comment": comment}
        )

    return shipment, move


def test_normal_warehouse_flow_is_recorded(setup):
    shipment, move = setup
    for status in ["RECEIVED", "IN_WAREHOUSE", "READY_FOR_DISPATCH"]:
        response = move(status, comment=f"→ {status}")
        assert response.status_code == 200, response.json()
        assert response.json()["status"] == status

    history = [(e.from_status, e.to_status, e.comment) for e in shipment.status_events.all()]
    assert history == [
        ("", "CREATED", "Груз создан"),
        ("CREATED", "RECEIVED", "→ RECEIVED"),
        ("RECEIVED", "IN_WAREHOUSE", "→ IN_WAREHOUSE"),
        ("IN_WAREHOUSE", "READY_FOR_DISPATCH", "→ READY_FOR_DISPATCH"),
    ]


@pytest.mark.parametrize("target", ["DELIVERED", "IN_TRANSIT", "IN_WAREHOUSE", "OUT_FOR_DELIVERY"])
def test_skipping_steps_is_rejected(setup, target):
    shipment, move = setup
    response = move(target)
    assert response.status_code == 400
    assert response.json()["error"]["details"]["status"]
    shipment.refresh_from_db()
    assert shipment.status == "CREATED"
    assert shipment.status_events.count() == 1


def test_trip_transitions_are_not_manual(setup):
    shipment, move = setup
    for status in ["RECEIVED", "IN_WAREHOUSE", "READY_FOR_DISPATCH"]:
        move(status)
    response = move("ASSIGNED_TO_TRIP")
    assert response.status_code == 400
    assert response.json()["error"]["details"]["status"] == "Этот статус меняется только через рейс."


def test_trip_service_can_perform_trip_transitions(setup):
    shipment, move = setup
    for status in ["RECEIVED", "IN_WAREHOUSE", "READY_FOR_DISPATCH"]:
        move(status)
    services.change_status(shipment=shipment, to_status="ASSIGNED_TO_TRIP", user=None, via_trip=True)
    shipment.refresh_from_db()
    assert shipment.status == "ASSIGNED_TO_TRIP"


@pytest.mark.parametrize(
    ("role", "target", "expected"),
    [
        (Role.WAREHOUSE, "RECEIVED", 200),
        (Role.DISPATCHER, "RECEIVED", 403),
        (Role.WAREHOUSE, "CANCELLED", 403),
        (Role.DISPATCHER, "CANCELLED", 403),
        (Role.OWNER, "CANCELLED", 200),
    ],
)
def test_status_permissions_by_role(setup, org_a, member, role, target, expected):
    _, move = setup
    staff = member(org_a, role)
    assert move(target, comment="причина", user=staff.user).status_code == expected


@pytest.mark.parametrize("target", ["EXCEPTION", "CANCELLED"])
def test_exception_and_cancel_require_reason(setup, target):
    _, move = setup
    move("RECEIVED")
    response = move(target)
    assert response.status_code == 400
    assert "comment" in response.json()["error"]["details"]


def test_exception_resolves_back_to_previous_status_only(setup):
    shipment, move = setup
    move("RECEIVED")
    move("IN_WAREHOUSE")
    assert move("EXCEPTION", comment="Повреждена упаковка").status_code == 200

    shipment.refresh_from_db()
    assert services.manual_targets(shipment, Role.MANAGER) == ["IN_WAREHOUSE", "CANCELLED"]
    assert move("READY_FOR_DISPATCH").status_code == 400
    assert move("IN_WAREHOUSE", comment="Переупаковали").status_code == 200


def test_final_statuses_have_no_exits(setup):
    _, move = setup
    move("CANCELLED", comment="дубль")
    assert move("RECEIVED").status_code == 400
    assert TRANSITIONS[ShipmentStatus.DELIVERED] == set() and TRANSITIONS[ShipmentStatus.CANCELLED] == set()


def test_allowed_transitions_depend_on_role(client_for, org_a, member):
    shipment = make_shipment(org_a)
    worker = member(org_a, Role.WAREHOUSE)
    dispatcher = member(org_a, Role.DISPATCHER)
    url = reverse("shipment-detail", args=[shipment.pk])
    assert client_for(worker.user).get(url).json()["allowed_transitions"] == ["RECEIVED"]
    assert client_for(dispatcher.user).get(url).json()["allowed_transitions"] == []


def test_history_endpoint(setup, client_for, org_a, member):
    shipment, move = setup
    move("RECEIVED", comment="Принят на складе Дордой")
    viewer = member(org_a, Role.DISPATCHER)
    history = client_for(viewer.user).get(reverse("shipment-history", args=[shipment.pk])).json()
    assert [h["to_status"] for h in history] == ["CREATED", "RECEIVED"]
    assert history[1]["to_status_label"] == "Принят"
    assert history[1]["comment"] == "Принят на складе Дордой"
    assert history[1]["user_name"]


def test_unknown_status_rejected_by_service(org_a):
    shipment = make_shipment(org_a)
    with pytest.raises(ValidationError):
        services.change_status(shipment=shipment, to_status="TELEPORTED", user=None, role=Role.OWNER)
