"""Audit log: key actions are recorded with the actor, only the owner reads it, nobody edits it, companies isolated."""

import pytest
from django.urls import reverse

from apps.audit.models import Action, AuditLog
from apps.organizations.models import Role

from .factories import make_shipment

pytestmark = pytest.mark.django_db
AUDIT = reverse("audit-list")


def actions(org):
    return list(AuditLog.objects.filter(organization=org).values_list("action", flat=True))


def test_key_actions_are_recorded_with_actor(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    worker = member(org_a, Role.WAREHOUSE)
    client = client_for(owner.user)
    client.patch(reverse("member-detail", args=[worker.pk]), {"role": "DISPATCHER"}, format="json")
    shipment = make_shipment(org_a, owner.user)
    client.post(reverse("shipment-tracking-link", args=[shipment.pk]))
    client.delete(reverse("shipment-tracking-link", args=[shipment.pk]))
    client.patch(reverse("organization-current"), {"public_tracking_enabled": False}, format="json")
    client.delete(reverse("shipment-detail", args=[shipment.pk]))
    assert actions(org_a) == [
        Action.SHIPMENT_DELETED,
        Action.SETTINGS_CHANGED,
        Action.TRACKING_LINK_REVOKED,
        Action.TRACKING_LINK_CREATED,
        Action.MEMBER_CHANGED,
    ]
    entry = AuditLog.objects.get(action=Action.MEMBER_CHANGED)
    assert entry.actor == owner.user and entry.actor_email == owner.user.email
    assert entry.data == {"role": "DISPATCHER", "is_active": True}
    assert AuditLog.objects.get(action=Action.SETTINGS_CHANGED).data == {"public_tracking_enabled": "False"}


def test_csv_export_is_recorded(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    assert client_for(owner.user).get(reverse("analytics-export")).status_code == 200
    assert actions(org_a) == [Action.DATA_EXPORTED]


def test_failed_action_leaves_no_entry(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    response = client_for(owner.user).patch(
        reverse("member-detail", args=[owner.pk]), {"role": "MANAGER"}, format="json"
    )
    assert response.status_code == 400
    assert actions(org_a) == []


@pytest.mark.parametrize("role", [Role.MANAGER, Role.WAREHOUSE, Role.DISPATCHER, Role.CLIENT])
def test_only_owner_reads_audit(client_for, org_a, member, role):
    assert client_for(member(org_a, role).user).get(AUDIT).status_code == 403


def test_audit_is_read_only_and_isolated(client_for, org_a, org_b, member):
    owner_a, owner_b = member(org_a, Role.OWNER), member(org_b, Role.OWNER)
    client_for(owner_a.user).get(reverse("analytics-export"))
    body = client_for(owner_a.user).get(AUDIT, {"action": "data.exported"}).json()
    assert body["count"] == 1 and body["results"][0]["action_label"] == "Выгрузка данных"
    assert client_for(owner_b.user).get(AUDIT).json()["count"] == 0
    entry_id = body["results"][0]["id"]
    assert client_for(owner_a.user).delete(f"{AUDIT}{entry_id}/").status_code in (404, 405)
    assert client_for(owner_a.user).post(AUDIT, {}).status_code == 405
