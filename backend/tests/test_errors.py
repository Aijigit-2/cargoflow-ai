import pytest
from django.urls import path
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView


class _Input(serializers.Serializer):
    weight_kg = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=0)


class _ValidationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        _Input(data=request.data).is_valid(raise_exception=True)


class _CrashView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raise RuntimeError("boom")


urlpatterns = [
    path("t/validation/", _ValidationView.as_view()),
    path("t/crash/", _CrashView.as_view()),
]


@pytest.fixture
def test_urls(settings):
    settings.ROOT_URLCONF = __name__


@pytest.mark.django_db
def test_unauthenticated_uses_error_format(api_client):
    response = api_client.get("/api/v1/does-not-exist/")
    assert response.status_code == 404


def test_validation_error_format(api_client, test_urls):
    response = api_client.post("/t/validation/", {"weight_kg": "-1"}, format="json")
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert "weight_kg" in error["details"]
    assert error["request_id"]


def test_unhandled_error_hides_details(api_client, test_urls):
    api_client.raise_request_exception = False
    response = api_client.get("/t/crash/")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "server_error"
    assert "boom" not in response.content.decode()


def test_openapi_schema_is_served(api_client):
    response = api_client.get("/api/schema/")
    assert response.status_code == 200
    assert b"/api/v1/health/" in response.content
