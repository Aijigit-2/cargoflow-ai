"""Public tracking links: random tokens, minimal data, revocation, company switch, rate limit, isolation."""

import pytest
from django.urls import reverse
from rest_framework.throttling import ScopedRateThrottle

from apps.organizations.models import Role
from apps.shipments.models import StatusEvent
from apps.shipments.services import change_status
from apps.tracking.models import TrackingToken

from .factories import make_shipment

pytestmark = pytest.mark.django_db

PUBLIC_FIELDS = {
    "tracking_number",
    "status",
    "status_label",
    "status_changed_at",
    "company_name",
    "origin_country",
    "origin_country_label",
    "origin_city",
    "destination_country",
    "destination_country_label",
    "destination_city",
    "pieces",
    "planned_delivery_date",
    "timeline",
}


def link_url(shipment):
    return reverse("shipment-tracking-link", args=[shipment.pk])


def public(api_client, token):
    return api_client.get(reverse("public-tracking", args=[token]))


@pytest.fixture
def owner(org_a, member):
    return member(org_a, Role.OWNER)


@pytest.fixture
def shipment(org_a, owner):
    shipment = make_shipment(org_a, owner.user, notes="Внутреннее: клиент должен 300$", price="150.00")
    change_status(
        shipment=shipment, to_status="RECEIVED", user=owner.user, role=Role.OWNER, comment="Секретный коммент"
    )
    return shipment


def create_link(client_for, owner, shipment):
    response = client_for(owner.user).post(link_url(shipment))
    assert response.status_code == 200, response.json()
    return response.json()


def test_public_page_shows_only_route_and_status(api_client, client_for, owner, shipment):
    link = create_link(client_for, owner, shipment)
    token = link["url"].rsplit("/", 1)[-1]
    assert len(token) >= 32 and str(shipment.pk) != token

    response = public(api_client, token)
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert "noindex" in response["X-Robots-Tag"]
    body = response.json()
    assert set(body) == PUBLIC_FIELDS
    assert body["tracking_number"] == shipment.tracking_number
    assert [e["status"] for e in body["timeline"]] == ["CREATED", "RECEIVED"]
    assert set(body["timeline"][0]) == {"status", "status_label", "at"}
    text = response.content.decode()
    for secret in ("Секретный", "300$", "150.00", "Асель", "+996 700", shipment.internal_number, owner.user.email):
        assert secret not in text


def test_link_is_reused_until_revoked_then_old_token_dies(api_client, client_for, owner, shipment):
    first = create_link(client_for, owner, shipment)
    assert create_link(client_for, owner, shipment)["url"] == first["url"]
    old_token = first["url"].rsplit("/", 1)[-1]

    assert client_for(owner.user).delete(link_url(shipment)).status_code == 204
    assert public(api_client, old_token).status_code == 404
    assert client_for(owner.user).get(link_url(shipment)).json()["url"] is None

    second = create_link(client_for, owner, shipment)
    assert second["url"] != first["url"]
    assert TrackingToken.objects.filter(shipment=shipment, is_active=True).count() == 1


def test_owner_can_disable_public_tracking(api_client, client_for, org_a, owner, member, shipment):
    token = create_link(client_for, owner, shipment)["url"].rsplit("/", 1)[-1]
    current = reverse("organization-current")

    manager = client_for(member(org_a, Role.MANAGER).user)
    assert manager.patch(current, {"public_tracking_enabled": False}, format="json").status_code == 403
    assert client_for(owner.user).patch(current, {"public_tracking_enabled": False}, format="json").status_code == 200

    assert public(api_client, token).status_code == 404
    response = client_for(owner.user).post(link_url(shipment))
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "public_tracking_disabled"
    assert client_for(owner.user).get(link_url(shipment)).json()["enabled"] is False

    client_for(owner.user).patch(current, {"public_tracking_enabled": True}, format="json")
    assert public(api_client, token).status_code == 200


@pytest.mark.parametrize("token", ["nope", "1", "x" * 65, "CF23456789AB"])
def test_unknown_tokens_and_ids_are_404(api_client, shipment, token):
    response = public(api_client, token)
    assert response.status_code == 404
    assert "Ссылка недействительна" in response.json()["error"]["message"]


def test_tracking_number_is_not_a_public_key(api_client, shipment):
    assert public(api_client, shipment.tracking_number).status_code == 404


def test_public_tracking_is_rate_limited(api_client, monkeypatch, client_for, owner, shipment):
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"tracking": "3/min"})
    token = create_link(client_for, owner, shipment)["url"].rsplit("/", 1)[-1]
    codes = [public(api_client, t).status_code for t in (token, "guess-1", "guess-2", token)]
    assert codes == [200, 404, 404, 429]


def test_link_roles(client_for, org_a, member, shipment):
    warehouse = client_for(member(org_a, Role.WAREHOUSE).user)
    assert warehouse.get(link_url(shipment)).status_code == 200
    assert warehouse.post(link_url(shipment)).status_code == 403
    assert warehouse.delete(link_url(shipment)).status_code == 403
    assert client_for(member(org_a, Role.DISPATCHER).user).post(link_url(shipment)).status_code == 200
    assert client_for(member(org_a, Role.CLIENT).user).get(link_url(shipment)).status_code == 403


def test_company_b_cannot_see_or_create_links_for_company_a(client_for, org_b, member, owner, shipment):
    create_link(client_for, owner, shipment)
    other = client_for(member(org_b, Role.OWNER).user)
    assert other.get(link_url(shipment)).status_code == 404
    assert other.post(link_url(shipment)).status_code == 404
    assert other.delete(link_url(shipment)).status_code == 404
    assert TrackingToken.objects.filter(shipment=shipment, is_active=True).count() == 1


def test_public_timeline_follows_status_changes(api_client, client_for, owner, shipment):
    token = create_link(client_for, owner, shipment)["url"].rsplit("/", 1)[-1]
    change_status(shipment=shipment, to_status="IN_WAREHOUSE", user=owner.user, role=Role.OWNER)
    body = public(api_client, token).json()
    assert body["status"] == "IN_WAREHOUSE"
    assert len(body["timeline"]) == StatusEvent.objects.filter(shipment=shipment).count() == 3
