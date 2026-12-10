"""Platform admin: tariffs, subscriptions and manual activation after a payment is received."""

from django import forms
from django.contrib import admin, messages
from django.shortcuts import redirect, render
from django.urls import path, reverse
from rest_framework.exceptions import ValidationError

from . import services
from .models import Invoice, InvoiceStatus, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "price_month", "currency", "max_staff", "max_shipments_month", "is_public"]
    list_editable = ["is_public"]


class ActivationForm(forms.Form):
    plan = forms.ModelChoiceField(queryset=Plan.objects.all(), label="Тариф")
    months = forms.IntegerField(min_value=1, max_value=services.MAX_MONTHS, initial=1, label="Месяцев")
    payment_reference = forms.CharField(max_length=200, label="Номер платежа / перевода")
    amount = forms.DecimalField(
        max_digits=12, decimal_places=2, required=False, min_value=0, label="Сумма (пусто = цена × месяцы)"
    )


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = [
        "organization",
        "plan",
        "status",
        "effective_state",
        "trial_ends_at",
        "current_period_end",
        "requested_plan",
    ]
    list_filter = ["status", "plan", "requested_plan"]
    search_fields = ["organization__name", "organization__slug"]
    readonly_fields = ["organization", "status", "trial_ends_at", "current_period_end", "requested_at"]
    fields = ["organization", "plan", "status", "trial_ends_at", "current_period_end", "requested_plan", "requested_at"]

    @admin.display(description="Фактически")
    def effective_state(self, obj):
        return services.state(obj).state

    def has_add_permission(self, request):
        return False  # created automatically with the company

    def get_urls(self):
        extra = [path("<int:pk>/activate/", self.admin_site.admin_view(self.activate_view), name="billing_activate")]
        return extra + super().get_urls()

    def activate_view(self, request, pk):
        subscription = self.get_object(request, str(pk))
        if subscription is None or not self.has_change_permission(request, subscription):
            return redirect("admin:billing_subscription_changelist")
        initial = {"plan": subscription.requested_plan or subscription.plan}
        form = ActivationForm(request.POST or None, initial=initial)
        if request.method == "POST" and form.is_valid():
            try:
                invoice = services.activate(
                    organization=subscription.organization, user=request.user, **form.cleaned_data
                )
            except ValidationError as exc:
                form.add_error(None, str(exc.detail))
            else:
                messages.success(request, f"Оплата записана: счёт {invoice.number}, до {invoice.period_end:%d.%m.%Y}.")
                return redirect(reverse("admin:billing_subscription_change", args=[pk]))
        context = {
            **self.admin_site.each_context(request),
            "form": form,
            "subscription": subscription,
            "title": "Активировать после оплаты",
            "opts": self.model._meta,
        }
        return render(request, "admin/billing/activate.html", context)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = {**(extra_context or {}), "activate_url": reverse("admin:billing_activate", args=[object_id])}
        return super().change_view(request, object_id, form_url, extra_context)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ["number", "organization", "plan", "amount", "currency", "period_start", "period_end", "status"]
    list_filter = ["status", "plan"]
    search_fields = ["number", "organization__name", "payment_reference"]
    readonly_fields = [f.name for f in Invoice._meta.fields]
    actions = ["cancel_invoices"]

    def has_add_permission(self, request):
        return False  # invoices come only from activation

    def has_delete_permission(self, request, obj=None):
        return False  # billing history is never deleted, only cancelled

    @admin.action(description="Аннулировать (ошибочно записанная оплата)")
    def cancel_invoices(self, request, queryset):
        for invoice in queryset.filter(status=InvoiceStatus.PAID):
            services.cancel_invoice(invoice, actor=request.user)
        messages.success(request, "Готово.")
