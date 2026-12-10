from django.contrib import admin

from .models import Document, ExtractedField


class FieldInline(admin.TabularInline):
    model = ExtractedField
    extra = 0
    readonly_fields = ["name", "value", "confidence", "page", "evidence"]


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["original_name", "organization", "doc_type", "status", "created_at"]
    list_filter = ["status", "doc_type"]
    search_fields = ["original_name", "sha256"]
    raw_id_fields = ["shipment"]
    inlines = [FieldInline]
