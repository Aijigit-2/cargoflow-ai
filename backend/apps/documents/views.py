import django_filters
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.organizations.models import Role
from apps.organizations.viewsets import OrganizationScopedMixin
from apps.shipments.models import Shipment
from apps.shipments.serializers import ShipmentSerializer

from . import services
from .models import Document, DocumentStatus, DocumentType
from .serializers import (
    ConfirmSerializer,
    DocumentListSerializer,
    DocumentSerializer,
    FileLinkSerializer,
    RejectSerializer,
    UploadSerializer,
    VisibilitySerializer,
)

MANAGEMENT = {Role.OWNER, Role.MANAGER}
DOCUMENT_ROLES = MANAGEMENT | {Role.DISPATCHER}  # invoices carry commercial values: not for WAREHOUSE


class DocumentFilter(django_filters.FilterSet):
    status = django_filters.MultipleChoiceFilter(choices=DocumentStatus.choices)
    doc_type = django_filters.MultipleChoiceFilter(choices=DocumentType.choices)

    class Meta:
        model = Document
        fields = ["status", "doc_type", "shipment"]


class DocumentViewSet(
    OrganizationScopedMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Cargo documents: upload → OCR in the background → human review → confirm (create/link shipment)."""

    queryset = Document.objects.select_related("shipment", "uploaded_by", "reviewed_by")
    # Uploads are multipart; actions send JSON.
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    serializer_class = DocumentSerializer
    required_roles = DOCUMENT_ROLES
    action_roles = {"confirm": MANAGEMENT, "reject": MANAGEMENT, "destroy": MANAGEMENT, "visibility": MANAGEMENT}
    filterset_class = DocumentFilter
    search_fields = ["original_name", "shipment__internal_number", "shipment__tracking_number"]
    ordering_fields = ["created_at", "status"]

    def get_queryset(self):
        queryset = super().get_queryset().order_by("-created_at", "-id")
        if self.action == "retrieve":
            queryset = queryset.select_related("ocr").prefetch_related("pages", "fields")
        return queryset

    def get_serializer_class(self):
        return DocumentListSerializer if self.action == "list" else super().get_serializer_class()

    def _detail(self, document, code=status.HTTP_200_OK):
        document = self.get_queryset().select_related("ocr").prefetch_related("pages", "fields").get(pk=document.pk)
        return Response(DocumentSerializer(document, context=self.get_serializer_context()).data, status=code)

    @extend_schema(request={"multipart/form-data": UploadSerializer}, responses={201: DocumentSerializer})
    def create(self, request):
        serializer = UploadSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        document = services.upload_document(
            organization=self.organization,
            user=request.user,
            upload=serializer.validated_data["file"],
            shipment=serializer.validated_data.get("shipment"),
        )
        return self._detail(document, status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        services.delete_document(instance, actor=self.request.user)

    @extend_schema(responses=FileLinkSerializer)
    @action(detail=True, methods=["get"])
    def file(self, request, pk=None):
        """Short-lived signed link to the original file."""
        return Response(FileLinkSerializer.for_document(self.get_object()))

    @extend_schema(request=None, responses=DocumentSerializer)
    @action(detail=True, methods=["post"])
    def reprocess(self, request, pk=None):
        return self._detail(services.reprocess(self.get_object()))

    @extend_schema(request=ConfirmSerializer, responses=DocumentSerializer)
    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        document = self.get_object()
        serializer = ConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        shipment_data = shipment = None
        if data["action"] == "create":
            shipment_serializer = ShipmentSerializer(
                data=data.get("shipment") or {}, context=self.get_serializer_context()
            )
            if not shipment_serializer.is_valid():
                raise ValidationError({"shipment": shipment_serializer.errors})
            shipment_data = shipment_serializer.validated_data
        else:
            if not data.get("shipment_id"):
                raise ValidationError({"shipment_id": "Выберите груз."})
            shipment = get_object_or_404(
                Shipment.objects.filter(organization=self.organization), pk=data["shipment_id"]
            )
        services.confirm_document(
            document=document,
            user=request.user,
            doc_type=data["doc_type"],
            shipment_data=shipment_data,
            shipment=shipment,
            comment=data["comment"],
        )
        return self._detail(document)

    @extend_schema(request=RejectSerializer, responses=DocumentSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        document = self.get_object()
        serializer = RejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.reject_document(document=document, user=request.user, comment=serializer.validated_data["comment"])
        return self._detail(document)

    @extend_schema(request=VisibilitySerializer, responses=DocumentSerializer)
    @action(detail=True, methods=["post"])
    def visibility(self, request, pk=None):
        """Show or hide the original file in the client portal of the linked shipment's customer."""
        document = self.get_object()
        serializer = VisibilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.set_client_visibility(document, serializer.validated_data["visible_to_client"], actor=request.user)
        return self._detail(document)
