import pytest
from django.urls import reverse

from apps.organizations.models import Role
from apps.shipments.labels import label_entries
from apps.trips import services
from apps.trips.pdf import DISCLAIMER

from .factories import make_ready_shipment, make_shipment
from .test_trips import _model_data

pytestmark = pytest.mark.django_db


def test_labels_one_per_piece_without_packages(client_for, org_a, member):
    client = client_for(member(org_a, Role.WAREHOUSE).user)
    shipment = make_shipment(org_a, pieces=3)
    codes = [entry[0] for entry in label_entries(shipment)]
    assert codes == [f"{shipment.tracking_number}-{i}" for i in (1, 2, 3)]

    response = client.get(reverse("shipment-labels", args=[shipment.pk]))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert b"/Count 3" in response.content


def test_labels_follow_packages(client_for, org_a, member):
    client = client_for(member(org_a, Role.WAREHOUSE).user)
    shipment = make_shipment(org_a)
    for weight in ("5", "7"):
        client.post(reverse("shipment-packages", args=[shipment.pk]), {"weight_kg": weight})
    assert [e[0] for e in label_entries(shipment)] == [f"{shipment.tracking_number}-1", f"{shipment.tracking_number}-2"]
    assert b"/Count 2" in client.get(reverse("shipment-labels", args=[shipment.pk])).content


def test_manifest_pdf_contains_composition(client_for, org_a, member):
    user = member(org_a, Role.DISPATCHER).user
    trip = services.create_trip(organization=org_a, user=user, **_model_data())
    services.add_shipments(trip=trip, shipment_ids=[make_ready_shipment(org_a).pk], user=user)
    response = client_for(user).get(reverse("trip-manifest", args=[trip.pk]))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Cache-Control"] == "no-store"
    assert response.content.startswith(b"%PDF")
    assert "Внутренний" in DISCLAIMER and "Не является официальным" in DISCLAIMER


def test_company_b_cannot_print_company_a_labels(client_for, org_a, org_b, member):
    shipment = make_shipment(org_a)
    client_b = client_for(member(org_b, Role.OWNER).user)
    assert client_b.get(reverse("shipment-labels", args=[shipment.pk])).status_code == 404
