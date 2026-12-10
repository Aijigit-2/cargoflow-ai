from rest_framework import serializers

from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    shipments_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "company_name",
            "phone",
            "email",
            "country",
            "city",
            "address",
            "notes",
            "is_active",
            "shipments_count",
            "created_at",
        ]
        read_only_fields = ["id", "shipments_count", "created_at"]

    def validate_phone(self, value: str) -> str:
        cleaned = value.strip()
        digits = sum(ch.isdigit() for ch in cleaned)
        if digits < 7 or any(ch not in "+0123456789 ()-" for ch in cleaned):
            raise serializers.ValidationError("Введите телефон, например +996 555 123 456.")
        return cleaned
