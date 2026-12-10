"""Document lifecycle. OCR results are suggestions: only confirm_document() creates or links a shipment."""

import logging
import time
from dataclasses import asdict

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import Action, record
from apps.billing import services as billing
from apps.shipments.services import create_shipment
from ml import pipeline
from ml.classify import classify
from ml.engine import OcrUnavailable, default_engine
from ml.extract import extract_fields
from ml.pdf import PdfError

from .models import Document, DocumentPage, DocumentStatus, ExtractedField, OcrResult
from .validation import safe_display_name, validate_document

logger = logging.getLogger(__name__)
S = DocumentStatus
STALE_SECONDS = 15 * 60  # a worker that died mid-task leaves PROCESSING; allow a retry after this


def _enqueue(document: Document) -> None:
    from .tasks import process_document_task

    transaction.on_commit(lambda: process_document_task.delay(document.pk))


@transaction.atomic
def upload_document(*, organization, user, upload, shipment=None) -> Document:
    if shipment is not None and shipment.organization_id != organization.id:
        raise ValidationError({"shipment": "Груз не найден."})
    billing.require_feature(organization, "has_ocr")
    info = validate_document(upload)
    document = Document(
        organization=organization,
        original_name=safe_display_name(upload.name),
        content_type=info["content_type"],
        extension=info["extension"],
        size=upload.size,
        sha256=info["sha256"],
        page_count=info["page_count"],
        shipment=shipment,
        uploaded_by=user,
    )
    document.file.save("original", ContentFile(info["data"]), save=False)
    document.save()
    _enqueue(document)
    return document


def duplicate_of(document: Document) -> Document | None:
    return (
        Document.objects.filter(organization_id=document.organization_id, sha256=document.sha256)
        .exclude(pk=document.pk)
        .order_by("created_at")
        .first()
    )


def _claim(document_id: int) -> Document | None:
    """Move QUEUED → PROCESSING exactly once, so a re-delivered task does nothing (idempotent)."""
    with transaction.atomic():
        document = Document.objects.select_for_update().filter(pk=document_id).first()
        if document is None or document.status != S.QUEUED:
            return None
        document.status = S.PROCESSING
        document.attempts += 1
        document.error = ""
        document.save(update_fields=["status", "attempts", "error", "updated_at"])
        return document


def _fail(document: Document, message: str) -> None:
    document.status = S.FAILED
    document.error = message[:500]
    document.processed_at = timezone.now()
    document.save(update_fields=["status", "error", "processed_at", "updated_at"])


def process_document(document_id: int, engine_factory=None) -> Document | None:
    """Run text extraction + classification + field extraction. Never touches shipments."""
    document = _claim(document_id)
    if document is None:
        return None
    engine_factory = engine_factory or (lambda: default_engine(settings.OCR_LANG))
    started = time.monotonic()
    try:
        with default_storage.open(document.file.name, "rb") as stored:
            data = stored.read()
        output = pipeline.process(
            data,
            document.content_type,
            engine_factory=engine_factory,
            max_pages=settings.MAX_DOCUMENT_PAGES,
            dpi=settings.OCR_DPI,
        )
    except (PdfError, OcrUnavailable) as exc:
        _fail(document, str(exc))
        return document
    except Exception:
        logger.exception("Document processing failed", extra={"document_id": document_id})
        _fail(document, "Не удалось обработать документ. Попробуйте ещё раз или загрузите файл лучшего качества.")
        return document
    try:
        _save_results(document, output, duration_ms=int((time.monotonic() - started) * 1000))
    except Exception:
        logger.exception("Saving OCR results failed", extra={"document_id": document_id})
        document.refresh_from_db()
        _fail(document, "Не удалось сохранить результат распознавания. Попробуйте ещё раз.")
    return document


@transaction.atomic
def _save_results(document: Document, output: pipeline.PipelineOutput, duration_ms: int) -> None:
    result = output.result
    document.pages.all().delete()
    for page, png in zip(result.pages, output.previews, strict=True):
        key = default_storage.save(f"{document.folder}/page-{page.number}.png", ContentFile(png))
        DocumentPage.objects.create(
            organization_id=document.organization_id,
            document=document,
            number=page.number,
            width=page.width,
            height=page.height,
            source=page.source,
            preview=key,
        )
    OcrResult.objects.update_or_create(
        document=document,
        defaults={
            "organization_id": document.organization_id,
            "engine": result.engine,
            "engine_version": result.engine_version,
            "text": result.text,
            "lines": [asdict(line) for line in result.lines],
            "mean_confidence": result.mean_confidence,
            "duration_ms": duration_ms,
        },
    )
    document.fields.all().delete()
    ExtractedField.objects.bulk_create(
        ExtractedField(
            organization_id=document.organization_id,
            document=document,
            name=f.name,
            value=f.value,
            confidence=f.confidence,
            page=f.page,
            bbox=list(f.bbox) if f.bbox else None,
            evidence=f.evidence[:500],
        )
        for f in extract_fields(result.lines)
    )
    if not document.doc_type_confirmed:
        classification = classify(result.text)
        document.doc_type = classification.doc_type
        document.doc_type_confidence = classification.confidence
    document.page_count = len(result.pages)
    document.status = S.NEEDS_REVIEW if result.lines else S.FAILED
    document.error = "" if result.lines else "Текст не найден. Проверьте, что фото чёткое и документ целиком в кадре."
    document.processed_at = timezone.now()
    document.save()


