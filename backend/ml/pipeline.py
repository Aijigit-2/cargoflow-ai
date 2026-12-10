"""Turn an uploaded file into text lines + page previews. No Django here."""

from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO

from PIL import Image

from . import pdf
from .engine import OcrEngine
from .types import ExtractionResult

PREVIEW_MAX_SIDE = 1600


@dataclass
class PipelineOutput:
    result: ExtractionResult
    previews: list[bytes]  # PNG per page, for the review screen


def _preview(image: Image.Image) -> bytes:
    image = image.copy()
    image.thumbnail((PREVIEW_MAX_SIDE, PREVIEW_MAX_SIDE))
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def process(
    data: bytes,
    content_type: str,
    *,
    engine_factory: Callable[[], OcrEngine],
    max_pages: int = 10,
    dpi: int = 200,
) -> PipelineOutput:
    """PDF pages with a text layer are read directly (exact, fast); scans and photos go through OCR.

    The engine is created only if some page needs OCR, so digital PDFs work without OCR models.
    """
    pages, previews, engines = [], [], set()
    engine: OcrEngine | None = None

    def ocr(image: Image.Image, number: int):
        nonlocal engine
        engine = engine or engine_factory()
        engines.add(f"{engine.name}|{engine.version}")
        return engine.recognize(image, number)

    if content_type == "application/pdf":
        document = pdf.open_pdf(data, max_pages)
        for index, page in enumerate(document, start=1):
            image = pdf.render(page, dpi)
            page_text = pdf.text_layer(page, index)
            if not pdf.has_text_layer(page_text):
                page_text = ocr(image, index)
            pages.append(page_text)
            previews.append(_preview(image))
    else:
        with Image.open(BytesIO(data)) as raw:
            image = raw.convert("RGB")
        pages.append(ocr(image, 1))
        previews.append(_preview(image))

    if engines:
        name, version = sorted(engines)[0].split("|", 1)
    else:
        name, version = "pdf-text", f"pymupdf {pdf.pymupdf.VersionBind}"
    return PipelineOutput(ExtractionResult(pages=pages, engine=name, engine_version=version), previews)
