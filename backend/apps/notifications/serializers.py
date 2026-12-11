from rest_framework import serializers

from .models import Delivery, Notification, Preference


class DeliverySerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Delivery
        fields = ["channel", "status", "status_label", "attempts", "sent_at"]


class NotificationSerializer(serializers.ModelSerializer):
    event_label = serializers.CharField(source="get_event_display", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    deliveries = DeliverySerializer(many=True, read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id",
            "event",
            "event_label",
            "title",
            "body",
            "link",
            "organization_name",
            "read_at",
            "created_at",
            "deliveries",
        ]


class UnreadCountSerializer(serializers.Serializer):
    unread = serializers.IntegerField()


class PreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Preference
        fields = ["email_enabled"]
