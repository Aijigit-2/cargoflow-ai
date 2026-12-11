import factory
from django.contrib.auth import get_user_model

from apps.organizations.models import Membership, Organization, Role

PASSWORD = "Str0ng-pass-for-tests"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = get_user_model()
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    full_name = factory.Faker("name")

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        self.set_password(extracted or PASSWORD)
        if create:
            self.save(update_fields=["password"])


class OrganizationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Organization

    name = factory.Sequence(lambda n: f"Cargo Company {n}")
    slug = factory.Sequence(lambda n: f"cargo-company-{n}")


class MembershipFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Membership

    user = factory.SubFactory(UserFactory)
    organization = factory.SubFactory(OrganizationFactory)
    role = Role.MANAGER
    # A CLIENT is always bound to a customer of the same organization (DB constraint).
    customer = factory.Maybe(
        factory.LazyAttribute(lambda m: m.role == Role.CLIENT),
        yes_declaration=factory.LazyAttribute(lambda m: CustomerFactory(organization=m.organization)),
        no_declaration=None,
    )


class CustomerFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = "customers.Customer"

    organization = factory.SubFactory(OrganizationFactory)
    name = factory.Faker("name")
    phone = factory.Sequence(lambda n: f"+996 555 {n:06d}")


def make_shipment(organization, user=None, customer=None, **overrides):
    """Create a shipment through the service, as the API does (internal number + initial StatusEvent)."""
    from apps.shipments.services import create_shipment

    data = {
        "customer": customer or CustomerFactory(organization=organization),
        "description": "Одежда, 3 мешка",
        "sender_name": "Guangzhou Textile Co",
        "recipient_name": "Асель",
        "recipient_phone": "+996 700 111 222",
        "origin_country": "CN",
        "origin_city": "Guangzhou",
        "destination_country": "KG",
        "destination_city": "Бишкек",
        "weight_kg": "42.500",
        "pieces": 3,
    }
    data.update(overrides)
    return create_shipment(organization=organization, user=user, **data)


def make_ready_shipment(organization, user=None, **overrides):
    """A shipment that went CREATED → RECEIVED → IN_WAREHOUSE → READY_FOR_DISPATCH through the service."""
    from apps.organizations.models import Role
    from apps.shipments.services import change_status

    shipment = make_shipment(organization, user, **overrides)
    for status in ("RECEIVED", "IN_WAREHOUSE", "READY_FOR_DISPATCH"):
        change_status(shipment=shipment, to_status=status, user=user, role=Role.MANAGER)
    shipment.refresh_from_db()
    return shipment
