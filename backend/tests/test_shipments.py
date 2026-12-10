import re
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.organizations.models import Role
from apps.shipments.models import Shipment, StatusEvent

from .factories import CustomerFactory, make_shipment

pytestmark = pytest.mark.django_db


def payload(customer, **overrides):
    data = {
        "customer": customer.pk,
        "description": "Электроника, 2 коробки",
        "cargo_type": "ELECTRONICS",
        "sender_name": "Yiwu Trading",
        "recipient_name": "Эрлан",
        "recipient_phone": "+996 555 000 111",
        "origin_country": "CN",
        "origin_city": "Yiwu",
        "destination_country": "KG",
        "destination_city": "Бишкек",
        "weight_kg": "12.250",
        "length_cm": "60",
        "width_cm": "40",
        "height_cm": "50",
        "pieces": 2,
        "price": "1500.00",
        "currency": "KGS",
    }
    data.update(overrides)
    return data


def test_create_computes_volume_numbers_and_initial_event(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    customer = CustomerFactory(organization=org_a)
    response = client_for(manager.user).post(reverse("shipment-list"), payload(customer), format="json")
    assert response.status_code == 201, response.json()
    body = response.json()

    assert body["volume_m3"] == "0.120"  # 60 × 40 × 50 cm = 0.12 m³
    assert re.fullmatch(r"CF[2-9A-HJKMNP-Z]{10}", body["tracking_number"])
    assert body["internal_number"] == "S-000001"
    assert body["status"] == "CREATED"
    assert body["allowed_transitions"] == ["RECEIVED", "CANCELLED"]
    event = StatusEvent.objects.get(shipment_id=body["id"])
    assert (event.from_status, event.to_status, event.user) == ("", "CREATED", manager.user)


def test_internal_numbers_are_sequential_per_organization(org_a, org_b):
    numbers_a = [make_shipment(org_a).internal_number for _ in range(3)]
    number_b = make_shipment(org_b).internal_number
    assert numbers_a == ["S-000001", "S-000002", "S-000003"]
    assert number_b == "S-000001"


def test_cannot_use_customer_of_another_organization(client_for, org_a, org_b, member):
    manager = member(org_a, Role.MANAGER)
    foreign_customer = CustomerFactory(organization=org_b)
    response = client_for(manager.user).post(reverse("shipment-list"), payload(foreign_customer), format="json")
    assert response.status_code == 400
    assert "customer" in response.json()["error"]["details"]


def test_partial_dimensions_rejected(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    data = payload(CustomerFactory(organization=org_a), height_cm=None)
    response = client_for(manager.user).post(reverse("shipment-list"), data, format="json")
    assert response.status_code == 400


@pytest.mark.parametrize("field,value", [("weight_kg", "-1"), ("pieces", 0), ("price", "-5"), ("length_cm", "0")])
def test_negative_or_zero_values_rejected(client_for, org_a, member, field, value):
    manager = member(org_a, Role.MANAGER)
    data = payload(CustomerFactory(organization=org_a), **{field: value})
    assert client_for(manager.user).post(reverse("shipment-list"), data, format="json").status_code == 400


def test_warehouse_cannot_create_and_does_not_see_prices(client_for, org_a, member):
    worker = member(org_a, Role.WAREHOUSE)
    shipment = make_shipment(org_a, price=Decimal("900.00"))
    client = client_for(worker.user)
    assert client.post(reverse("shipment-list"), payload(shipment.customer), format="json").status_code == 403
    listed = client.get(reverse("shipment-list")).json()["results"][0]
    detail = client.get(reverse("shipment-detail", args=[shipment.pk])).json()
    assert "price" not in listed and "price" not in detail
    assert detail["weight_kg"] == "42.500"


def test_shipments_are_isolated(client_for, org_a, org_b, member):
    owner_a = member(org_a, Role.OWNER)
    foreign = make_shipment(org_b)
    make_shipment(org_a)
    client = client_for(owner_a.user)

    assert client.get(reverse("shipment-list")).json()["count"] == 1
    assert client.get(reverse("shipment-list"), {"search": foreign.tracking_number}).json()["count"] == 0
    for url, method, data in [
        (reverse("shipment-detail", args=[foreign.pk]), "get", None),
        (reverse("shipment-detail", args=[foreign.pk]), "patch", {"description": "x"}),
        (reverse("shipment-detail", args=[foreign.pk]), "delete", None),
        (reverse("shipment-change-status", args=[foreign.pk]), "post", {"status": "RECEIVED"}),
        (reverse("shipment-history", args=[foreign.pk]), "get", None),
        (reverse("shipment-packages", args=[foreign.pk]), "post", {"weight_kg": "1"}),
    ]:
        response = getattr(client, method)(url, data, format="json")
        assert response.status_code == 404, (url, method)
    foreign.refresh_from_db()
    assert foreign.status == "CREATED" and foreign.description != "x"


def test_search_filter_order_and_paginate(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    first = make_shipment(org_a, recipient_name="Жылдыз", destination_city="Ош")
    make_shipment(org_a, destination_city="Бишкек")
    make_shipment(org_a, destination_city="Бишкек", weight_kg=Decimal("5"))
    client = client_for(manager.user)

    assert client.get(reverse("shipment-list"), {"search": "Жылдыз"}).json()["count"] == 1
    assert (
        client.get(reverse("shipment-list"), {"search": first.tracking_number}).json()["results"][0]["id"] == first.pk
    )
    assert client.get(reverse("shipment-list"), {"destination_city": "бишкек"}).json()["count"] == 2
    ordered = client.get(reverse("shipment-list"), {"ordering": "weight_kg"}).json()["results"]
    assert ordered[0]["weight_kg"] == "5.000"
    page = client.get(reverse("shipment-list"), {"page_size": 2, "page": 2}).json()
    assert page["count"] == 3 and len(page["results"]) == 1


def test_filter_by_several_statuses(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    a = make_shipment(org_a)
    make_shipment(org_a)
    client = client_for(manager.user)
    client.post(reverse("shipment-change-status", args=[a.pk]), {"status": "RECEIVED"})
    response = client.get(reverse("shipment-list") + "?status=RECEIVED&status=IN_WAREHOUSE")
    assert [s["id"] for s in response.json()["results"]] == [a.pk]


def test_only_fresh_shipment_can_be_deleted(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    fresh, worked = make_shipment(org_a), make_shipment(org_a)
    client = client_for(manager.user)
    client.post(reverse("shipment-change-status", args=[worked.pk]), {"status": "RECEIVED"})

    assert client.delete(reverse("shipment-detail", args=[fresh.pk])).status_code == 204
    response = client.delete(reverse("shipment-detail", args=[worked.pk]))
    assert response.status_code == 400
    assert Shipment.objects.filter(pk=worked.pk).exists()


def test_closed_shipment_cannot_be_edited(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    shipment = make_shipment(org_a)
    client = client_for(manager.user)
    client.post(
        reverse("shipment-change-status", args=[shipment.pk]), {"status": "CANCELLED", "comment": "Клиент отказался"}
    )
    response = client.patch(reverse("shipment-detail", args=[shipment.pk]), {"description": "new"}, format="json")
    assert response.status_code == 400


def test_packages_define_shipment_totals(client_for, org_a, member):
    worker = member(org_a, Role.WAREHOUSE)
    manager = member(org_a, Role.MANAGER)
    shipment = make_shipment(org_a, weight_kg=Decimal("1"), pieces=1)
    url = reverse("shipment-packages", args=[shipment.pk])
    client = client_for(worker.user)

    first = client.post(url, {"weight_kg": "10.5", "length_cm": "50", "width_cm": "40", "height_cm": "30"})
    assert first.status_code == 201, first.json()
    assert first.json()["label"] == f"{shipment.tracking_number}-1"
    client.post(url, {"weight_kg": "4.5", "length_cm": "100", "width_cm": "10", "height_cm": "10"})

    shipment.refresh_from_db()
    assert (shipment.pieces, shipment.weight_kg, shipment.volume_m3) == (2, Decimal("15.000"), Decimal("0.070"))

    blocked = client_for(manager.user).patch(
        reverse("shipment-detail", args=[shipment.pk]), {"weight_kg": "99"}, format="json"
    )
    assert blocked.status_code == 400

    client.delete(reverse("shipment-delete-package", args=[shipment.pk, first.json()["id"]]))
    shipment.refresh_from_db()
    assert (shipment.pieces, shipment.weight_kg) == (1, Decimal("4.500"))


def test_dispatcher_cannot_add_packages(client_for, org_a, member):
    dispatcher = member(org_a, Role.DISPATCHER)
    shipment = make_shipment(org_a)
    response = client_for(dispatcher.user).post(reverse("shipment-packages", args=[shipment.pk]), {"weight_kg": "1"})
    assert response.status_code == 403


def test_list_query_count_does_not_grow_with_rows(client_for, org_a, member, django_assert_max_num_queries):
    manager = member(org_a, Role.MANAGER)
    for _ in range(15):
        make_shipment(org_a)
    client = client_for(manager.user)
    with django_assert_max_num_queries(4):  # membership, count, page (+ savepoint slack)
        assert client.get(reverse("shipment-list")).json()["count"] == 15
