import pytest
from django.urls import reverse

from apps.customers.models import Customer
from apps.organizations.models import Role

from .factories import CustomerFactory, make_shipment

pytestmark = pytest.mark.django_db

PAYLOAD = {"name": "Нурлан", "company_name": "Ош Текстиль", "phone": "+996 555 12 34 56", "city": "Ош"}


def test_manager_creates_customer_in_own_organization(client_for, org_a, org_b, member):
    manager = member(org_a, Role.MANAGER)
    response = client_for(manager.user).post(reverse("customer-list"), {**PAYLOAD, "organization": org_b.pk})
    assert response.status_code == 201, response.json()
    assert Customer.objects.get(pk=response.json()["id"]).organization == org_a


@pytest.mark.parametrize("role", [Role.WAREHOUSE, Role.DISPATCHER])
def test_operational_staff_can_read_but_not_create(client_for, org_a, member, role):
    staff = member(org_a, role)
    CustomerFactory(organization=org_a)
    client = client_for(staff.user)
    assert client.get(reverse("customer-list")).json()["count"] == 1
    assert client.post(reverse("customer-list"), PAYLOAD).status_code == 403


def test_client_role_has_no_access(client_for, org_a, member):
    client = member(org_a, Role.CLIENT)
    assert client_for(client.user).get(reverse("customer-list")).status_code == 403


def test_customers_are_isolated(client_for, org_a, org_b, member):
    owner_a = member(org_a, Role.OWNER)
    foreign = CustomerFactory(organization=org_b, name="Чужой клиент")
    CustomerFactory(organization=org_a, name="Свой клиент")
    client = client_for(owner_a.user)
    url = reverse("customer-detail", args=[foreign.pk])

    names = [c["name"] for c in client.get(reverse("customer-list")).json()["results"]]
    assert names == ["Свой клиент"]
    assert client.get(url).status_code == 404
    assert client.patch(url, {"name": "hacked"}).status_code == 404
    assert client.delete(url).status_code == 404
    foreign.refresh_from_db()
    assert foreign.name == "Чужой клиент"


def test_search_and_shipments_count(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    target = CustomerFactory(organization=org_a, name="Айгерим", phone="+996 777 000 111")
    CustomerFactory(organization=org_a, name="Бакыт")
    make_shipment(org_a, customer=target)
    make_shipment(org_a, customer=target)

    results = client_for(manager.user).get(reverse("customer-list"), {"search": "777 000"}).json()["results"]
    assert [(c["name"], c["shipments_count"]) for c in results] == [("Айгерим", 2)]


def test_customer_with_shipments_cannot_be_deleted(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    customer = CustomerFactory(organization=org_a)
    make_shipment(org_a, customer=customer)
    response = client_for(manager.user).delete(reverse("customer-detail", args=[customer.pk]))
    assert response.status_code == 400
    assert response.json()["error"]["details"]["detail"].startswith("У клиента есть грузы")
    assert Customer.objects.filter(pk=customer.pk).exists()


def test_customer_without_shipments_can_be_deleted(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    customer = CustomerFactory(organization=org_a)
    assert client_for(manager.user).delete(reverse("customer-detail", args=[customer.pk])).status_code == 204


@pytest.mark.parametrize("phone", ["123", "call me", "+996 555 abc 123"])
def test_invalid_phone_rejected(client_for, org_a, member, phone):
    manager = member(org_a, Role.MANAGER)
    response = client_for(manager.user).post(reverse("customer-list"), {**PAYLOAD, "phone": phone})
    assert response.status_code == 400
    assert "phone" in response.json()["error"]["details"]
