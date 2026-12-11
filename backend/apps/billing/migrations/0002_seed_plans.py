"""Initial tariffs from the product brief. Prices and limits are hypotheses to validate with customers."""

from decimal import Decimal

from django.db import migrations

PLANS = [
    # code, name, price, staff, shipments/month, ocr, analytics, portal, order
    ("starter", "Starter", Decimal("2990.00"), 3, 300, False, False, False, 1),
    ("business", "Business", Decimal("5990.00"), 10, 1500, True, True, True, 2),
    ("pro", "Pro", Decimal("9990.00"), 30, 6000, True, True, True, 3),
]


def seed(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    for code, name, price, staff, shipments, ocr, analytics, portal, order in PLANS:
        Plan.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "price_month": price,
                "currency": "KGS",
                "max_staff": staff,
                "max_shipments_month": shipments,
                "has_ocr": ocr,
                "has_analytics": analytics,
                "has_client_portal": portal,
                "sort_order": order,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
