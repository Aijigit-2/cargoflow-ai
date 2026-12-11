from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import health


class HealthView(APIView):
    """Liveness + readiness: checks PostgreSQL, Redis and object storage. Returns 503 if any dependency is down."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(
        responses=inline_serializer(
            "Health",
            fields={"status": serializers.CharField(), "checks": serializers.DictField()},
        )
    )
    def get(self, request):
        checks = {
            "database": health.check_database(),
            "redis": health.check_redis(),
            "storage": health.check_storage(),
        }
        healthy = all(c["status"] == "ok" for c in checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
