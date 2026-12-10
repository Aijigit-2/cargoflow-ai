from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.documents.models import Document
from apps.organizations.models import Invitation, Membership
from apps.organizations.services import invitation_url
from apps.shipments.models import Shipment

from . import services


class TimelineEntrySerializer(serializers.Serializer):
    status = serializers.CharField()
    status_label = serializers.CharField()
    at = serializers.DateTimeField()


class PublicTrackingSerializer(serializers.ModelSerializer):
    """What anyone with the link sees: route and status only. No names, phones, prices, notes or documents."""

    status_label = serializers.CharField(source="get_status_display")
    company_name = serializers.CharField(source="organization.name")
    origin_country_label = serializers.CharField(source="get_origin_country_display")
    destination_country_label = serializers.CharField(source="get_destination_country_display")
    timeline = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = [
            "tracking_number",
            "status",
            "status_label",
            "status_changed_at",
            "company_name",
            "origin_country",
            "origin_country_label",
            "origin_city",
            "destination_country",
            "destination_country_label",
            "destination_city",
            "pieces",
            "planned_delivery_date",
            "timeline",
        ]

    @extend_schema_field(TimelineEntrySerializer(many=True))
    def get_timeline(self, shipment):
        return TimelineEntrySerializer(services.timeline(shipment), many=True).data


class TrackingLinkSerializer(serializers.Serializer):
    enabled = serializers.BooleanField(help_text="Публичное отслеживание включено в компании")
    url = serializers.URLField(allow_null=True)
    created_at = serializers.DateTimeField(allow_null=True)

    @staticmethod
    def build(shipment, link) -> dict:
        return {
            "enabled": shipment.organization.public_tracking_enabled,
            "url": services.tracking_url(link) if link else None,
            "created_at": link.created_at if link else None,
        }


class PortalShipmentListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Shipment
        fields = [
            "tracking_number",
            "description",
            "status",
            "status_label",
            "status_changed_at",
            "origin_country",
            "origin_city",
            "destination_country",
            "destination_city",
            "pieces",
            "weight_kg",
            "planned_delivery_date",
            "created_at",
        ]


class PortalDocumentSerializer(serializers.ModelSerializer):
    doc_type_label = serializers.CharField(source="get_doc_type_display", read_only=True)

    class Meta:
        model = Document
        fields = ["id", "original_name", "doc_type", "doc_type_label", "content_type", "size", "created_at"]


class PortalShipmentSerializer(PortalShipmentListSerializer):
    """The client's own shipment: its parties and price, but never internal notes, staff or warehouse details."""

    timeline = serializers.SerializerMethodField()
    documents = serializers.SerializerMethodField()

    class Meta(PortalShipmentListSerializer.Meta):
        fields = [
            *PortalShipmentListSerializer.Meta.fields,
            "cargo_type",
            "sender_name",
            "recipient_name",
            "recipient_phone",
            "recipient_address",
            "volume_m3",
            "price",
            "currency",
            "timeline",
            "documents",
        ]

    @extend_schema_field(TimelineEntrySerializer(many=True))
    def get_timeline(self, shipment):
        return TimelineEntrySerializer(services.timeline(shipment), many=True).data

    @extend_schema_field(PortalDocumentSerializer(many=True))
    def get_documents(self, shipment):
        documents = shipment.documents.filter(visible_to_client=True).order_by("created_at", "id")
        return PortalDocumentSerializer(documents, many=True).data


class PortalMeSerializer(serializers.Serializer):
    organization_name = serializers.CharField(source="organization.name")
    organization_slug = serializers.CharField(source="organization.slug")
    customer_name = serializers.CharField(source="customer.__str__")
    public_tracking_enabled = serializers.BooleanField(source="organization.public_tracking_enabled")


class ClientMemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email")
    full_name = serializers.CharField(source="user.full_name")

    class Meta:
        model = Membership
        fields = ["id", "email", "full_name", "is_active", "created_at"]


class ClientInvitationSerializer(serializers.ModelSerializer):
    invite_url = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = ["id", "email", "invite_url", "expires_at"]

    def get_invite_url(self, invitation) -> str:
        return invitation_url(invitation)


class PortalAccessSerializer(serializers.Serializer):
    members = ClientMemberSerializer(many=True)
    invitations = ClientInvitationSerializer(many=True)


class ClientInviteSerializer(serializers.Serializer):
    email = serializers.EmailField()
