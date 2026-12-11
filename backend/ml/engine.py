"""OCR engines. PaddleOCR is loaded lazily and only once per worker process."""

from functools import cache
from typing import Protocol

import numpy as np
from PIL import Image

from .types import PageText, TextLine


class OcrEngine(Protocol):
    name: str
    version: str

    def recognize(self, image: Image.Image, page: int) -> PageText: ...


class OcrUnavailable(RuntimeError):
    """The OCR engine or its models cannot be loaded (not installed, no network for the first model download)."""


class PaddleOcrEngine:
    name = "paddleocr"

    def __init__(self, lang: str = "ru"):
        try:
            import paddleocr
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise OcrUnavailable(f"PaddleOCR не запускается ({exc}). OCR работает только в образе ocr-worker.") from exc
        self.version = f"paddleocr {paddleocr.__version__}"
        try:
            # Document orientation/unwarping models are off: scans of forms are usually upright,
            # and every extra model costs seconds per page on CPU.
            self._ocr = PaddleOCR(
                lang=lang,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
        except Exception as exc:  # noqa: BLE001 - model download / init errors come in many types
            raise OcrUnavailable(f"Не удалось загрузить модели PaddleOCR: {exc}") from exc

    def recognize(self, image: Image.Image, page: int) -> PageText:
        bgr = np.asarray(image.convert("RGB"))[:, :, ::-1]
        width, height = image.size
        result = PageText(number=page, width=width, height=height, source=self.name)
        for res in self._ocr.predict(bgr):
            texts, scores, boxes = res["rec_texts"], res["rec_scores"], res["rec_boxes"]
            for text, score, box in zip(texts, scores, boxes, strict=False):
                text = str(text).strip()
                if not text:
                    continue
                x0, y0, x1, y1 = (float(v) for v in box)
                bbox = (x0 / width, y0 / height, x1 / width, y1 / height)
                result.lines.append(TextLine(text=text, confidence=round(float(score), 4), bbox=_clip(bbox), page=page))
        result.lines.sort(key=lambda line: (round(line.bbox[1], 2), line.bbox[0]))
        return result


def _clip(bbox):
    return tuple(min(1.0, max(0.0, round(v, 4))) for v in bbox)


@cache
def default_engine(lang: str) -> OcrEngine:
    return PaddleOcrEngine(lang=lang)
