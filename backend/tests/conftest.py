import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.organizations.models import Role

from .factories import MembershipFactory, OrganizationFactory


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()  # throttling state must not leak between tests
    yield
    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def client_for():
    """Return an APIClient authenticated as the given user (optionally acting in an organization)."""

    def make(user, organization=None):
        client = APIClient()
        client.force_authenticate(user)
        if organization is not None:
            client.credentials(HTTP_X_ORGANIZATION=organization.slug)
        return client

    return make


@pytest.fixture
def org_a():
    return OrganizationFactory(name="Company A")


@pytest.fixture
def org_b():
    return OrganizationFactory(name="Company B")


@pytest.fixture
def member():
    """member(org, role) → Membership with a fresh user."""

    def make(organization, role=Role.MANAGER, **kwargs):
        return MembershipFactory(organization=organization, role=role, **kwargs)

    return make
