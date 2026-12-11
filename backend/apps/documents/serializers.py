from django.conf import settings
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.storage import presigned_url
from apps.organizations.tenancy import get_membership
from apps.shipments.models import Shipment

from . import services
from .models import Document, DocumentPage, DocumentType, ExtractedField, OcrResult


def _name(user) -> str | None:
    return (user.full_name or user.email) if user else None


class ShipmentBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    internal_number = serializers.CharField()
    tracking_number = serializers.CharField()


class DocumentListSerializer(serializers.ModelSerializer):
    doc_type_label = serializers.CharField(source="get_doc_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    shipment = ShipmentBriefSerializer(read_only=True, allow_null=True)
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "original_name",
            "content_type",
            "size",
            "page_count",
            "doc_type",
            "doc_type_label",
            "doc_type_confidence",
            "status",
            "visible_to_client",
            "status_label",
            "error",
            "shipment",
            "uploaded_by_name",
            "created_at",
            "processed_at",
        ]

    def get_uploaded_by_name(self, document) -> str | None:
        return _name(document.uploaded_by)


class PageSerializer(serializers.ModelSerializer):
    preview_url = serializers.SerializerMethodField()

    class Meta:
        model = DocumentPage
        fields = ["number", "width", "height", "source", "preview_url"]

    def get_preview_url(self, page) -> str:
        return presigned_url(page.preview)


class FieldSerializer(serializers.ModelSerializer):
    bbox = serializers.ListField(child=serializers.FloatField(), allow_null=True)

    class Meta:
        model = ExtractedField
        fields = ["name", "value", "confidence", "page", "bbox", "evidence"]


class OcrSerializer(serializers.ModelSerializer):
    class Meta:
        model = OcrResult
        fields = ["engine", "engine_version", "mean_confidence", "duration_ms", "text"]


class DocumentSerializer(DocumentListSerializer):
    pages = PageSerializer(many=True, read_only=True)
    extracted_fields = FieldSerializer(source="fields", many=True, read_only=True)
    ocr = serializers.SerializerMethodField()
    duplicate_of = serializers.SerializerMethodField()
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta(DocumentListSerializer.Meta):
        fields = [
            *DocumentListSerializer.Meta.fields,
            "pages",
            "extracted_fields",
            "ocr",
            "duplicate_of",
            "confirmed_data",
            "review_comment",
            "reviewed_by_name",
            "reviewed_at",
        ]

    @extend_schema_field(OcrSerializer(allow_null=True))
    def get_ocr(self, document):
        ocr = getattr(document, "ocr", None)  # RelatedObjectDoesNotExist is an AttributeError
        return OcrSerializer(ocr).data if ocr else None

    def get_duplicate_of(self, document) -> int | None:
        duplicate = services.duplicate_of(document)
        return duplicate.pk if duplicate else None

    def get_reviewed_by_name(self, document) -> str | None:
        return _name(document.reviewed_by)


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    shipment = serializers.PrimaryKeyRelatedField(queryset=Shipment.objects.none(), required=False, allow_null=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is None:  # schema generation
            return
        organization = get_membership(request).organization
        self.fields["shipment"].queryset = Shipment.objects.filter(organization=organization)


class ConfirmSerializer(serializers.Serializer):
    doc_type = serializers.ChoiceField(choices=DocumentType.choices)
    action = serializers.ChoiceField(choices=[("create", "Создать груз"), ("attach", "Привязать к грузу")])
    shipment_id = serializers.IntegerField(required=False, allow_null=True)
    shipment = serializers.DictField(required=False, help_text="Поля груза, как в POST /shipments/")
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class VisibilitySerializer(serializers.Serializer):
    visible_to_client = serializers.BooleanField()


class RejectSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=500)


class FileLinkSerializer(serializers.Serializer):
    url = serializers.URLField()
    expires_in = serializers.IntegerField()

    @staticmethod
    def for_document(document) -> dict:
        ttl = settings.STORAGES["default"].get("OPTIONS", {}).get("querystring_expire", 300)
        return {"url": presigned_url(document.file.name), "expires_in": ttl}
