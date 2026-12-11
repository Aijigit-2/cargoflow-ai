"""Upload validation for documents: real content checks, never the extension or client content type."""

import hashlib

from django.conf import settings
from rest_framework.exceptions import ValidationError

from apps.core.uploads import validate_image
from ml import pdf

PDF_MAGIC = b"%PDF-"


def validate_document(upload) -> dict:
    """Returns {content_type, extension, page_count, sha256, data}."""
    limit = settings.MAX_DOCUMENT_SIZE_MB * 1024 * 1024
    if upload.size == 0:
        raise ValidationError({"file": "Файл пустой."}, code="empty_file")
    if upload.size > limit:
        raise ValidationError({"file": f"Файл больше {settings.MAX_DOCUMENT_SIZE_MB} МБ."}, code="file_too_large")
    upload.seek(0)
    data = upload.read()
    upload.seek(0)
    sha256 = hashlib.sha256(data).hexdigest()
    if data.startswith(PDF_MAGIC):
        try:
            document = pdf.open_pdf(data, settings.MAX_DOCUMENT_PAGES)
        except pdf.PdfError as exc:
            raise ValidationError({"file": str(exc)}, code="invalid_pdf") from None
        return {"content_type": "application/pdf", "extension": "pdf", "page_count": document.page_count,
                "sha256": sha256, "data": data}  # fmt: skip
    try:
        content_type, extension = validate_image(upload, max_size_mb=settings.MAX_DOCUMENT_SIZE_MB)
    except ValidationError as exc:
        if getattr(exc, "get_codes", None) and "invalid_image" in str(exc.get_codes()):
            raise ValidationError({"file": "Допустимы PDF, JPG, PNG и WEBP."}, code="unsupported_format") from None
        raise
    return {"content_type": content_type, "extension": extension, "page_count": 1, "sha256": sha256, "data": data}


def safe_display_name(name: str) -> str:
    """Original file name for display only: no path parts, no control characters."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[:255] or "document"
