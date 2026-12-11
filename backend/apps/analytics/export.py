"""CSV export of shipments created in a period (opens in Excel: UTF-8 with BOM, `;` separator)."""

import csv
import io

from django.utils import timezone

from apps.shipments.models import Shipment

from .period import Period

COLUMNS = [
    ("Трек-номер", "tracking_number"),
    ("Номер", "internal_number"),
    ("Клиент", "customer"),
    ("Описание", "description"),
    ("Откуда", "origin_city"),
    ("Куда", "destination_city"),
    ("Вес, кг", "weight_kg"),
    ("Объём, м³", "volume_m3"),
    ("Мест", "pieces"),
    ("Статус", "status"),
    ("Создан", "created_at"),
    ("План доставки", "planned_delivery_date"),
    ("Стоимость перевозки", "price"),
    ("Валюта", "currency"),
]


def _cell(shipment: Shipment, field: str) -> str:
    if field == "customer":
        return str(shipment.customer)
    if field == "status":
        return shipment.get_status_display()
    if field == "created_at":
        return timezone.localtime(shipment.created_at).strftime("%d.%m.%Y %H:%M")
    value = getattr(shipment, field)
    if value is None:
        return ""
    if field == "planned_delivery_date":
        return value.strftime("%d.%m.%Y")
    return str(value).replace(".", ",") if field in {"weight_kg", "volume_m3", "price"} else str(value)


def shipments_csv(org, period: Period) -> str:
    buffer = io.StringIO()
    buffer.write("﻿")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow([title for title, _ in COLUMNS])
    shipments = (
        Shipment.objects.filter(organization=org, created_at__gte=period.start, created_at__lt=period.end)
        .select_related("customer")
        .order_by("created_at", "id")
    )
    for shipment in shipments.iterator(chunk_size=500):
        writer.writerow([_cell(shipment, field) for _, field in COLUMNS])
    return buffer.getvalue()
