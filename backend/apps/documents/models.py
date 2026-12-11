import posixpath
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.organizations.models import OrganizationScopedModel


class DocumentType(models.TextChoices):
    INVOICE = "INVOICE", "Инвойс / счёт"
    PACKING_LIST = "PACKING_LIST", "Упаковочный лист"
    CMR = "CMR", "CMR / накладная"
    CUSTOMS_DECLARATION = "CUSTOMS_DECLARATION", "Таможенная декларация"
    OTHER = "OTHER", "Другое"


class DocumentStatus(models.TextChoices):
    QUEUED = "QUEUED", "В очереди"
    PROCESSING = "PROCESSING", "Распознаётся"
    NEEDS_REVIEW = "NEEDS_REVIEW", "Ждёт проверки"
    CONFIRMED = "CONFIRMED", "Подтверждён"
    REJECTED = "REJECTED", "Отклонён"
    FAILED = "FAILED", "Ошибка"


def original_path(instance, filename: str) -> str:
    # Random folder per document; the client's file name is never part of the key.
    return f"org-{instance.organization_id}/documents/{uuid.uuid4().hex}/original.{instance.extension}"


class Document(OrganizationScopedModel):
    """An uploaded cargo document. OCR only SUGGESTS data; a person confirms it (CLAUDE.md rule 10)."""

    file = models.FileField(upload_to=original_path, max_length=255)
    original_name = models.CharField(max_length=255, help_text="Только для отображения")
    content_type = models.CharField(max_length=64)
    extension = models.CharField(max_length=8)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    page_count = models.PositiveSmallIntegerField(null=True, blank=True)

    doc_type = models.CharField(max_length=24, choices=DocumentType.choices, default=DocumentType.OTHER)
    doc_type_confidence = models.FloatField(null=True, blank=True)
    doc_type_confirmed = models.BooleanField(default=False)

    status = models.CharField(max_length=16, choices=DocumentStatus.choices, default=DocumentStatus.QUEUED)
    error = models.CharField(max_length=500, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    processed_at = models.DateTimeField(null=True, blank=True)

    shipment = models.ForeignKey(
        "shipments.Shipment", on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    visible_to_client = models.BooleanField(default=False, help_text="Клиент груза видит файл в своём кабинете")
    confirmed_data = models.JSONField(default=dict, blank=True, help_text="Значения, подтверждённые человеком")
    review_comment = models.CharField(max_length=500, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "sha256"]),
        ]
        constraints = [models.CheckConstraint(condition=Q(size__gt=0), name="document_size_positive")]

    def __str__(self) -> str:
        return f"{self.original_name} ({self.get_status_display()})"

    @property
    def folder(self) -> str:
        return posixpath.dirname(self.file.name)


class DocumentPage(OrganizationScopedModel):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="pages")
    number = models.PositiveSmallIntegerField()
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    source = models.CharField(max_length=32, help_text="pdf-text или имя OCR-движка")
    preview = models.CharField(max_length=255, help_text="Ключ PNG-превью в приватном бакете")

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["document", "number"], name="uniq_document_page")]


class OcrResult(OrganizationScopedModel):
    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name="ocr")
    engine = models.CharField(max_length=32)
    engine_version = models.CharField(max_length=64)
    text = models.TextField(blank=True)
    lines = models.JSONField(default=list, help_text="[{text, confidence, bbox, page}]")
    mean_confidence = models.FloatField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField()


class ExtractedField(OrganizationScopedModel):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="fields")
    name = models.CharField(max_length=32)
    value = models.CharField(max_length=300)
    confidence = models.FloatField()
    page = models.PositiveSmallIntegerField(null=True, blank=True)
    bbox = models.JSONField(null=True, blank=True)
    evidence = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["document", "name"], name="uniq_document_field")]
