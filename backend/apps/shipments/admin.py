from django.contrib import admin

from .models import Package, Shipment, StatusEvent


class PackageInline(admin.TabularInline):
    model = Package
    extra = 0
    readonly_fields = ["volume_m3"]


class StatusEventInline(admin.TabularInline):
    model = StatusEvent
    extra = 0
    can_delete = False
    readonly_fields = ["from_status", "to_status", "user", "comment", "created_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ["tracking_number", "internal_number", "organization", "customer", "status", "created_at"]
    list_filter = ["status", "organization"]
    search_fields = ["tracking_number", "internal_number", "recipient_name"]
    readonly_fields = ["tracking_number", "internal_number", "volume_m3", "status", "status_changed_at"]
    inlines = [PackageInline, StatusEventInline]
