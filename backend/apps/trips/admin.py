from django.contrib import admin

from .models import Trip, TripShipment, TripStatusEvent


class TripShipmentInline(admin.TabularInline):
    model = TripShipment
    raw_id_fields = ["shipment"]
    extra = 0


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ["number", "organization", "origin_city", "destination_city", "planned_departure_at", "status"]
    list_filter = ["status"]
    search_fields = ["number", "vehicle_number", "driver_name"]
    inlines = [TripShipmentInline]


@admin.register(TripStatusEvent)
class TripStatusEventAdmin(admin.ModelAdmin):
    list_display = ["trip", "from_status", "to_status", "user", "created_at"]
