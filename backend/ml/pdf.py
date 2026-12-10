"""PDF handling with PyMuPDF: validation, text layer, page rendering."""

from io import BytesIO

import pymupdf
from PIL import Image

from .types import PageText, TextLine

MIN_TEXT_LAYER_CHARS = 20  # fewer characters on a page → it is a scan, use OCR


class PdfError(ValueError):
    pass


def open_pdf(data: bytes, max_pages: int) -> pymupdf.Document:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - PyMuPDF raises several unrelated types for broken files
        raise PdfError("PDF повреждён или не читается.") from exc
    if doc.needs_pass or doc.is_encrypted:
        raise PdfError("PDF защищён паролем.")
    if doc.page_count == 0:
        raise PdfError("В PDF нет страниц.")
    if doc.page_count > max_pages:
        raise PdfError(f"Слишком много страниц: {doc.page_count} (максимум {max_pages}).")
    return doc


def text_layer(page: pymupdf.Page, number: int) -> PageText:
    width, height = page.rect.width, page.rect.height
    result = PageText(number=number, width=round(width), height=round(height), source="pdf-text")
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = " ".join(span["text"] for span in line["spans"]).strip()
            if not text:
                continue
            x0, y0, x1, y1 = line["bbox"]
            bbox = (x0 / width, y0 / height, x1 / width, y1 / height)
            result.lines.append(TextLine(text=text, confidence=1.0, bbox=_clip(bbox), page=number))
    return result


def has_text_layer(page_text: PageText) -> bool:
    return sum(len(line.text) for line in page_text.lines) >= MIN_TEXT_LAYER_CHARS


def render(page: pymupdf.Page, dpi: int) -> Image.Image:
    pixmap = page.get_pixmap(dpi=dpi, alpha=False)
    return Image.open(BytesIO(pixmap.tobytes("png"))).convert("RGB")


def _clip(bbox):
    return tuple(min(1.0, max(0.0, round(v, 4))) for v in bbox)
