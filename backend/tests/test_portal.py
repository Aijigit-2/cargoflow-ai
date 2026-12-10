"""Client portal: invitation by the company, a client sees only their own shipments and shared documents."""

from unittest import mock

import pytest
from django.core import mail
from django.urls import reverse

from apps.documents.models import Document
from apps.organizations.models import Invitation, Membership, Role

from .documents_helpers import text_pdf, upload
from .factories import PASSWORD, CustomerFactory, UserFactory, make_shipment

pytestmark = pytest.mark.django_db
SHIPMENTS = reverse("portal-shipment-list")


def detail(shipment):
    return reverse("portal-shipment-detail", args=[shipment.tracking_number])


def access_url(customer):
    return reverse("customer-portal-access", args=[customer.pk])


@pytest.fixture
def manager(org_a, member):
    return member(org_a, Role.MANAGER)


@pytest.fixture
def customer(org_a):
    return CustomerFactory(organization=org_a, name="ОсОО Ала-Тоо Трейд")


@pytest.fixture
def client_user(org_a, customer, member):
    return member(org_a, Role.CLIENT, customer=customer).user


def test_invited_client_signs_up_and_lands_in_portal(
    api_client, client_for, manager, customer, org_a, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(manager.user).post(access_url(customer), {"email": "Buyer@Example.kg"}, format="json")
    assert response.status_code == 201, response.json()
    invitation = Invitation.objects.get(customer=customer)
    assert invitation.role == Role.CLIENT and invitation.email == "buyer@example.kg"
    assert "кабинет клиента" in mail.outbox[0].body
    assert response.json()["invitations"][0]["invite_url"].endswith(invitation.token)
    # The staff invitation list (Team page) does not show client invitations.
    assert client_for(member_owner(org_a).user).get(reverse("invitation-list")).json()["count"] == 0

    accepted = api_client.post(
        reverse("auth-invitation", args=[invitation.token]), {"password": PASSWORD, "full_name": "Бакыт"}
    )
    assert accepted.status_code == 200, accepted.json()
    assert accepted.json()["user"]["memberships"][0]["role"] == "CLIENT"
    membership = Membership.objects.get(user__email="buyer@example.kg")
    assert membership.customer == customer

    make_shipment(org_a, customer=customer)
    portal = client_for(membership.user)
    assert portal.get(reverse("portal-me")).json()["customer_name"] == "ОсОО Ала-Тоо Трейд"
    assert portal.get(SHIPMENTS).json()["count"] == 1
    assert client_for(manager.user).get(access_url(customer)).json()["members"][0]["email"] == "buyer@example.kg"


def member_owner(org):
    from .factories import MembershipFactory

    return MembershipFactory(organization=org, role=Role.OWNER)


def test_client_sees_only_own_customer_shipments(client_for, org_a, org_b, customer, client_user):
    own = make_shipment(org_a, customer=customer, notes="Внутреннее примечание", price="99.00")
    neighbour = make_shipment(org_a)  # other customer of the same company
    foreign = make_shipment(org_b)
    portal = client_for(client_user)

    listed = portal.get(SHIPMENTS).json()
    assert [s["tracking_number"] for s in listed["results"]] == [own.tracking_number]
    assert portal.get(detail(neighbour)).status_code == 404
    assert portal.get(detail(foreign)).status_code == 404
    # Company B's header does not widen access.
    assert client_for(client_user, org_b).get(detail(foreign)).status_code == 404

    body = portal.get(detail(own)).json()
    assert body["price"] == "99.00" and body["recipient_name"] == own.recipient_name
    assert [e["status"] for e in body["timeline"]] == ["CREATED"]
    for hidden in ("notes", "internal_number", "current_location", "created_by", "customer"):
        assert hidden not in body
    assert "Внутреннее примечание" not in portal.get(detail(own)).content.decode()


def test_client_search_by_tracking_number(client_for, org_a, customer, client_user):
    first = make_shipment(org_a, customer=customer)
    make_shipment(org_a, customer=customer)
    response = client_for(client_user).get(SHIPMENTS, {"search": first.tracking_number})
    assert [s["tracking_number"] for s in response.json()["results"]] == [first.tracking_number]


def test_client_cannot_use_internal_api_and_staff_cannot_use_portal(client_for, org_a, client_user, manager):
    for name in ("shipment-list", "customer-list", "document-list", "trip-list"):
        assert client_for(client_user).get(reverse(name)).status_code == 403
    response = client_for(manager.user).get(SHIPMENTS)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "no_client_access"
    assert client_for(UserFactory()).get(SHIPMENTS).status_code == 403


def test_anonymous_cannot_open_portal(api_client):
    assert api_client.get(SHIPMENTS).status_code == 401


def _document(client, shipment):
    with mock.patch("apps.documents.tasks.process_document_task.delay"):
        response = client.post(
            reverse("document-list"),
            {"file": upload(text_pdf(), "invoice.pdf"), "shipment": shipment.pk},
            format="multipart",
        )
    assert response.status_code == 201, response.json()
    return Document.objects.get(pk=response.json()["id"])


def test_client_sees_only_shared_documents(client_for, org_a, customer, client_user, manager, member):
    shipment = make_shipment(org_a, customer=customer)
    staff = client_for(manager.user)
    shared, hidden = _document(staff, shipment), _document(staff, shipment)
    visibility = reverse("document-visibility", args=[shared.pk])

    dispatcher = client_for(member(org_a, Role.DISPATCHER).user)
    assert dispatcher.post(visibility, {"visible_to_client": True}, format="json").status_code == 403
    response = staff.post(visibility, {"visible_to_client": True}, format="json")
    assert response.status_code == 200 and response.json()["visible_to_client"] is True

    portal = client_for(client_user)
    documents = portal.get(detail(shipment)).json()["documents"]
    assert [d["id"] for d in documents] == [shared.pk]
    file_url = reverse("portal-shipment-document-file", args=[shipment.tracking_number, shared.pk])
    assert portal.get(file_url).status_code == 200
    hidden_url = reverse("portal-shipment-document-file", args=[shipment.tracking_number, hidden.pk])
    assert portal.get(hidden_url).status_code == 404


def test_document_without_shipment_cannot_be_shared(client_for, manager):
    with mock.patch("apps.documents.tasks.process_document_task.delay"):
        response = client_for(manager.user).post(
            reverse("document-list"), {"file": upload(text_pdf(), "a.pdf")}, format="multipart"
        )
    url = reverse("document-visibility", args=[response.json()["id"]])
    response = client_for(manager.user).post(url, {"visible_to_client": True}, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "document_without_shipment"


def test_shared_document_of_another_customer_is_not_reachable(client_for, org_a, customer, client_user, manager):
    other_shipment = make_shipment(org_a)
    document = _document(client_for(manager.user), other_shipment)
    client_for(manager.user).post(
        reverse("document-visibility", args=[document.pk]), {"visible_to_client": True}, format="json"
    )
    own = make_shipment(org_a, customer=customer)
    url = reverse("portal-shipment-document-file", args=[own.tracking_number, document.pk])
    assert client_for(client_user).get(url).status_code == 404


def test_revoked_client_loses_access(client_for, org_a, customer, client_user, manager):
    membership = Membership.objects.get(user=client_user)
    url = reverse("customer-portal-member", args=[customer.pk, membership.pk])
    assert client_for(manager.user).delete(url).status_code == 204
    assert client_for(client_user).get(SHIPMENTS).status_code == 403


def test_staff_cannot_be_invited_as_client_but_client_can_become_staff(client_for, org_a, customer, manager):
    response = client_for(manager.user).post(access_url(customer), {"email": manager.user.email}, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["reason"] == "already_member"

    client = Membership.objects.create(user=UserFactory(), organization=org_a, role=Role.CLIENT, customer=customer)
    owner = member_owner(org_a)
    invite = client_for(owner.user).post(
        reverse("invitation-list"), {"email": client.user.email, "role": "WAREHOUSE"}, format="json"
    )
    assert invite.status_code == 201, invite.json()
    token = Invitation.objects.get(email=client.user.email, role=Role.WAREHOUSE).token
    assert client_for(client.user).post(reverse("auth-invitation", args=[token]), {}).status_code == 200
    client.refresh_from_db()
    assert client.role == Role.WAREHOUSE and client.customer is None


def test_portal_access_management_is_isolated_and_for_management_only(client_for, org_a, org_b, customer, member):
    assert client_for(member(org_b, Role.OWNER).user).get(access_url(customer)).status_code == 404
    assert (
        client_for(member(org_b, Role.OWNER).user)
        .post(access_url(customer), {"email": "x@y.kg"}, format="json")
        .status_code
        == 404
    )
    assert client_for(member(org_a, Role.DISPATCHER).user).get(access_url(customer)).status_code == 403
    assert not Invitation.objects.exists()


def test_inactive_customer_cannot_get_access(client_for, org_a, manager):
    customer = CustomerFactory(organization=org_a, is_active=False)
    response = client_for(manager.user).post(access_url(customer), {"email": "x@y.kg"}, format="json")
    assert response.json()["error"]["reason"] == "customer_inactive"


def test_client_invitation_can_be_revoked(api_client, client_for, customer, manager):
    client_for(manager.user).post(access_url(customer), {"email": "a@b.kg"}, format="json")
    invitation = Invitation.objects.get()
    url = reverse("customer-portal-invitation", args=[customer.pk, invitation.pk])
    assert client_for(manager.user).delete(url).status_code == 204
    assert api_client.get(reverse("auth-invitation", args=[invitation.token])).status_code == 404


def test_client_can_create_share_link_for_own_shipment(api_client, client_for, org_a, customer, client_user):
    shipment = make_shipment(org_a, customer=customer)
    url = reverse("portal-shipment-tracking-link", args=[shipment.tracking_number])
    assert client_for(client_user).get(url).json()["url"] is None
    link = client_for(client_user).post(url).json()["url"]
    token = link.rsplit("/", 1)[-1]
    assert api_client.get(reverse("public-tracking", args=[token])).status_code == 200
