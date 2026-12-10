"""Demo company for presentations (manage.py seed_demo). Everything is created through the same services as the API,
so the demo shows real behaviour. All names are fictional; the company is flagged is_demo=True and its users have
addresses in the reserved .test domain, so no e-mail can ever reach a real person.
"""

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pymupdf
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.utils import timezone

from apps.customers.models import Customer
from apps.documents import services as documents
from apps.notifications.models import Preference
from apps.organizations.models import Membership, Organization, Role
from apps.organizations.services import create_organization_with_owner
from apps.shipments.models import Shipment, StatusEvent
from apps.shipments.services import change_status, create_shipment
from apps.tracking.services import get_or_create_link
from apps.trips import services as trips
from apps.warehouse.models import WarehouseLocation
from apps.warehouse.services import receive_shipment

User = get_user_model()
DEMO_NAME = "CargoFlow Demo"
DOMAIN = "cargoflow-demo.test"
FONT = Path(__file__).resolve().parent / "fonts" / "DejaVuSans.ttf"

USERS = [
    ("owner", Role.OWNER, "Айбек Демо (владелец)"),
    ("manager", Role.MANAGER, "Нурия Демо (менеджер)"),
    ("warehouse", Role.WAREHOUSE, "Талант Демо (склад)"),
    ("dispatcher", Role.DISPATCHER, "Мирлан Демо (диспетчер)"),
]

CUSTOMERS = [
    ("Айгерим Т.", "Демо Текстиль", "+996 555 100 001", "Ош"),
    ("Эрлан К.", "Демо Электроника", "+996 555 100 002", "Бишкек"),
    ("Данияр С.", "Демо Стройматериалы", "+7 701 100 0003", "Алматы"),
    ("Гульнара А.", "", "+998 90 100 0004", "Ташкент"),
    ("Бакыт Ж.", "Демо Обувь", "+996 555 100 005", "Бишкек"),
]

# (customer index, description, destination country, city, weight kg, price, currency, target state, days ago)
SHIPMENTS = [
    (0, "Ткань, 6 рулонов", "KG", "Ош", "180", "9000", "KGS", "CREATED", 0),
    (1, "Телефоны и аксессуары, 4 коробки", "KG", "Бишкек", "42.5", "350", "USD", "IN_WAREHOUSE", 2),
    (4, "Обувь, 12 мешков", "KG", "Бишкек", "310", "15500", "KGS", "READY", 3),
    (2, "Сантехника, паллет", "KZ", "Алматы", "640", "1200", "USD", "IN_TRANSIT", 6),
    (1, "Ноутбуки, 2 коробки", "KG", "Бишкек", "18", "220", "USD", "IN_TRANSIT", 6),
    (3, "Детская одежда, 8 мешков", "UZ", "Ташкент", "205", "2400000", "UZS", "IN_TRANSIT", 7),
    (0, "Пряжа, 10 коробок", "KG", "Ош", "150", "7500", "KGS", "OUT_FOR_DELIVERY", 12),
    (4, "Кроссовки, 20 коробок", "KG", "Бишкек", "260", "13000", "KGS", "DELIVERED", 15),
    (2, "Плитка, 2 паллета", "KZ", "Алматы", "1100", "260000", "KZT", "DELIVERED", 18),
    (1, "Планшеты, 3 коробки", "KG", "Бишкек", "25", "280", "USD", "EXCEPTION", 4),
    (0, "Фурнитура, 5 коробок", "KG", "Бишкек", "60", "3000", "KGS", "ASSIGNED", 1),
]

INVOICE_LINES = [
    "COMMERCIAL INVOICE (DEMO)",
    "Invoice No: DEMO-2026/001   Date: 05.12.2026",
    "Shipper: Demo Trading Co., Ltd, Yiwu",
    "Грузополучатель: Эрлан К., Бишкек, +996 555 100 002",
    "Total packages: 12 CTNS",
    "Gross weight: 1 250,5 kg",
    "TOTAL AMOUNT USD 8 400.00",
]


@dataclass
class DemoResult:
    organization: Organization
    logins: list[tuple[str, str]] = field(default_factory=list)
    tracking_url: str = ""


def find_demo() -> Organization | None:
    return Organization.objects.filter(is_demo=True, name=DEMO_NAME).first()


def delete_demo(organization: Organization) -> None:
    """Removes the demo company and its users. Refuses anything that is not flagged as demo."""
    if not organization.is_demo:
        raise ValueError("Refusing to delete a company that is not a demo company")
    user_ids = list(Membership.objects.filter(organization=organization).values_list("user_id", flat=True))
    with transaction.atomic():
        # PROTECT relations (customers/shipments/trip items) are removed in dependency order.
        from apps.trips.models import Trip, TripShipment

        TripShipment.objects.filter(trip__organization=organization).delete()
        Trip.objects.filter(organization=organization).delete()
        Shipment.objects.filter(organization=organization).delete()
        organization.delete()
        User.objects.filter(pk__in=user_ids, email__endswith=f"@{DOMAIN}").delete()


def _user(key: str, name: str, password: str):
    user = User.objects.create_user(email=f"{key}@{DOMAIN}", password=password, full_name=name)
    Preference.objects.create(user=user, email_enabled=False)  # .test addresses: keep the mail log clean
    return user


def _invoice_pdf() -> SimpleUploadedFile:
    doc = pymupdf.open()
    page = doc.new_page()
    for index, line in enumerate(INVOICE_LINES):
        page.insert_text((60, 80 + index * 22), line, fontsize=11, fontname="dejavu", fontfile=str(FONT))
    return SimpleUploadedFile("demo-invoice.pdf", doc.tobytes(), content_type="application/pdf")


