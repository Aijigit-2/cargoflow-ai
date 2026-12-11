import io

import pytest
from django.urls import reverse
from PIL import Image

from apps.organizations.models import Role
from apps.warehouse.models import WarehouseEvent, WarehouseLocation

from .factories import make_ready_shipment, make_shipment

pytestmark = pytest.mark.django_db


def image_file(fmt="PNG", name="photo.png", size=(40, 30)):
    buffer = io.BytesIO()
    Image.new("RGB", size, "red").save(buffer, format=fmt)
    buffer.name = name
    buffer.seek(0)
    return buffer


@pytest.fixture
def warehouse(client_for, org_a, member):
    user = member(org_a, Role.WAREHOUSE).user
    cell = WarehouseLocation.objects.create(organization=org_a, code="A-01")
    return client_for(user), user, cell


def url(name, shipment):
    return reverse(f"warehouse-shipment-{name}", args=[shipment.pk])


def test_receive_moves_created_shipment_to_warehouse_cell(warehouse, org_a):
    client, user, cell = warehouse
    shipment = make_shipment(org_a)
    response = client.post(
        url("receive", shipment),
        {"location": cell.pk, "weight_kg": "44.000", "length_cm": "50", "width_cm": "40", "height_cm": "30"},
    )
    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["status"] == "IN_WAREHOUSE"
    assert body["location_code"] == "A-01"
    assert body["weight_kg"] == "44.000"
    assert body["volume_m3"] == "0.060"
    assert body["received_at"]
    assert [e.to_status for e in shipment.status_events.all()] == ["CREATED", "RECEIVED", "IN_WAREHOUSE"]
    event = WarehouseEvent.objects.get(shipment=shipment)
    assert (event.type, event.location, event.user) == ("RECEIVED", cell, user)


def test_receive_twice_is_rejected(warehouse, org_a):
    client, _, cell = warehouse
    shipment = make_shipment(org_a)
    assert client.post(url("receive", shipment), {"location": cell.pk}).status_code == 200
    response = client.post(url("receive", shipment), {"location": cell.pk})
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "not_receivable"


def test_damaged_receive_requires_comment(warehouse, org_a):
    client, _, _ = warehouse
    shipment = make_shipment(org_a)
    assert client.post(url("receive", shipment), {"is_damaged": True}).status_code == 400
    response = client.post(url("receive", shipment), {"is_damaged": True, "comment": "Порван мешок"})
    assert response.status_code == 200
    assert response.json()["damage_reported"] is True


def test_move_measure_and_damage_are_logged(warehouse, org_a):
    client, _, cell = warehouse
    other = WarehouseLocation.objects.create(organization=org_a, code="B-02")
    shipment = make_shipment(org_a)
    client.post(url("receive", shipment), {"location": cell.pk})

    assert client.post(url("move", shipment), {"location": other.pk}).json()["location_code"] == "B-02"
    assert client.post(url("move", shipment), {"location": other.pk}).status_code == 400  # same cell
    assert client.post(url("measure", shipment), {"weight_kg": "40.5"}).json()["weight_kg"] == "40.500"
    assert client.post(url("measure", shipment), {"length_cm": "10"}).status_code == 400  # partial dims
    assert client.post(url("damage", shipment), {"comment": "Вмятина"}).json()["damage_reported"] is True

    types = [e["type"] for e in client.get(url("events", shipment)).json()]
    assert types == ["RECEIVED", "MOVED", "MEASURED", "DAMAGE"]


def test_measure_is_rejected_when_packages_define_totals(warehouse, org_a):
    client, _, _ = warehouse
    shipment = make_shipment(org_a)
    client.post(reverse("shipment-packages", args=[shipment.pk]), {"weight_kg": "5"})
    response = client.post(url("measure", shipment), {"weight_kg": "50"})
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "managed_by_packages"


def test_register_lists_only_shipments_on_site(warehouse, org_a, org_b):
    client, _, cell = warehouse
    on_site = make_shipment(org_a)
    client.post(url("receive", on_site), {"location": cell.pk})
    make_shipment(org_a)  # CREATED, not received yet
    make_ready_shipment(org_b)  # other company

    results = client.get(reverse("warehouse-shipment-list")).json()["results"]
    assert [r["id"] for r in results] == [on_site.pk]
    filtered = client.get(reverse("warehouse-shipment-list"), {"location": cell.pk}).json()["results"]
    assert len(filtered) == 1


def test_lookup_by_tracking_internal_number_and_label(warehouse, org_a, org_b):
    client, _, _ = warehouse
    shipment = make_shipment(org_a)
    lookup = reverse("warehouse-shipment-lookup")
    for code in (
        shipment.tracking_number,
        shipment.tracking_number.lower(),
        shipment.internal_number,
        f"{shipment.tracking_number}-2",
    ):
        response = client.get(lookup, {"code": code})
        assert response.status_code == 200, code
        assert response.json()["id"] == shipment.pk
    foreign = make_shipment(org_b)
    assert client.get(lookup, {"code": foreign.tracking_number}).status_code == 404
    assert client.get(lookup, {"code": ""}).status_code == 400


