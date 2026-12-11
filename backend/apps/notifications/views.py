"""Notification center. Every user — staff or client — sees only notifications addressed to them."""

from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import services
from .models import Notification, Preference
from .serializers import NotificationSerializer, PreferenceSerializer, UnreadCountSerializer


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = {"read_at": ["isnull"], "event": ["exact"]}
    ordering_fields = ["created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return (
            Notification.objects.filter(recipient=self.request.user)
            .select_related("organization")
            .prefetch_related("deliveries")
            .order_by("-created_at", "-id")
        )

    @extend_schema(responses=UnreadCountSerializer)
    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        return Response({"unread": self.get_queryset().filter(read_at__isnull=True).count()})

    @extend_schema(request=None, responses=UnreadCountSerializer)
    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        services.mark_read(self.get_queryset().filter(pk=pk))
        return self.unread_count(request)

    @extend_schema(request=None, responses=UnreadCountSerializer)
    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        services.mark_read(self.get_queryset())
        return self.unread_count(request)

    @extend_schema(methods=["get"], responses=PreferenceSerializer)
    @extend_schema(methods=["patch"], request=PreferenceSerializer, responses=PreferenceSerializer)
    @action(detail=False, methods=["get", "patch"])
    def preferences(self, request):
        pref, _ = Preference.objects.get_or_create(user=request.user)
        if request.method == "PATCH":
            serializer = PreferenceSerializer(pref, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
        return Response(PreferenceSerializer(pref).data)