def _advance(shipment, user, statuses, role=Role.MANAGER, **kw):
    for status in statuses:
        change_status(shipment=shipment, to_status=status, user=user, role=role, **kw)
    shipment.refresh_from_db()


def _spread_history(shipment: Shipment, days_ago: int) -> None:
    """Demo history should span days, not seconds, so the Dashboard and analytics have something to show."""
    events = list(shipment.status_events.order_by("created_at", "id"))
    start = timezone.now() - timedelta(days=days_ago, hours=3)
    step = (timezone.now() - start) / (len(events) + 1)
    for index, event in enumerate(events):
        StatusEvent.objects.filter(pk=event.pk).update(created_at=start + step * index)
    Shipment.objects.filter(pk=shipment.pk).update(created_at=start, status_changed_at=start + step * (len(events) - 1))


def build_demo(password: str) -> DemoResult:
    users = {key: _user(key, name, password) for key, _, name in USERS}
    with transaction.atomic():
        organization = create_organization_with_owner(owner=users["owner"], name=DEMO_NAME, country="KG")
        organization.is_demo = True
        organization.save(update_fields=["is_demo", "updated_at"])
        for key, role, _ in USERS[1:]:
            Membership.objects.create(user=users[key], organization=organization, role=role)
        locations = [
            WarehouseLocation.objects.create(organization=organization, code=f"A-0{i}", name=f"Стеллаж A, ячейка {i}")
            for i in range(1, 5)
        ]
        customers = [
            Customer.objects.create(organization=organization, name=n, company_name=c, phone=p, city=city, country="KG")
            for n, c, p, city in CUSTOMERS
        ]
        client = _user("client", "Айгерим Т. (клиент)", password)
        Membership.objects.create(user=client, organization=organization, role=Role.CLIENT, customer=customers[0])

    manager, warehouse, dispatcher = users["manager"], users["warehouse"], users["dispatcher"]
    created: list[tuple[Shipment, str, int]] = []
    for index, (ci, description, country, city, weight, price, currency, target, days) in enumerate(SHIPMENTS):
        shipment = create_shipment(
            organization=organization,
            user=manager,
            customer=customers[ci],
            description=description,
            sender_name="Demo Trading Co., Yiwu",
            recipient_name=customers[ci].name,
            recipient_phone=customers[ci].phone,
            origin_country="CN",
            origin_city="Иу",
            destination_country=country,
            destination_city=city,
            weight_kg=Decimal(weight),
            price=Decimal(price),
            currency=currency,
            planned_delivery_date=(timezone.localdate() + timedelta(days=10 - days)),
        )
        if target != "CREATED":
            receive_shipment(
                shipment=shipment,
                user=warehouse,
                role=Role.WAREHOUSE,
                location=locations[index % 4],
                weight_kg=Decimal(weight),
                dims=(Decimal("120"), Decimal("80"), Decimal("60")),
            )
            shipment.refresh_from_db()
        if target not in ("CREATED", "IN_WAREHOUSE", "EXCEPTION"):
            _advance(shipment, manager, ["READY_FOR_DISPATCH"])
        if target == "EXCEPTION":
            _advance(shipment, warehouse, ["EXCEPTION"], role=Role.WAREHOUSE, comment="Порвана коробка при приёмке")
        created.append((shipment, target, days))

    def trip(to_country, to_city, days_ahead, items):
        new = trips.create_trip(
            organization=organization,
            user=dispatcher,
            origin_country="KG",
            origin_city="Бишкек",
            destination_country=to_country,
            destination_city=to_city,
            carrier_name="Демо Транс",
            vehicle_number="01KG000DEMO",
            driver_name="Водитель Демо",
            planned_departure_at=timezone.now() + timedelta(days=days_ahead),
        )
        trips.add_shipments(trip=new, shipment_ids=[s.pk for s in items], user=dispatcher)
        return new

    by_target = lambda name: [s for s, t, _ in created if t == name]  # noqa: E731
    in_transit = trip("KZ", "Алматы", -2, by_target("IN_TRANSIT"))
    trips.depart(trip=in_transit, user=dispatcher)
    finished = trip("KG", "Ош", -10, by_target("OUT_FOR_DELIVERY") + by_target("DELIVERED"))
    trips.depart(trip=finished, user=dispatcher)
    trips.arrive(trip=finished, user=dispatcher)
    for shipment in by_target("OUT_FOR_DELIVERY"):
        _advance(shipment, dispatcher, ["OUT_FOR_DELIVERY"], role=Role.DISPATCHER)
    for shipment in by_target("DELIVERED"):
        _advance(shipment, dispatcher, ["OUT_FOR_DELIVERY", "DELIVERED"], role=Role.DISPATCHER)
    trip("KG", "Бишкек", 2, by_target("ASSIGNED"))

    for shipment, _, days in created:
        _spread_history(shipment, days)

    # A document waiting for human review (text PDF: read without the OCR model).
    document = documents.upload_document(organization=organization, user=manager, upload=_invoice_pdf())
    documents.process_document(document.pk)

    link = get_or_create_link(shipment=by_target("IN_TRANSIT")[0], user=manager)
    from apps.tracking.services import tracking_url

    logins = [(u.email, label) for (key, _, label), u in zip(USERS, users.values(), strict=True)]
    logins.append((client.email, "Кабинет клиента"))
    return DemoResult(organization=organization, logins=logins, tracking_url=tracking_url(link))
