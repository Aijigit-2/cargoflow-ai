from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.organizations.models import Invitation, Membership, Role

from .factories import PASSWORD, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def invite(client_for, org_a, member, django_capture_on_commit_callbacks):
    owner = member(org_a, Role.OWNER)

    def make(email="new.worker@example.com", role="WAREHOUSE"):
        with django_capture_on_commit_callbacks(execute=True):
            response = client_for(owner.user).post(reverse("invitation-list"), {"email": email, "role": role})
        assert response.status_code == 201, response.json()
        return Invitation.objects.get(pk=response.json()["id"])

    return make


def test_invitation_sends_email_with_link(invite):
    invitation = invite()
    assert len(mail.outbox) == 1
    assert f"/invite/{invitation.token}" in mail.outbox[0].body
    assert mail.outbox[0].to == ["new.worker@example.com"]


def test_duplicate_open_invitation_rejected(invite, client_for, org_a):
    invite()
    owner = Membership.objects.get(organization=org_a, role=Role.OWNER)
    again = client_for(owner.user).post(
        reverse("invitation-list"), {"email": "NEW.worker@example.com", "role": "MANAGER"}
    )
    assert again.status_code == 400


def test_client_role_cannot_be_invited(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    response = client_for(owner.user).post(reverse("invitation-list"), {"email": "c@x.kg", "role": "CLIENT"})
    assert response.status_code == 400


def test_public_invitation_info_and_accept_as_new_user(api_client, invite, org_a):
    invitation = invite()
    url = reverse("auth-invitation", args=[invitation.token])

    info = api_client.get(url).json()
    assert info == {
        "email": "new.worker@example.com",
        "role": "WAREHOUSE",
        "organization_name": org_a.name,
        "expires_at": info["expires_at"],
        "user_exists": False,
    }

    response = api_client.post(url, {"full_name": "Бакыт", "password": "Warehouse-pass-2026"})
    assert response.status_code == 200, response.json()
    assert response.json()["user"]["memberships"][0]["role"] == "WAREHOUSE"
    assert Membership.objects.filter(organization=org_a, user__email="new.worker@example.com").exists()

    assert api_client.post(url, {"full_name": "X", "password": "Warehouse-pass-2026"}).status_code == 404


def test_accept_requires_valid_password_for_new_user(api_client, invite):
    invitation = invite()
    response = api_client.post(reverse("auth-invitation", args=[invitation.token]), {"full_name": "A", "password": "1"})
    assert response.status_code == 400
    assert not Membership.objects.filter(user__email=invitation.email).exists()


def test_existing_user_must_be_logged_in_as_invited_email(api_client, client_for, invite, org_a):
    existing = UserFactory(email="new.worker@example.com")
    stranger = UserFactory()
    invitation = invite()
    url = reverse("auth-invitation", args=[invitation.token])

    anonymous = api_client.post(url, {"password": PASSWORD})
    assert anonymous.status_code == 400
    assert (
        anonymous.json()["error"]["details"]["detail"] == "Войдите в аккаунт с этим email, чтобы принять приглашение."
    )

    assert client_for(stranger).post(url, {}).status_code == 400
    assert client_for(existing).post(url, {}).status_code == 200
    assert Membership.objects.get(user=existing, organization=org_a).role == Role.WAREHOUSE


def test_revoked_and_expired_invitations_cannot_be_used(api_client, invite, client_for, org_a):
    revoked = invite("a@example.com")
    owner = Membership.objects.get(organization=org_a, role=Role.OWNER)
    assert client_for(owner.user).post(reverse("invitation-revoke", args=[revoked.pk])).status_code == 204

    expired = invite("b@example.com")
    Invitation.objects.filter(pk=expired.pk).update(expires_at=timezone.now() - timedelta(minutes=1))

    for inv in (revoked, expired):
        url = reverse("auth-invitation", args=[inv.token])
        assert api_client.get(url).status_code == 404
        assert api_client.post(url, {"full_name": "X", "password": "Valid-pass-2026"}).status_code == 404


def test_cannot_invite_existing_member(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    worker = member(org_a, Role.WAREHOUSE)
    response = client_for(owner.user).post(reverse("invitation-list"), {"email": worker.user.email, "role": "MANAGER"})
    assert response.status_code == 400
