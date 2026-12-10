"""Company A must never see or change anything of company B."""

import pytest
from django.urls import reverse

from apps.organizations.models import Invitation, Role

from .factories import MembershipFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_members_list_contains_only_own_organization(client_for, org_a, org_b, member):
    owner_a = member(org_a, Role.OWNER)
    member(org_a, Role.WAREHOUSE)
    member(org_b, Role.OWNER)
    member(org_b, Role.MANAGER)

    response = client_for(owner_a.user).get(reverse("member-list"))
    assert response.status_code == 200
    emails = {m["email"] for m in response.json()["results"]}
    assert len(emails) == 2
    assert owner_a.user.email in emails


@pytest.mark.parametrize("method", ["get", "patch"])
def test_other_organization_member_is_not_found(client_for, org_a, org_b, member, method):
    owner_a = member(org_a, Role.OWNER)
    victim = member(org_b, Role.MANAGER)
    url = reverse("member-detail", args=[victim.pk])
    client = client_for(owner_a.user)
    response = client.get(url) if method == "get" else client.patch(url, {"is_active": False}, format="json")
    assert response.status_code == 404
    victim.refresh_from_db()
    assert victim.is_active


def test_invitations_are_isolated(client_for, org_a, org_b, member):
    owner_a = member(org_a, Role.OWNER)
    owner_b = member(org_b, Role.OWNER)
    client_for(owner_b.user).post(reverse("invitation-list"), {"email": "x@b.kg", "role": "MANAGER"})
    invitation_b = Invitation.objects.get(organization=org_b)

    client_a = client_for(owner_a.user)
    assert client_a.get(reverse("invitation-list")).json()["results"] == []
    assert client_a.post(reverse("invitation-revoke", args=[invitation_b.pk])).status_code == 404
    invitation_b.refresh_from_db()
    assert invitation_b.revoked_at is None


def test_organization_id_in_body_is_ignored(client_for, org_a, org_b, member):
    owner_a = member(org_a, Role.OWNER)
    client_for(owner_a.user).post(
        reverse("invitation-list"), {"email": "new@a.kg", "role": "MANAGER", "organization": org_b.pk}
    )
    assert Invitation.objects.get(email="new@a.kg").organization == org_a


def test_current_organization_is_own(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    response = client_for(owner.user).get(reverse("organization-current"))
    assert response.json()["slug"] == org_a.slug


def test_user_in_two_organizations_must_choose(client_for, org_a, org_b):
    user = UserFactory()
    MembershipFactory(user=user, organization=org_a, role=Role.OWNER)
    MembershipFactory(user=user, organization=org_b, role=Role.MANAGER)

    no_header = client_for(user).get(reverse("organization-current"))
    assert no_header.status_code == 400

    as_b = client_for(user, org_b).get(reverse("organization-current"))
    assert as_b.status_code == 200
    assert as_b.json()["slug"] == org_b.slug


def test_header_for_foreign_organization_is_forbidden(client_for, org_a, org_b, member):
    owner_a = member(org_a, Role.OWNER)
    response = client_for(owner_a.user, org_b).get(reverse("member-list"))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "organization_forbidden"


def test_deactivated_membership_loses_access(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER, is_active=False)
    assert client_for(manager.user).get(reverse("organization-current")).status_code == 403


def test_inactive_organization_loses_access(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    org_a.is_active = False
    org_a.save()
    assert client_for(owner.user).get(reverse("organization-current")).status_code == 403


def test_user_without_organization_is_forbidden(client_for):
    response = client_for(UserFactory()).get(reverse("organization-current"))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "no_organization"
