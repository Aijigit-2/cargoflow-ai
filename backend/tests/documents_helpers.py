"""Builders for test documents. These are TEST FIXTURES, not data for quality metrics."""

import io
from pathlib import Path

import pymupdf
from PIL import Image

from ml.types import PageText, TextLine

FONT = Path(__file__).resolve().parents[1] / "apps" / "core" / "fonts" / "DejaVuSans.ttf"

INVOICE_LINES = [
    "COMMERCIAL INVOICE",
    "Invoice No: YW-2026/118   Date: 05.12.2026",
    "Shipper: Yiwu Shoes Trading Co., Ltd",
    "Грузополучатель: Эрлан Асанов, Бишкек, +996 555 123 456",
    "Total packages: 12 CTNS",
    "Gross weight: 1 250,5 kg",
    "TOTAL AMOUNT USD 8 400.00",
]


def text_pdf(lines=INVOICE_LINES, pages=1, password=None) -> bytes:
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page()
        for index, line in enumerate(lines):
            page.insert_text((60, 80 + index * 22), line, fontsize=11, fontname="dejavu", fontfile=str(FONT))
    if password:
        return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
    return doc.tobytes()


def png(size=(400, 300)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="PNG")
    return buffer.getvalue()


def upload(data: bytes, name: str):
    file = io.BytesIO(data)
    file.name = name
    return file


class FakeEngine:
    """Stands in for PaddleOCR in tests (the real models are not available in CI)."""

    name, version = "fake-ocr", "test"

    def __init__(self, lines=INVOICE_LINES, confidence=0.9):
        self.lines, self.confidence, self.calls = lines, confidence, 0

    def recognize(self, image, page):
        self.calls += 1
        result = PageText(number=page, width=image.width, height=image.height, source=self.name)
        for index, text in enumerate(self.lines):
            bbox = (0.1, index * 0.05, 0.9, index * 0.05 + 0.04)
            result.lines.append(TextLine(text=text, confidence=self.confidence, bbox=bbox, page=page))
        return result
