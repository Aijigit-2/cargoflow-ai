"""List endpoints must not run one query per row (N+1): the query count is the same for 2 and 6 rows."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.billing import services as billing
from apps.billing.models import Plan
from apps.documents import services as documents
from apps.organizations.models import Role
from apps.trips import services as trips

from .documents_helpers import text_pdf
from .factories import CustomerFactory, MembershipFactory, make_ready_shipment

pytestmark = pytest.mark.django_db

STAFF_LISTS = [
    "shipment-list",
    "customer-list",
    "trip-list",
    "document-list",
    "member-list",
    "notification-list",
    "audit-list",
    "invoice-list",
    "warehouse-shipment-list",
]


def add_rows(org, owner, client_member, count):
    from django.utils import timezone

    customer = client_member.customer
    for i in range(count):
        shipment = make_ready_shipment(org, owner.user, customer=customer)
        trip = trips.create_trip(
            organization=org,
            user=owner.user,
            origin_country="KG",
            origin_city="Бишкек",
            destination_country="KZ",
            destination_city="Алматы",
            planned_departure_at=timezone.now(),
        )
        trips.add_shipments(trip=trip, shipment_ids=[shipment.pk], user=owner.user)
        CustomerFactory(organization=org)
        MembershipFactory(organization=org, role=Role.WAREHOUSE)
        documents.upload_document(
            organization=org, user=owner.user, upload=SimpleUploadedFile(f"d{i}.pdf", text_pdf()), shipment=shipment
        )
        billing.activate(
            organization=org, plan=Plan.objects.get(code="pro"), months=1, payment_reference=f"P{i}", user=owner.user
        )
        make_ready_shipment(org, owner.user, customer=CustomerFactory(organization=org))


def counts(client, names):
    result = {}
    for name in names:
        with CaptureQueriesContext(connection) as ctx:
            response = client.get(reverse(name))
        assert response.status_code == 200, (name, response.status_code)
        result[name] = len(ctx.captured_queries)
    return result


def test_staff_lists_have_constant_query_count(client_for, org_a, member, django_capture_on_commit_callbacks):
    owner = member(org_a, Role.OWNER)
    client_member = member(org_a, Role.CLIENT)
    client = client_for(owner.user)
    with django_capture_on_commit_callbacks(execute=True):
        add_rows(org_a, owner, client_member, 2)
    small = counts(client, STAFF_LISTS)
    with django_capture_on_commit_callbacks(execute=True):
        add_rows(org_a, owner, client_member, 4)
    assert counts(client, STAFF_LISTS) == small


def test_portal_list_has_constant_query_count(client_for, org_a, member, django_capture_on_commit_callbacks):
    owner = member(org_a, Role.OWNER)
    client_member = member(org_a, Role.CLIENT)
    client = client_for(client_member.user)
    with django_capture_on_commit_callbacks(execute=True):
        add_rows(org_a, owner, client_member, 2)
    small = counts(client, ["portal-shipment-list"])
    with django_capture_on_commit_callbacks(execute=True):
        add_rows(org_a, owner, client_member, 4)
    assert counts(client, ["portal-shipment-list"]) == small
