from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.organizations.models import Country, Membership

User = get_user_model()


class MembershipBriefSerializer(serializers.ModelSerializer):
    organization_id = serializers.IntegerField(source="organization.id")
    organization_name = serializers.CharField(source="organization.name")
    organization_slug = serializers.CharField(source="organization.slug")

    class Meta:
        model = Membership
        fields = ["organization_id", "organization_name", "organization_slug", "role"]


class MeSerializer(serializers.ModelSerializer):
    memberships = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "memberships"]
        read_only_fields = ["id", "email", "memberships"]

    @extend_schema_field(MembershipBriefSerializer(many=True))
    def get_memberships(self, user):
        qs = user.memberships.select_related("organization").filter(is_active=True, organization__is_active=True)
        return MembershipBriefSerializer(qs, many=True).data


class RegisterSerializer(serializers.Serializer):
    organization_name = serializers.CharField(max_length=200, trim_whitespace=True)
    country = serializers.ChoiceField(choices=Country.choices)
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_email(self, value):
        return value.strip().lower()

    def validate(self, attrs):
        validate_password(attrs["password"], User(email=attrs["email"], full_name=attrs["full_name"]))
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class AccessTokenSerializer(serializers.Serializer):
    access = serializers.CharField()
    user = MeSerializer()


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "Неверный текущий пароль."})
        validate_password(attrs["new_password"], user)
        return attrs


class InvitationPublicSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.CharField()
    organization_name = serializers.CharField(source="organization.name")
    expires_at = serializers.DateTimeField()
    user_exists = serializers.BooleanField()


class AcceptInvitationSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, required=False)
