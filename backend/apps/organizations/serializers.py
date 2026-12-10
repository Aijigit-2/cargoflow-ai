from rest_framework import serializers

from .models import STAFF_ROLE_CHOICES, Invitation, Membership, Organization
from .services import invitation_url


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "country",
            "default_currency",
            "public_tracking_enabled",
            "is_demo",
            "created_at",
        ]
        read_only_fields = ["id", "slug", "is_demo", "created_at"]


class MemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "email", "full_name", "phone", "role", "is_active", "created_at"]
        read_only_fields = ["id", "email", "full_name", "phone", "created_at"]


class InvitationSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(choices=STAFF_ROLE_CHOICES)
    invite_url = serializers.SerializerMethodField()
    invited_by_email = serializers.EmailField(source="invited_by.email", read_only=True, default=None)

    class Meta:
        model = Invitation
        fields = ["id", "email", "role", "invite_url", "invited_by_email", "expires_at", "accepted_at", "revoked_at"]
        read_only_fields = ["id", "invite_url", "invited_by_email", "expires_at", "accepted_at", "revoked_at"]

    def get_invite_url(self, invitation) -> str | None:
        if invitation.accepted_at or invitation.revoked_at:
            return None
        return invitation_url(invitation)
