from django.contrib import admin

from .models import ShipmentPhoto, WarehouseEvent, WarehouseLocation


@admin.register(WarehouseLocation)
class WarehouseLocationAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "organization", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["code", "name"]


@admin.register(WarehouseEvent)
class WarehouseEventAdmin(admin.ModelAdmin):
    list_display = ["shipment", "type", "location", "user", "created_at"]
    list_filter = ["type"]
    raw_id_fields = ["shipment"]


@admin.register(ShipmentPhoto)
class ShipmentPhotoAdmin(admin.ModelAdmin):
    list_display = ["shipment", "content_type", "size", "uploaded_by", "created_at"]
    raw_id_fields = ["shipment", "event"]
