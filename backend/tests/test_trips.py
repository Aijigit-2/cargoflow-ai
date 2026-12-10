from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.organizations.models import Role
from apps.trips import services
from apps.trips.models import Trip, TripShipment

from .factories import make_ready_shipment, make_shipment

pytestmark = pytest.mark.django_db


def trip_payload(**overrides):
    data = {
        "origin_country": "KG",
        "origin_city": "Бишкек",
        "destination_country": "KZ",
        "destination_city": "Алматы",
        "planned_departure_at": (timezone.now() + timedelta(days=1)).isoformat(),
        "vehicle_number": "01KG123ABC",
        "driver_name": "Бакыт",
    }
    data.update(overrides)
    return data


@pytest.fixture
def dispatcher(client_for, org_a, member):
    user = member(org_a, Role.DISPATCHER).user
    return client_for(user), user


def create_trip(client, **overrides):
    response = client.post(reverse("trip-list"), trip_payload(**overrides), format="json")
    assert response.status_code == 201, response.json()
    return response.json()


def add(client, trip_id, *shipments):
    return client.post(
        reverse("trip-shipments", args=[trip_id]), {"shipment_ids": [s.pk for s in shipments]}, format="json"
    )


def act(client, trip_id, action, comment=""):
    return client.post(reverse("trip-trip-action", args=[trip_id]), {"action": action, "comment": comment})


def test_create_trip_gets_sequential_number(dispatcher):
    client, _ = dispatcher
    first, second = create_trip(client), create_trip(client)
    assert (first["number"], second["number"]) == ("T-000001", "T-000002")
    assert first["status"] == "PLANNED"
    assert set(first["allowed_actions"]) == {"LOADING", "DEPART", "CANCEL"}


def test_arrival_before_departure_is_rejected(dispatcher):
    client, _ = dispatcher
    departure = timezone.now() + timedelta(days=2)
    response = client.post(
        reverse("trip-list"),
        trip_payload(planned_departure_at=departure.isoformat(), planned_arrival_at=timezone.now().isoformat()),
        format="json",
    )
    assert response.status_code == 400
    assert "planned_arrival_at" in response.json()["error"]["details"]


def test_full_trip_lifecycle_moves_shipments(dispatcher, org_a):
    client, _ = dispatcher
    trip = create_trip(client)
    s1, s2 = make_ready_shipment(org_a), make_ready_shipment(org_a, weight_kg="10")
    assert add(client, trip["id"], s1, s2).status_code == 201
    s1.refresh_from_db()
    assert s1.status == "ASSIGNED_TO_TRIP"

    detail = client.get(reverse("trip-detail", args=[trip["id"]])).json()
    assert detail["shipments_count"] == 2
    assert detail["total_weight_kg"] == "52.500"
    assert detail["total_pieces"] == 6

    assert act(client, trip["id"], "LOADING").json()["status"] == "LOADING"
    departed = act(client, trip["id"], "DEPART").json()
    assert departed["status"] == "IN_TRANSIT" and departed["departed_at"]
    assert act(client, trip["id"], "DELAYED").status_code == 400  # reason required
    assert act(client, trip["id"], "DELAYED", "Очередь на границе").json()["status"] == "DELAYED"
    arrived = act(client, trip["id"], "ARRIVE").json()
    assert arrived["status"] == "ARRIVED" and arrived["arrived_at"]
    assert act(client, trip["id"], "COMPLETED").json()["status"] == "COMPLETED"

    for shipment in (s1, s2):
        shipment.refresh_from_db()
        assert shipment.status == "ARRIVED_AT_DESTINATION"
        history = list(shipment.status_events.values_list("to_status", flat=True))
        assert history[-3:] == ["ASSIGNED_TO_TRIP", "IN_TRANSIT", "ARRIVED_AT_DESTINATION"]
    assert not TripShipment.objects.filter(is_active=True).exists()
    trip_history = [e["to_status"] for e in client.get(reverse("trip-history", args=[trip["id"]])).json()]
    assert trip_history == ["PLANNED", "LOADING", "IN_TRANSIT", "DELAYED", "ARRIVED", "COMPLETED"]