def test_company_b_cannot_operate_on_company_a_shipment(client_for, org_a, org_b, member):
    shipment = make_shipment(org_a)
    cell_b = WarehouseLocation.objects.create(organization=org_b, code="A-01")
    client_b = client_for(member(org_b, Role.OWNER).user)
    for name in ("receive", "move", "measure", "damage", "events", "photos"):
        method = client_b.get if name in ("events", "photos") else client_b.post
        assert method(url(name, shipment), {"location": cell_b.pk}).status_code == 404, name


def test_foreign_or_inactive_location_is_rejected(warehouse, org_a, org_b):
    client, _, _ = warehouse
    shipment = make_shipment(org_a)
    foreign = WarehouseLocation.objects.create(organization=org_b, code="X-1")
    inactive = WarehouseLocation.objects.create(organization=org_a, code="OLD", is_active=False)
    for cell in (foreign, inactive):
        response = client.post(url("receive", shipment), {"location": cell.pk})
        assert response.status_code == 400
        assert "location" in response.json()["error"]["details"]


def test_roles_for_warehouse_operations(client_for, org_a, member):
    shipment = make_shipment(org_a)
    dispatcher = client_for(member(org_a, Role.DISPATCHER).user)
    assert dispatcher.post(url("receive", shipment), {}).status_code == 403
    assert dispatcher.get(reverse("warehouse-shipment-list")).status_code == 200
    client = client_for(member(org_a, Role.CLIENT).user)
    assert client.get(reverse("warehouse-shipment-list")).status_code == 403


def test_locations_crud_is_management_only_and_codes_unique(client_for, org_a, member):
    manager = client_for(member(org_a, Role.MANAGER).user)
    keeper = client_for(member(org_a, Role.WAREHOUSE).user)
    response = manager.post(reverse("warehouse-location-list"), {"code": " a-01 ", "name": "Стеллаж A"})
    assert response.status_code == 201
    assert response.json()["code"] == "A-01"
    assert manager.post(reverse("warehouse-location-list"), {"code": "A-01"}).status_code == 400
    assert keeper.post(reverse("warehouse-location-list"), {"code": "B-01"}).status_code == 403
    assert keeper.get(reverse("warehouse-location-list")).json()["count"] == 1


def test_location_in_history_cannot_be_deleted(warehouse, client_for, org_a, member):
    client, _, cell = warehouse
    shipment = make_shipment(org_a)
    client.post(url("receive", shipment), {"location": cell.pk})
    manager = client_for(member(org_a, Role.MANAGER).user)
    response = manager.delete(reverse("warehouse-location-detail", args=[cell.pk]))
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "location_in_use"


def test_photo_upload_validates_real_image_content(warehouse, org_a):
    client, _, _ = warehouse
    shipment = make_shipment(org_a)
    ok = client.post(url("photos", shipment), {"file": image_file(), "caption": "Упаковка"}, format="multipart")
    assert ok.status_code == 201, ok.json()
    assert ok.json()["content_type"] == "image/png"
    photo = shipment.photos.get()
    assert photo.file.name.startswith(f"org-{org_a.pk}/shipments/{shipment.pk}/photos/")
    assert photo.file.name.endswith(".png") and "photo" not in photo.file.name.rsplit("/", 1)[1]

    fake = io.BytesIO(b"<?php echo 'hi'; ?>")
    fake.name = "evil.jpg"
    response = client.post(url("photos", shipment), {"file": fake}, format="multipart")
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "invalid_image"

    gif = image_file("GIF", "anim.gif")
    assert (
        client.post(url("photos", shipment), {"file": gif}, format="multipart").json()["error"]["reason"]
        == "unsupported_format"
    )

    listed = client.get(url("photos", shipment)).json()
    assert len(listed) == 1 and listed[0]["url"]


def test_photo_size_limit(warehouse, org_a, settings):
    settings.MAX_PHOTO_SIZE_MB = 0  # any non-empty file is too large
    client, _, _ = warehouse
    shipment = make_shipment(org_a)
    response = client.post(url("photos", shipment), {"file": image_file()}, format="multipart")
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "file_too_large"


def test_dispatcher_cannot_upload_photos(client_for, org_a, member):
    shipment = make_shipment(org_a)
    dispatcher = client_for(member(org_a, Role.DISPATCHER).user)
    response = dispatcher.post(url("photos", shipment), {"file": image_file()}, format="multipart")
    assert response.status_code == 403