@transaction.atomic
def reprocess(document: Document) -> Document:
    billing.require_feature(document.organization, "has_ocr")
    document = Document.objects.select_for_update().get(pk=document.pk)
    stale = document.status == S.PROCESSING and (timezone.now() - document.updated_at).total_seconds() > STALE_SECONDS
    if document.status not in (S.FAILED, S.NEEDS_REVIEW) and not stale:
        raise ValidationError(
            {"detail": "Повторно распознать можно только документ с ошибкой или на проверке."}, code="cannot_reprocess"
        )
    document.status = S.QUEUED
    document.save(update_fields=["status", "updated_at"])
    _enqueue(document)
    return document


def _lock_for_review(document: Document) -> Document:
    document = Document.objects.select_for_update().get(pk=document.pk)
    if document.status != S.NEEDS_REVIEW:
        raise ValidationError(
            {"detail": f"Документ в статусе «{document.get_status_display()}» — проверка недоступна."},
            code="not_reviewable",
        )
    return document


@transaction.atomic
def confirm_document(*, document, user, doc_type, shipment_data=None, shipment=None, comment="") -> Document:
    """A person confirms the document: either creates a new shipment from reviewed data or links an existing one."""
    document = _lock_for_review(document)
    if (shipment_data is None) == (shipment is None):
        raise ValidationError({"detail": "Создайте новый груз или выберите существующий."}, code="choose_action")
    if shipment is not None and shipment.organization_id != document.organization_id:
        raise ValidationError({"shipment": "Груз не найден."})
    if shipment_data is not None:
        shipment = create_shipment(organization=document.organization, user=user, **shipment_data)
        confirmed = {
            k: (str(v.pk) if hasattr(v, "pk") else str(v)) for k, v in shipment_data.items() if v not in (None, "")
        }
    else:
        confirmed = {}
    document.doc_type = doc_type
    document.doc_type_confirmed = True
    document.shipment = shipment
    document.confirmed_data = confirmed
    document.status = S.CONFIRMED
    document.review_comment = comment.strip()
    document.reviewed_by = user
    document.reviewed_at = timezone.now()
    document.save()
    record(
        document.organization,
        user,
        Action.DOCUMENT_CONFIRMED,
        document,
        label=document.original_name,
        shipment=shipment.internal_number,
        created_shipment=shipment_data is not None,
    )
    return document


@transaction.atomic
def reject_document(*, document, user, comment) -> Document:
    document = _lock_for_review(document)
    if not comment.strip():
        raise ValidationError({"comment": "Укажите причину."}, code="comment_required")
    document.status = S.REJECTED
    document.review_comment = comment.strip()
    document.reviewed_by = user
    document.reviewed_at = timezone.now()
    document.save()
    record(
        document.organization,
        user,
        Action.DOCUMENT_REJECTED,
        document,
        label=document.original_name,
        comment=document.review_comment,
    )
    return document


def set_client_visibility(document: Document, visible: bool, actor=None) -> Document:
    """Share the original file with the shipment's client (portal). Off by default: documents carry prices."""
    if visible and document.shipment_id is None:
        raise ValidationError({"detail": "Сначала привяжите документ к грузу."}, code="document_without_shipment")
    document.visible_to_client = visible
    document.save(update_fields=["visible_to_client", "updated_at"])
    record(
        document.organization,
        actor,
        Action.DOCUMENT_SHARED,
        document,
        label=document.original_name,
        visible_to_client=visible,
    )
    return document


def delete_document(document: Document, actor=None) -> None:
    if document.status in (S.CONFIRMED, S.PROCESSING):
        raise ValidationError(
            {"detail": "Подтверждённый или обрабатываемый документ удалить нельзя."}, code="document_locked"
        )
    keys = [document.file.name, *document.pages.values_list("preview", flat=True)]
    record(document.organization, actor, Action.DOCUMENT_DELETED, document, label=document.original_name)
    document.delete()
    for key in keys:
        transaction.on_commit(lambda k=key: default_storage.delete(k))
