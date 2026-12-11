from django.contrib import admin

from .models import TrackingToken


@admin.register(TrackingToken)
class TrackingTokenAdmin(admin.ModelAdmin):
    list_display = ["shipment", "organization", "is_active", "created_at", "revoked_at"]
    list_filter = ["is_active"]
    readonly_fields = ["token"]
