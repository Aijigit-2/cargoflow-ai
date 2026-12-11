"""Public tracking links: a random, unguessable token per shipment that the company can revoke."""

import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.organizations.models import OrganizationScopedModel


def generate_tracking_token() -> str:
    return secrets.token_urlsafe(24)  # 192 bits: brute force is not feasible, throttling is a second layer


class TrackingToken(OrganizationScopedModel):
    shipment = models.ForeignKey("shipments.Shipment", on_delete=models.CASCADE, related_name="tracking_tokens")
    token = models.CharField(max_length=64, unique=True, default=generate_tracking_token, editable=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["shipment"], condition=Q(is_active=True), name="uniq_active_tracking_link"),
        ]

    def __str__(self) -> str:
        return f"Tracking link for {self.shipment_id} ({'active' if self.is_active else 'revoked'})"
