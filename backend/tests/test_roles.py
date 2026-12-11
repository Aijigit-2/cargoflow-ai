import pytest
from django.urls import reverse
from rest_framework.exceptions import ValidationError

from apps.organizations.models import Role
from apps.organizations.services import update_membership

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("role", "list_members", "invite", "edit_org"),
    [
        (Role.OWNER, 200, 201, 200),
        (Role.MANAGER, 200, 403, 403),
        (Role.WAREHOUSE, 403, 403, 403),
        (Role.DISPATCHER, 403, 403, 403),
        (Role.CLIENT, 403, 403, 403),
    ],
)
def test_role_matrix(client_for, org_a, member, role, list_members, invite, edit_org):
    membership = member(org_a, role)
    client = client_for(membership.user)
    assert client.get(reverse("member-list")).status_code == list_members
    assert client.post(reverse("invitation-list"), {"email": "n@a.kg", "role": "MANAGER"}).status_code == invite
    assert client.patch(reverse("organization-current"), {"name": "Renamed"}, format="json").status_code == edit_org


def test_client_cannot_read_internal_organization(client_for, org_a, member):
    client = member(org_a, Role.CLIENT)
    assert client_for(client.user).get(reverse("organization-current")).status_code == 403


def test_owner_can_change_role_and_deactivate(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    worker = member(org_a, Role.WAREHOUSE)
    client = client_for(owner.user)
    url = reverse("member-detail", args=[worker.pk])

    assert client.patch(url, {"role": "DISPATCHER"}, format="json").json()["role"] == "DISPATCHER"
    assert client.patch(url, {"is_active": False}, format="json").json()["is_active"] is False


def test_manager_cannot_change_roles(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    worker = member(org_a, Role.WAREHOUSE)
    response = client_for(manager.user).patch(
        reverse("member-detail", args=[worker.pk]), {"role": "OWNER"}, format="json"
    )
    assert response.status_code == 403
    worker.refresh_from_db()
    assert worker.role == Role.WAREHOUSE


def test_owner_cannot_change_own_membership(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    response = client_for(owner.user).patch(
        reverse("member-detail", args=[owner.pk]), {"role": "MANAGER"}, format="json"
    )
    assert response.status_code == 400


def test_last_owner_cannot_be_removed(client_for, org_a, member):
    owner_1 = member(org_a, Role.OWNER)
    owner_2 = member(org_a, Role.OWNER)
    client = client_for(owner_1.user)

    ok = client.patch(reverse("member-detail", args=[owner_2.pk]), {"role": "MANAGER"}, format="json")
    assert ok.status_code == 200

    # owner_1 is now the only owner: the service refuses to demote or deactivate them.
    owner_2.refresh_from_db()
    for change in ({"role": Role.MANAGER}, {"is_active": False}):
        with pytest.raises(ValidationError) as exc:
            update_membership(membership=owner_1, actor_membership=owner_2, **change)
        assert exc.value.get_codes() == {"detail": "last_owner"}
    owner_1.refresh_from_db()
    assert owner_1.role == Role.OWNER and owner_1.is_active


def test_cannot_assign_client_role_to_staff(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    worker = member(org_a, Role.WAREHOUSE)
    response = client_for(owner.user).patch(
        reverse("member-detail", args=[worker.pk]), {"role": "CLIENT"}, format="json"
    )
    assert response.status_code == 400


def test_owner_can_update_organization_settings(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    response = client_for(owner.user).patch(
        reverse("organization-current"),
        {"name": "New Name", "public_tracking_enabled": False, "is_demo": True, "slug": "hacked"},
        format="json",
    )
    assert response.status_code == 200
    org_a.refresh_from_db()
    assert org_a.name == "New Name"
    assert org_a.public_tracking_enabled is False
    assert org_a.is_demo is False  # read-only
    assert org_a.slug != "hacked"  # read-only
