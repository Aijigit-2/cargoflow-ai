import pytest
from django.urls import reverse

from apps.core import health


@pytest.mark.django_db
def test_health_ok_when_db_and_redis_up(api_client, monkeypatch):
    monkeypatch.setattr(health, "check_redis", lambda: {"status": "ok", "latency_ms": 0.1})
    response = api_client.get(reverse("health"))
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["checks"]["database"]["status"] == "ok"


@pytest.mark.django_db
def test_health_returns_503_when_redis_down(api_client, settings):
    settings.REDIS_URL = "redis://127.0.0.1:1/0"  # nothing listens on port 1
    response = api_client.get(reverse("health"))
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["redis"]["status"] == "error"


@pytest.mark.django_db
def test_health_sets_request_id_header(api_client, monkeypatch):
    monkeypatch.setattr(health, "check_redis", lambda: {"status": "ok"})
    response = api_client.get(reverse("health"), HTTP_X_REQUEST_ID="abc12345-test")
    assert response["X-Request-ID"] == "abc12345-test"


@pytest.mark.django_db
def test_invalid_request_id_is_replaced(api_client, monkeypatch):
    monkeypatch.setattr(health, "check_redis", lambda: {"status": "ok"})
    response = api_client.get(reverse("health"), HTTP_X_REQUEST_ID="bad id with spaces\n")
    assert response["X-Request-ID"] != "bad id with spaces\n"
    assert len(response["X-Request-ID"]) == 32


def test_storage_check_reports_error_when_s3_unreachable(settings):
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": "x",
                "endpoint_url": "http://127.0.0.1:1",
                "access_key": "a",
                "secret_key": "b",
                "region_name": "us-east-1",
            },
        },
    }
    assert health.check_storage()["status"] == "error"


def test_storage_check_skips_non_s3_backend():
    assert health.check_storage() == {"status": "ok", "backend": "local"}
