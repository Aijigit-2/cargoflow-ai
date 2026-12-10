import pytest
from django.conf import settings
from django.core import mail
from django.urls import reverse

from apps.organizations.models import Membership, Role

from .factories import PASSWORD, UserFactory

pytestmark = pytest.mark.django_db

COOKIE = settings.JWT_REFRESH_COOKIE_NAME
REGISTER = {
    "organization_name": "Silk Road Cargo",
    "country": "KG",
    "full_name": "Айбек Асанов",
    "email": "Owner@SilkRoad.kg",
    "password": "Very-secure-pass-2026",
}


def test_register_creates_company_owner_and_session(api_client):
    response = api_client.post(reverse("auth-register"), REGISTER, format="json")
    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["access"]
    assert body["user"]["email"] == "owner@silkroad.kg"
    assert body["user"]["memberships"][0]["role"] == Role.OWNER
    assert body["user"]["memberships"][0]["organization_name"] == "Silk Road Cargo"

    cookie = response.cookies[COOKIE]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Strict"
    assert cookie["path"] == "/api/v1/auth/"
    assert "refresh" not in body  # refresh token never in the JSON body


def test_register_rejects_duplicate_email_case_insensitive(api_client):
    UserFactory(email="owner@silkroad.kg")
    response = api_client.post(reverse("auth-register"), REGISTER, format="json")
    assert response.status_code == 400
    assert "email" in response.json()["error"]["details"]
    assert Membership.objects.count() == 0


def test_register_rejects_weak_password(api_client):
    response = api_client.post(reverse("auth-register"), {**REGISTER, "password": "12345678"}, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_login_success_and_failure(api_client):
    UserFactory(email="disp@example.com")
    ok = api_client.post(reverse("auth-login"), {"email": "DISP@example.com", "password": PASSWORD}, format="json")
    assert ok.status_code == 200
    assert ok.json()["access"]
    assert COOKIE in ok.cookies

    bad = api_client.post(reverse("auth-login"), {"email": "disp@example.com", "password": "wrong"}, format="json")
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_credentials"


def test_inactive_user_cannot_login(api_client):
    UserFactory(email="gone@example.com", is_active=False)
    response = api_client.post(
        reverse("auth-login"), {"email": "gone@example.com", "password": PASSWORD}, format="json"
    )
    assert response.status_code == 401


def test_access_token_authenticates_me(api_client):
    user = UserFactory(email="me@example.com")
    access = api_client.post(reverse("auth-login"), {"email": user.email, "password": PASSWORD}).json()["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    response = api_client.get(reverse("auth-me"))
    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"


def test_me_requires_authentication(api_client):
    assert api_client.get(reverse("auth-me")).status_code == 401


def test_refresh_rotates_cookie_and_old_token_is_rejected(api_client):
    user = UserFactory()
    api_client.post(reverse("auth-login"), {"email": user.email, "password": PASSWORD})
    old_refresh = api_client.cookies[COOKIE].value

    first = api_client.post(reverse("auth-refresh"))
    assert first.status_code == 200
    assert first.json()["access"]
    new_refresh = first.cookies[COOKIE].value
    assert new_refresh != old_refresh

    api_client.cookies[COOKIE] = old_refresh  # replay the rotated (blacklisted) token
    replay = api_client.post(reverse("auth-refresh"))
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "session_expired"


def test_refresh_without_cookie_is_401(api_client):
    response = api_client.post(reverse("auth-refresh"))
    assert response.status_code == 401


def test_refresh_rejected_for_deactivated_user(api_client):
    user = UserFactory()
    api_client.post(reverse("auth-login"), {"email": user.email, "password": PASSWORD})
    user.is_active = False
    user.save()
    assert api_client.post(reverse("auth-refresh")).status_code == 401


def test_logout_revokes_refresh_token(api_client):
    user = UserFactory()
    api_client.post(reverse("auth-login"), {"email": user.email, "password": PASSWORD})
    refresh = api_client.cookies[COOKIE].value

    response = api_client.post(reverse("auth-logout"))
    assert response.status_code == 204
    assert response.cookies[COOKIE].value == ""

    api_client.cookies[COOKIE] = refresh
    assert api_client.post(reverse("auth-refresh")).status_code == 401


def test_login_is_rate_limited(api_client):
    UserFactory(email="target@example.com")
    payload = {"email": "target@example.com", "password": "wrong"}
    codes = [api_client.post(reverse("auth-login"), payload).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


def test_forgot_password_does_not_reveal_accounts(api_client):
    UserFactory(email="real@example.com")
    known = api_client.post(reverse("auth-password-forgot"), {"email": "real@example.com"})
    unknown = api_client.post(reverse("auth-password-forgot"), {"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert len(mail.outbox) == 1
    assert "reset-password?uid=" in mail.outbox[0].body


def _reset_link_params():
    link = next(line for line in mail.outbox[-1].body.splitlines() if "reset-password" in line)
    query = link.split("?", 1)[1]
    return dict(part.split("=", 1) for part in query.split("&"))


def test_reset_password_flow_is_single_use_and_logs_out_everywhere(api_client):
    user = UserFactory(email="reset@example.com")
    api_client.post(reverse("auth-login"), {"email": user.email, "password": PASSWORD})
    old_refresh = api_client.cookies[COOKIE].value

    api_client.post(reverse("auth-password-forgot"), {"email": user.email})
    params = _reset_link_params()
    new_password = "Brand-new-pass-2026"
    ok = api_client.post(reverse("auth-password-reset"), {**params, "new_password": new_password})
    assert ok.status_code == 204

    reused = api_client.post(reverse("auth-password-reset"), {**params, "new_password": "Another-pass-2026"})
    assert reused.status_code == 400

    api_client.cookies[COOKIE] = old_refresh
    assert api_client.post(reverse("auth-refresh")).status_code == 401
    login = api_client.post(reverse("auth-login"), {"email": user.email, "password": new_password})
    assert login.status_code == 200


def test_reset_password_with_garbage_token(api_client):
    response = api_client.post(
        reverse("auth-password-reset"), {"uid": "zzz", "token": "bad", "new_password": "Brand-new-pass-2026"}
    )
    assert response.status_code == 400


def test_change_password_requires_current_password(client_for):
    user = UserFactory()
    client = client_for(user)
    wrong = client.post(
        reverse("auth-password-change"), {"current_password": "nope", "new_password": "Brand-new-pass-2026"}
    )
    assert wrong.status_code == 400
    ok = client.post(
        reverse("auth-password-change"), {"current_password": PASSWORD, "new_password": "Brand-new-pass-2026"}
    )
    assert ok.status_code == 200
    user.refresh_from_db()
    assert user.check_password("Brand-new-pass-2026")
