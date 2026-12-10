"""SaaS plans, the subscription of each company and its billing history. Payments are recorded manually."""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.organizations.models import Currency, Organization, OrganizationScopedModel


class Plan(models.Model):
    """A tariff. Prices and limits are business hypotheses (see docs/roadmap.md), edited in the admin."""

    code = models.SlugField(max_length=32, unique=True)
    name = models.CharField(max_length=100)
    price_month = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.KGS)
    max_staff = models.PositiveIntegerField(help_text="Сотрудников (без клиентов)")
    max_shipments_month = models.PositiveIntegerField(help_text="Новых грузов в календарный месяц")
    has_ocr = models.BooleanField(default=False)
    has_analytics = models.BooleanField(default=False)
    has_client_portal = models.BooleanField(default=False)
    is_public = models.BooleanField(default=True, help_text="Показывать в списке тарифов")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "price_month"]
        constraints = [models.CheckConstraint(condition=Q(price_month__gte=0), name="plan_price_non_negative")]

    def __str__(self) -> str:
        return self.name


class SubscriptionStatus(models.TextChoices):
    TRIAL = "TRIAL", "Пробный период"
    ACTIVE = "ACTIVE", "Активна"
    CANCELLED = "CANCELLED", "Отменена"


class Subscription(models.Model):
    """Stored state. The effective state (expired, grace period) is computed in services.state()."""

    organization = models.OneToOneField(Organization, on_delete=models.CASCADE, related_name="subscription")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=16, choices=SubscriptionStatus.choices, default=SubscriptionStatus.TRIAL)
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    requested_plan = models.ForeignKey(Plan, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    requested_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(status="TRIAL") | Q(trial_ends_at__isnull=False), name="trial_has_end"),
            models.CheckConstraint(
                condition=~Q(status="ACTIVE") | Q(current_period_end__isnull=False), name="active_has_period_end"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization} — {self.plan} ({self.get_status_display()})"


class InvoiceStatus(models.TextChoices):
    PAID = "PAID", "Оплачен"
    CANCELLED = "CANCELLED", "Аннулирован"


class Invoice(OrganizationScopedModel):
    """One paid period of the subscription (billing history). Created by manual activation."""

    number = models.CharField(max_length=32, unique=True)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="+")
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, choices=Currency.choices)
    status = models.CharField(max_length=16, choices=InvoiceStatus.choices, default=InvoiceStatus.PAID)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=200, help_text="Номер платёжки / перевода")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-period_start", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=0), name="invoice_amount_non_negative"),
            models.CheckConstraint(condition=Q(period_end__gt=models.F("period_start")), name="invoice_period_valid"),
        ]

    def __str__(self) -> str:
        return self.number
