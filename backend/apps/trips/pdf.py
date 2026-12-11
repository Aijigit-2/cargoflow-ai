"""Internal transport manifest (PDF). Not an official customs/transport document."""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.core.pdf import FONT, FONT_BOLD, local_time, register_fonts

from . import services
from .models import Trip

DISCLAIMER = "Внутренний документ компании. Не является официальным транспортным или таможенным документом."


def _fmt(value, places=3) -> str:
    return f"{value:.{places}f}" if value is not None else "—"


def render_manifest(trip: Trip) -> bytes:
    register_fonts()
    styles = {
        "title": ParagraphStyle("t", fontName=FONT_BOLD, fontSize=15, leading=19),
        "text": ParagraphStyle("p", fontName=FONT, fontSize=9, leading=12),
        "small": ParagraphStyle("s", fontName=FONT, fontSize=7.5, leading=9.5),
        "note": ParagraphStyle("n", fontName=FONT, fontSize=8, leading=10, textColor=colors.HexColor("#b45309")),
    }
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"Манифест {trip.number}",
        author=trip.organization.name,
    )
    vehicle = " / ".join(v for v in (trip.vehicle_number, trip.trailer_number) if v) or "—"
    driver = ", ".join(v for v in (trip.driver_name, trip.driver_phone) if v) or "—"
    story = [
        Paragraph(f"Внутренний транспортный манифест № {trip.number}", styles["title"]),
        Paragraph(DISCLAIMER, styles["note"]),
        Spacer(1, 4 * mm),
        Paragraph(
            f"<b>{trip.organization.name}</b> · Маршрут: {trip.origin_city} ({trip.origin_country}) → "
            f"{trip.destination_city} ({trip.destination_country})<br/>"
            f"Отправление: план {local_time(trip.planned_departure_at)}, факт {local_time(trip.departed_at)} · "
            f"Прибытие: план {local_time(trip.planned_arrival_at)}, факт {local_time(trip.arrived_at)}<br/>"
            f"Перевозчик: {trip.carrier_name or '—'} · Транспорт: {vehicle} · Водитель: {driver} · "
            f"Статус: {trip.get_status_display()}",
            styles["text"],
        ),
        Spacer(1, 4 * mm),
    ]

    header = [
        "№",
        "Груз",
        "Трек-номер",
        "Клиент",
        "Получатель",
        "Назначение",
        "Описание",
        "Мест",
        "Вес, кг",
        "Объём, м³",
    ]
    rows = [header]
    items = list(services.current_items(trip).order_by("shipment__destination_city", "shipment__internal_number"))
    weight = volume = pieces = 0
    for n, item in enumerate(items, 1):
        s = item.shipment
        weight += s.weight_kg
        volume += s.volume_m3 or 0
        pieces += s.pieces
        rows.append(
            [
                n,
                s.internal_number,
                s.tracking_number,
                Paragraph(str(s.customer), styles["small"]),
                Paragraph(f"{s.recipient_name}<br/>{s.recipient_phone}", styles["small"]),
                s.destination_city,
                Paragraph(s.description, styles["small"]),
                s.pieces,
                _fmt(s.weight_kg),
                _fmt(s.volume_m3),
            ]
        )
    rows.append(["", "Итого", f"грузов: {len(items)}", "", "", "", "", pieces, _fmt(weight), _fmt(volume)])
    table = Table(rows, colWidths=[w * mm for w in (9, 20, 30, 36, 40, 26, 54, 12, 22, 24)], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), FONT, 8),
                ("FONT", (0, 0), (-1, 0), FONT_BOLD, 8),
                ("FONT", (0, -1), (-1, -1), FONT_BOLD, 8),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#94a3b8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (7, 0), (-1, -1), "RIGHT"),
            ]
        )
    )
    story += [table, Spacer(1, 10 * mm)]
    signatures = Table(
        [
            [
                "Сдал (склад): ______________________",
                "Принял (водитель): ______________________",
                "Получил: ______________________",
            ]
        ],
        colWidths=[90 * mm] * 3,
    )
    signatures.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), FONT, 9)]))
    story.append(signatures)
    doc.build(story)
    return buffer.getvalue()