def test_shipment_cannot_be_assigned_to_two_trips(dispatcher, org_a):
    client, _ = dispatcher
    first, second = create_trip(client), create_trip(client)
    shipment = make_ready_shipment(org_a)
    assert add(client, first["id"], shipment).status_code == 201
    response = add(client, second["id"], shipment)
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "not_ready"
    assert TripShipment.objects.filter(shipment=shipment, is_active=True).count() == 1


def test_database_forbids_two_active_trips_even_without_service(org_a, member):
    user = member(org_a, Role.MANAGER).user
    shipment = make_ready_shipment(org_a)
    trips = [services.create_trip(organization=org_a, user=user, **_model_data()) for _ in range(2)]
    TripShipment.objects.create(organization=org_a, trip=trips[0], shipment=shipment)
    with pytest.raises(IntegrityError), transaction.atomic():
        TripShipment.objects.create(organization=org_a, trip=trips[1], shipment=shipment)


def _model_data():
    return {
        "origin_country": "KG",
        "origin_city": "Бишкек",
        "destination_country": "UZ",
        "destination_city": "Ташкент",
        "planned_departure_at": timezone.now(),
    }


def test_shipment_after_arrival_can_join_next_leg(dispatcher, org_a, member):
    client, user = dispatcher
    shipment = make_ready_shipment(org_a)
    first = create_trip(client)
    add(client, first["id"], shipment)
    act(client, first["id"], "DEPART")
    act(client, first["id"], "ARRIVE")
    keeper = member(org_a, Role.WAREHOUSE).user
    from apps.shipments.services import change_status

    change_status(shipment=shipment, to_status="IN_WAREHOUSE", user=keeper, role=Role.WAREHOUSE)
    change_status(shipment=shipment, to_status="READY_FOR_DISPATCH", user=keeper, role=Role.WAREHOUSE)
    second = create_trip(client, destination_country="UZ", destination_city="Ташкент")
    assert add(client, second["id"], shipment).status_code == 201


@pytest.mark.parametrize("status_path", [[], ["RECEIVED"], ["RECEIVED", "IN_WAREHOUSE"]])
def test_only_ready_shipments_can_be_added(dispatcher, org_a, status_path):
    client, user = dispatcher
    from apps.shipments.services import change_status

    shipment = make_shipment(org_a)
    for status in status_path:
        change_status(shipment=shipment, to_status=status, user=user, role=Role.MANAGER)
    response = add(client, create_trip(client)["id"], shipment)
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "not_ready"


def test_invalid_composition_is_all_or_nothing(dispatcher, org_a):
    client, _ = dispatcher
    trip = create_trip(client)
    ready, not_ready = make_ready_shipment(org_a), make_shipment(org_a)
    assert add(client, trip["id"], ready, not_ready).status_code == 400
    ready.refresh_from_db()
    assert ready.status == "READY_FOR_DISPATCH"
    assert not TripShipment.objects.exists()


def test_capacity_limit_is_enforced(dispatcher, org_a):
    client, _ = dispatcher
    trip = create_trip(client, max_weight_kg="50")
    first, second = make_ready_shipment(org_a, weight_kg="30"), make_ready_shipment(org_a, weight_kg="30")
    assert add(client, trip["id"], first).status_code == 201
    response = add(client, trip["id"], second)
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "capacity_exceeded"


def test_composition_is_locked_after_departure(dispatcher, org_a):
    client, _ = dispatcher
    trip = create_trip(client)
    shipment, late = make_ready_shipment(org_a), make_ready_shipment(org_a)
    add(client, trip["id"], shipment)
    act(client, trip["id"], "DEPART")
    assert add(client, trip["id"], late).json()["error"]["reason"] == "trip_locked"
    remove = client.delete(reverse("trip-remove-shipment", args=[trip["id"], shipment.pk]))
    assert remove.status_code == 400
    assert act(client, trip["id"], "CANCEL", "Передумали").status_code == 400


