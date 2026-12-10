"""Notifications: who gets what, no duplicates on task re-delivery, email retries, own-only API."""

import smtplib
from unittest import mock

import pytest
from django.core import mail
from django.urls import reverse

from apps.notifications import services
from apps.notifications.models import Delivery, DeliveryStatus, Notification, Preference
from apps.organizations.models import Role
from apps.shipments.services import change_status

from .factories import CustomerFactory, make_shipment
from .notifications_helpers import advance

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner(org_a, member):
    return member(org_a, Role.OWNER)


@pytest.fixture
def customer(org_a):
    return CustomerFactory(organization=org_a)


@pytest.fixture
def client_user(org_a, member, customer):
    return member(org_a, Role.CLIENT, customer=customer).user


@pytest.fixture
def shipment(org_a, owner, customer):
    return make_shipment(org_a, owner.user, customer=customer)


def test_client_is_notified_in_app_and_by_email_after_commit(
    shipment, owner, client_user, org_a, member, django_capture_on_commit_callbacks
):
    manager = member(org_a, Role.MANAGER).user
    with django_capture_on_commit_callbacks(execute=True):
        advance(shipment, owner.user, "RECEIVED")

    notification = Notification.objects.get()
    assert notification.recipient == client_user  # staff are not bothered with routine steps
    assert notification.title == "Груз принят"
    assert shipment.tracking_number in notification.body
    assert notification.link == f"/portal/shipments/{shipment.tracking_number}"
    assert not Notification.objects.filter(recipient=manager).exists()
    assert len(mail.outbox) == 1 and mail.outbox[0].to == [client_user.email]
    assert notification.link in mail.outbox[0].body
    assert notification.deliveries.get().status == DeliveryStatus.SENT


def test_nothing_is_sent_when_the_status_change_is_rolled_back(shipment, owner, client_user):
    # Without a commit the on_commit hook never fires.
    advance(shipment, owner.user, "RECEIVED")
    assert not Notification.objects.exists() and not mail.outbox


def test_problem_goes_to_staff_with_reason_and_to_client_without_it(
    shipment, owner, client_user, org_a, member, django_capture_on_commit_callbacks
):
    manager, dispatcher = member(org_a, Role.MANAGER).user, member(org_a, Role.DISPATCHER).user
    warehouse = member(org_a, Role.WAREHOUSE).user
    advance(shipment, owner.user, "RECEIVED")
    with django_capture_on_commit_callbacks(execute=True):
        change_status(
            shipment=shipment, to_status="EXCEPTION", user=owner.user, role=Role.OWNER, comment="Порван мешок"
        )

    by_user = {n.recipient: n for n in Notification.objects.filter(event="SHIPMENT_EXCEPTION")}
    assert set(by_user) == {manager, dispatcher, client_user}  # the owner did it himself; warehouse is not notified
    assert warehouse not in by_user
    assert "Порван мешок" in by_user[manager].body
    assert "Порван мешок" not in by_user[client_user].body
    assert by_user[manager].link == f"/shipments/{shipment.pk}"


def test_whole_route_notifies_the_client_once_per_step(
    shipment, owner, client_user, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        advance(shipment, owner.user, "DELIVERED")
    events = list(Notification.objects.filter(recipient=client_user).values_list("event", flat=True))
    # 8 steps; "Готов к отправке" is internal and does not notify.
    assert len(events) == 7 == len(set(events))
    assert len(mail.outbox) == 7


def test_repeated_task_does_not_duplicate_notifications_or_emails(
    shipment, owner, client_user, django_capture_on_commit_callbacks
):
    (event,) = advance(shipment, owner.user, "RECEIVED")
    with django_capture_on_commit_callbacks(execute=True):
        services.dispatch_status_event(event.pk)
        services.dispatch_status_event(event.pk)  # Celery re-delivery after a worker crash
    delivery = Delivery.objects.get()
    assert services.send_email(delivery.pk) == DeliveryStatus.SENT  # already sent: no second email
    assert Notification.objects.count() == 1
    assert len(mail.outbox) == 1


def test_email_failure_is_recorded_retried_and_finally_marked_failed(shipment, owner, client_user):
    (event,) = advance(shipment, owner.user, "RECEIVED")
    services.dispatch_status_event(event.pk)
    delivery = Delivery.objects.get()
    with mock.patch("apps.notifications.services.send_mail", side_effect=smtplib.SMTPServerDisconnected("down")):
        results = [services.send_email(delivery.pk) for _ in range(services.MAX_EMAIL_ATTEMPTS)]
    assert results == ["retry"] * (services.MAX_EMAIL_ATTEMPTS - 1) + [DeliveryStatus.FAILED]
    delivery.refresh_from_db()
    assert delivery.attempts == services.MAX_EMAIL_ATTEMPTS
    assert "SMTPServerDisconnected" in delivery.last_error
    assert Notification.objects.count() == 1  # the in-app notification is kept


def test_email_can_be_switched_off_by_user_and_globally(shipment, owner, client_user, settings):
    Preference.objects.create(user=client_user, email_enabled=False)
    (event,) = advance(shipment, owner.user, "RECEIVED")
    services.dispatch_status_event(event.pk)
    assert Notification.objects.count() == 1 and not Delivery.objects.exists()

    Preference.objects.filter(user=client_user).update(email_enabled=True)
    settings.NOTIFY_BY_EMAIL = False
    (event,) = [change_status(shipment=shipment, to_status="IN_WAREHOUSE", user=owner.user, role=Role.OWNER)]
    services.dispatch_status_event(event.pk)
    assert Notification.objects.count() == 2 and not Delivery.objects.exists()


def test_other_company_is_never_notified(
    org_b, member, shipment, owner, client_user, django_capture_on_commit_callbacks
):
    other_manager = member(org_b, Role.MANAGER).user
    other_client = member(org_b, Role.CLIENT).user
    with django_capture_on_commit_callbacks(execute=True):
        advance(shipment, owner.user, "DELIVERED")
    assert not Notification.objects.filter(recipient__in=[other_manager, other_client]).exists()


def test_api_shows_only_own_notifications_and_marks_them_read(client_for, shipment, owner, client_user, org_a, member):
    for event in advance(shipment, owner.user, "IN_WAREHOUSE"):
        services.dispatch_status_event(event.pk)
    stranger = member(org_a, Role.CLIENT, customer=CustomerFactory(organization=org_a)).user
    api = client_for(client_user)

    body = api.get(reverse("notification-list")).json()
    assert body["count"] == 2
    assert body["results"][0]["deliveries"][0]["channel"] == "EMAIL"
    assert api.get(reverse("notification-unread-count")).json() == {"unread": 2}
    assert client_for(stranger).get(reverse("notification-list")).json()["count"] == 0

    first = body["results"][0]["id"]
    client_for(stranger).post(reverse("notification-read", args=[first]))
    assert api.get(reverse("notification-unread-count")).json() == {"unread": 2}
    assert api.post(reverse("notification-read", args=[first])).json() == {"unread": 1}
    assert api.post(reverse("notification-read-all")).json() == {"unread": 0}
    assert api.get(reverse("notification-list"), {"read_at__isnull": "true"}).json()["count"] == 0


def test_preferences_endpoint(client_for, client_user, api_client):
    url = reverse("notification-preferences")
    assert client_for(client_user).get(url).json() == {"email_enabled": True}
    assert client_for(client_user).patch(url, {"email_enabled": False}, format="json").json() == {
        "email_enabled": False
    }
    assert Preference.objects.get(user=client_user).email_enabled is False
    assert api_client.get(url).status_code == 401
