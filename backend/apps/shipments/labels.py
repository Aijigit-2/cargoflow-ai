"""Printable 100×150 mm cargo labels (one per package or piece) with QR + Code128."""

from decimal import Decimal
from io import BytesIO

from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from apps.core.pdf import FONT, FONT_BOLD, draw_code128, draw_qr, register_fonts

from .models import Shipment

WIDTH, HEIGHT = 100 * mm, 150 * mm


def _kg(value) -> str:
    return f"{Decimal(value).normalize():f} кг"


def label_entries(shipment: Shipment) -> list[tuple[str, int, int, str]]:
    """(code, index, total, weight text) for every label of the shipment."""
    packages = list(shipment.packages.all())
    if packages:
        total = len(packages)
        return [(p.label, i, total, _kg(p.weight_kg)) for i, p in enumerate(packages, 1)]
    total = shipment.pieces
    weight = f"{_kg(shipment.weight_kg)} (весь груз)"
    return [
        (f"{shipment.tracking_number}-{i}" if total > 1 else shipment.tracking_number, i, total, weight)
        for i in range(1, total + 1)
    ]


def _text(canvas, x, y, text, size=10, bold=False, max_width=None):
    font = FONT_BOLD if bold else FONT
    if max_width:
        while size > 6 and canvas.stringWidth(text, font, size) > max_width:
            size -= 0.5
    canvas.setFont(font, size)
    canvas.drawString(x, y, text)


def render_labels(shipment: Shipment) -> bytes:
    register_fonts()
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=(WIDTH, HEIGHT))
    canvas.setTitle(f"Этикетки {shipment.internal_number}")
    margin, inner = 6 * mm, WIDTH - 12 * mm
    for code, index, total, weight in label_entries(shipment):
        y = HEIGHT - margin - 5 * mm
        _text(canvas, margin, y, shipment.organization.name, 10, bold=True, max_width=inner)
        y -= 9 * mm
        _text(canvas, margin, y, f"{shipment.origin_city} → {shipment.destination_city}", 16, True, inner)
        y -= 6 * mm
        _text(
            canvas,
            margin,
            y,
            f"{shipment.get_origin_country_display()} → {shipment.get_destination_country_display()}",
            9,
        )

        qr_size = 42 * mm
        draw_qr(canvas, code, (WIDTH - qr_size) / 2, y - qr_size - 3 * mm, qr_size)
        y -= qr_size + 9 * mm
        _text(canvas, margin, y, code, 15, bold=True, max_width=inner)
        y -= 7 * mm
        _text(canvas, margin, y, f"Место {index} из {total} · {weight}", 11, max_width=inner)
        y -= 7 * mm
        _text(canvas, margin, y, f"Получатель: {shipment.recipient_name}", 10, max_width=inner)
        y -= 5 * mm
        _text(canvas, margin, y, f"Тел.: {shipment.recipient_phone}", 10, max_width=inner)
        y -= 5 * mm
        _text(
            canvas,
            margin,
            y,
            f"Груз № {shipment.internal_number} · {shipment.get_cargo_type_display()}",
            9,
            max_width=inner,
        )

        draw_code128(canvas, code, margin, margin + 4 * mm, inner, 14 * mm)
        _text(canvas, margin, margin, code, 7)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()
