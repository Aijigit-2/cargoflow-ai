"""seed_demo builds a flagged demo company through the real services and never touches other companies."""

import pytest
from django.core.management import CommandError, call_command

from apps.core import demo
from apps.documents.models import Document, DocumentStatus
from apps.organizations.models import Organization
from apps.shipments.models import Shipment

from .factories import OrganizationFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def debug(settings):
    settings.DEBUG = True
    return settings


def test_seed_creates_flagged_demo_with_every_stage(debug, django_capture_on_commit_callbacks):
    real = OrganizationFactory(name="Real Co")
    with django_capture_on_commit_callbacks(execute=True):
        call_command("seed_demo", "--password", "Demo-pass-12345")
    organization = demo.find_demo()
    assert organization.is_demo and not Organization.objects.get(pk=real.pk).is_demo
    statuses = set(Shipment.objects.filter(organization=organization).values_list("status", flat=True))
    assert {"CREATED", "IN_WAREHOUSE", "IN_TRANSIT", "DELIVERED", "EXCEPTION", "ASSIGNED_TO_TRIP"} <= statuses
    document = Document.objects.get(organization=organization)
    assert document.status == DocumentStatus.NEEDS_REVIEW and document.shipment is None  # OCR never creates shipments
    assert all(m.user.email.endswith(".test") for m in organization.memberships.select_related("user"))


def test_seed_refuses_duplicates_and_production(debug, settings):
    call_command("seed_demo", "--password", "Demo-pass-12345")
    with pytest.raises(CommandError, match="already exists"):
        call_command("seed_demo", "--password", "Demo-pass-12345")
    call_command("seed_demo", "--password", "Demo-pass-12345", "--reset")
    assert Organization.objects.filter(is_demo=True).count() == 1
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG=False"):
        call_command("seed_demo", "--password", "Demo-pass-12345", "--reset")


def test_delete_demo_refuses_real_company():
    with pytest.raises(ValueError):
        demo.delete_demo(OrganizationFactory(is_demo=False))
