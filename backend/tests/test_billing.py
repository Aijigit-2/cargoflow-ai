"""Plans, trial, effective state, limits, manual activation and billing history."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.billing import services
from apps.billing.models import Invoice, InvoiceStatus, Plan, Subscription, SubscriptionStatus
from apps.organizations.models import Role
from apps.shipments.models import Shipment

from .documents_helpers import text_pdf, upload
from .factories import CustomerFactory, make_shipment
from .test_shipments import payload

pytestmark = pytest.mark.django_db
SUBSCRIPTION = reverse("billing-subscription")
PLANS = reverse("billing-plans")
REQUEST = reverse("billing-request-change")
INVOICES = reverse("invoice-list")


def plan(code) -> Plan:
    return Plan.objects.get(code=code)


def set_plan(organization, code, status=SubscriptionStatus.ACTIVE, days=30):
    subscription = services.get_subscription(organization)
    subscription.plan = plan(code)
    subscription.status = status
    end = timezone.now() + timedelta(days=days)
    subscription.current_period_end = end if status == SubscriptionStatus.ACTIVE else None
    subscription.trial_ends_at = end if status == SubscriptionStatus.TRIAL else None
    subscription.save()
    return subscription


def expire(organization):
    subscription = services.get_subscription(organization)
    subscription.trial_ends_at = timezone.now() - timedelta(minutes=1)
    subscription.save()


def test_seeded_plans_match_brief():
    prices = {p.code: (p.price_month, p.currency) for p in Plan.objects.all()}
    assert prices == {
        "starter": (Decimal("2990.00"), "KGS"),
        "business": (Decimal("5990.00"), "KGS"),
        "pro": (Decimal("9990.00"), "KGS"),
    }


def test_registration_starts_14_day_business_trial(api_client):
    response = api_client.post(
        reverse("auth-register"),
        {"email": "boss@new.kg", "password": "Very-secure-pass-2026", "full_name": "Бос",
         "organization_name": "Новая", "country": "KG"},
        format="json",
    )  # fmt: skip
    assert response.status_code == 201, response.json()
    subscription = Subscription.objects.get(organization__memberships__user__email="boss@new.kg")
    assert subscription.status == SubscriptionStatus.TRIAL and subscription.plan.code == "business"
    assert timedelta(days=13, hours=23) < subscription.trial_ends_at - timezone.now() <= timedelta(days=14)


def test_effective_state_trial_active_grace_expired(org_a):
    subscription = services.get_subscription(org_a)
    assert services.state(subscription).state == "TRIAL"
    assert services.state(subscription, subscription.trial_ends_at + timedelta(seconds=1)).state == "EXPIRED"
    invoice = services.activate(organization=org_a, plan=plan("starter"), months=1, payment_reference="P-1")
    subscription.refresh_from_db()
    end = invoice.period_end
    assert services.state(subscription).state == "ACTIVE"
    assert services.state(subscription, end + timedelta(days=1)).state == "GRACE"
    assert services.state(subscription, end + timedelta(days=services.GRACE_DAYS, seconds=1)).state == "EXPIRED"


def test_subscription_endpoint_shows_plan_features_and_usage(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    make_shipment(org_a, owner.user)
    body = client_for(owner.user).get(SUBSCRIPTION).json()
    assert body["status"] == "TRIAL" and body["is_working"] is True
    assert body["plan"]["code"] == "business" and body["plan"]["has_ocr"] is True
    assert body["days_left"] in (13, 14)
    assert body["usage"] == {"shipments_this_month": 1, "staff_seats": 1}
    assert [p["code"] for p in client_for(owner.user).get(PLANS).json()] == ["starter", "business", "pro"]


def test_expired_subscription_blocks_new_work_but_not_reading(client_for, org_a, member):
    manager = member(org_a, Role.MANAGER)
    shipment = make_shipment(org_a, manager.user)
    expire(org_a)
    client = client_for(manager.user)
    assert client.get(reverse("shipment-detail", args=[shipment.pk])).status_code == 200
    customer = CustomerFactory(organization=org_a)
    response = client.post(reverse("shipment-list"), payload(customer), format="json")
    assert response.status_code == 402
    assert response.json()["error"]["reason"] == "subscription_inactive"


def test_monthly_shipment_limit(org_a, member):
    owner = member(org_a, Role.OWNER)
    set_plan(org_a, "starter")
    Plan.objects.filter(code="starter").update(max_shipments_month=2)
    make_shipment(org_a, owner.user)
    make_shipment(org_a, owner.user)
    with pytest.raises(services.PlanRestriction) as exc:
        make_shipment(org_a, owner.user)
    assert exc.value.get_codes() == "plan_limit"
    Shipment.objects.update(created_at=timezone.now() - timedelta(days=40))  # previous month does not count
    make_shipment(org_a, owner.user)


def test_staff_limit_counts_open_invitations(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    set_plan(org_a, "starter")  # 3 staff
    member(org_a, Role.MANAGER)
    client = client_for(owner.user)
    assert client.post(reverse("invitation-list"), {"email": "w@x.kg", "role": "WAREHOUSE"}).status_code == 201
    response = client.post(reverse("invitation-list"), {"email": "d@x.kg", "role": "DISPATCHER"})
    assert response.status_code == 402 and response.json()["error"]["reason"] == "plan_limit"


def test_starter_has_no_ocr_analytics_or_client_portal(client_for, org_a, member):
    owner = member(org_a, Role.OWNER)
    client_member = member(org_a, Role.CLIENT)
    set_plan(org_a, "starter")
    client = client_for(owner.user)
    doc = client.post(reverse("document-list"), {"file": upload(text_pdf(), "a.pdf")}, format="multipart")
    assert doc.status_code == 402 and doc.json()["error"]["reason"] == "feature_unavailable"
    assert client.get(reverse("analytics-report")).status_code == 402
    assert client.get(reverse("analytics-export")).status_code == 402
    assert client.get(reverse("analytics-dashboard")).status_code == 200  # operational dashboard in every plan
    customer = CustomerFactory(organization=org_a)
    invite = client.post(reverse("customer-portal-access", args=[customer.pk]), {"email": "c@x.kg"}, format="json")
    assert invite.status_code == 402
    assert client_for(client_member.user).get(reverse("portal-shipment-list")).status_code == 402


def test_manual_activation_creates_invoice_and_extends_paid_period(org_a, member):
    owner = member(org_a, Role.OWNER)
    first = services.activate(
        organization=org_a, plan=plan("pro"), months=2, payment_reference="KICB 77", user=owner.user
    )
    assert first.amount == Decimal("19980.00") and first.currency == "KGS" and first.status == InvoiceStatus.PAID
    second = services.activate(organization=org_a, plan=plan("pro"), months=1, payment_reference="KICB 78")
    assert second.period_start == first.period_end  # paid ahead: extends, does not overlap
    subscription = services.get_subscription(org_a)
    assert subscription.status == SubscriptionStatus.ACTIVE and subscription.current_period_end == second.period_end
    assert first.number != second.number


@pytest.mark.parametrize("months, ref", [(0, "x"), (13, "x"), (1, "  ")])
def test_activation_validates_input(org_a, months, ref):
    with pytest.raises(services.ValidationError):
        services.activate(organization=org_a, plan=plan("pro"), months=months, payment_reference=ref)
    assert not Invoice.objects.exists()


def test_cancelled_invoice_rolls_back_period(org_a):
    first = services.activate(organization=org_a, plan=plan("starter"), months=1, payment_reference="1")
    second = services.activate(organization=org_a, plan=plan("pro"), months=1, payment_reference="2")
    services.cancel_invoice(second)
    subscription = services.get_subscription(org_a)
    assert subscription.plan.code == "starter" and subscription.current_period_end == first.period_end


def test_owner_requests_plan_admin_is_emailed(client_for, org_a, member, settings, django_capture_on_commit_callbacks):
    settings.BILLING_ADMIN_EMAIL = "billing@cargoflow.kg"
    owner = member(org_a, Role.OWNER)
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(owner.user).post(REQUEST, {"plan": "pro"}, format="json")
    assert response.status_code == 200 and response.json()["requested_plan"]["code"] == "pro"
    assert mail.outbox[0].to == ["billing@cargoflow.kg"] and org_a.name in mail.outbox[0].subject
    assert services.get_subscription(org_a).plan.code == "business"  # nothing changes before payment
    services.activate(organization=org_a, plan=plan("pro"), months=1, payment_reference="P")
    assert services.get_subscription(org_a).requested_plan is None


@pytest.mark.parametrize("role", [Role.MANAGER, Role.WAREHOUSE, Role.DISPATCHER])
def test_only_owner_requests_plans_and_sees_invoices(client_for, org_a, member, role):
    client = client_for(member(org_a, role).user)
    assert client.get(SUBSCRIPTION).status_code == 200
    assert client.post(REQUEST, {"plan": "pro"}, format="json").status_code == 403
    assert client.get(INVOICES).status_code == 403


def test_client_has_no_access_to_billing(client_for, org_a, member):
    assert client_for(member(org_a, Role.CLIENT).user).get(SUBSCRIPTION).status_code == 403


def test_company_b_does_not_see_company_a_invoices(client_for, org_a, org_b, member):
    services.activate(organization=org_a, plan=plan("pro"), months=1, payment_reference="A")
    owner_a, owner_b = member(org_a, Role.OWNER), member(org_b, Role.OWNER)
    assert len(client_for(owner_a.user).get(INVOICES).json()["results"]) == 1
    assert client_for(owner_b.user).get(INVOICES).json()["results"] == []
    assert client_for(owner_b.user).get(SUBSCRIPTION).json()["status"] == "TRIAL"


def test_activate_subscription_command(org_a, capsys):
    call_command("activate_subscription", org_a.slug, "business", "--months", "3", "--ref", "Перевод 15")
    invoice = Invoice.objects.get(organization=org_a)
    assert invoice.amount == Decimal("17970.00") and invoice.payment_reference == "Перевод 15"
    assert invoice.number in capsys.readouterr().out


def test_admin_records_payment_from_subscription_page(admin_client, org_a):
    subscription = services.get_subscription(org_a)
    url = reverse("admin:billing_activate", args=[subscription.pk])
    assert admin_client.get(url).status_code == 200
    response = admin_client.post(url, {"plan": plan("starter").pk, "months": 2, "payment_reference": "MBank 991"})
    assert response.status_code == 302
    invoice = Invoice.objects.get(organization=org_a)
    assert invoice.amount == Decimal("5980.00") and invoice.payment_reference == "MBank 991"
    assert admin_client.get(reverse("admin:billing_subscription_change", args=[subscription.pk])).status_code == 200