def test_empty_trip_cannot_depart(dispatcher):
    client, _ = dispatcher
    response = act(client, create_trip(client)["id"], "DEPART")
    assert response.json()["error"]["reason"] == "empty_trip"


def test_remove_and_cancel_return_shipments_to_ready(dispatcher, org_a):
    client, _ = dispatcher
    trip = create_trip(client)
    s1, s2 = make_ready_shipment(org_a), make_ready_shipment(org_a)
    add(client, trip["id"], s1, s2)
    assert client.delete(reverse("trip-remove-shipment", args=[trip["id"], s1.pk])).status_code == 204
    assert act(client, trip["id"], "CANCEL").status_code == 400  # reason required
    assert act(client, trip["id"], "CANCEL", "Машина сломалась").json()["status"] == "CANCELLED"
    for shipment in (s1, s2):
        shipment.refresh_from_db()
        assert shipment.status == "READY_FOR_DISPATCH"
    assert client.get(reverse("trip-shipments", args=[trip["id"]])).json() == []


def test_manual_status_endpoint_cannot_bypass_trip(client_for, org_a, member):
    manager = client_for(member(org_a, Role.MANAGER).user)
    shipment = make_ready_shipment(org_a)
    response = manager.post(reverse("shipment-change-status", args=[shipment.pk]), {"status": "ASSIGNED_TO_TRIP"})
    assert response.status_code == 400


def test_trip_isolation_between_companies(dispatcher, client_for, org_a, org_b, member):
    client_a, _ = dispatcher
    trip_a = create_trip(client_a)
    client_b = client_for(member(org_b, Role.OWNER).user)
    assert client_b.get(reverse("trip-list")).json()["count"] == 0
    for name in ("trip-detail", "trip-shipments", "trip-history", "trip-manifest"):
        assert client_b.get(reverse(name, args=[trip_a["id"]])).status_code == 404, name
    assert act(client_b, trip_a["id"], "DEPART").status_code == 404

    # Company A cannot put company B's shipment into its trip.
    foreign = make_ready_shipment(org_b)
    response = add(client_a, trip_a["id"], foreign)
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "not_found"


def test_trip_roles(client_for, org_a, member, dispatcher):
    client, _ = dispatcher
    trip = create_trip(client)
    keeper = client_for(member(org_a, Role.WAREHOUSE).user)
    assert keeper.get(reverse("trip-detail", args=[trip["id"]])).status_code == 200
    assert keeper.get(reverse("trip-manifest", args=[trip["id"]])).status_code == 200
    assert keeper.post(reverse("trip-list"), trip_payload(), format="json").status_code == 403
    assert act(keeper, trip["id"], "DEPART").status_code == 403
    assert add(keeper, trip["id"], make_ready_shipment(org_a)).status_code == 403
    customer = client_for(member(org_a, Role.CLIENT).user)
    assert customer.get(reverse("trip-list")).status_code == 403


def test_shipment_detail_shows_current_trip(dispatcher, org_a):
    client, _ = dispatcher
    trip = create_trip(client)
    shipment = make_ready_shipment(org_a)
    add(client, trip["id"], shipment)
    body = client.get(reverse("shipment-detail", args=[shipment.pk])).json()
    assert body["current_trip"]["number"] == trip["number"]


def test_trip_with_history_cannot_be_deleted(dispatcher, org_a):
    client, _ = dispatcher
    trip = create_trip(client)
    add(client, trip["id"], make_ready_shipment(org_a))
    assert client.delete(reverse("trip-detail", args=[trip["id"]])).status_code == 400
    empty = create_trip(client)
    assert client.delete(reverse("trip-detail", args=[empty["id"]])).status_code == 204
    assert Trip.objects.count() == 1
