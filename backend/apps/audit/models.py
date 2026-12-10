"""Append-only log of security- and money-relevant actions. Shipment status history lives in StatusEvent."""

from django.conf import settings
from django.db import models

from apps.organizations.models import OrganizationScopedModel


class Action(models.TextChoices):
    MEMBER_CHANGED = "member.changed", "Изменён сотрудник"
    INVITATION_CREATED = "invitation.created", "Отправлено приглашение"
    INVITATION_REVOKED = "invitation.revoked", "Отозвано приглашение"
    INVITATION_ACCEPTED = "invitation.accepted", "Принято приглашение"
    CLIENT_ACCESS_REVOKED = "client_access.revoked", "Закрыт доступ клиента"
    SHIPMENT_DELETED = "shipment.deleted", "Удалён груз"
    TRIP_CANCELLED = "trip.cancelled", "Отменён рейс"
    DOCUMENT_CONFIRMED = "document.confirmed", "Подтверждён документ"
    DOCUMENT_REJECTED = "document.rejected", "Отклонён документ"
    DOCUMENT_DELETED = "document.deleted", "Удалён документ"
    DOCUMENT_SHARED = "document.visibility", "Изменена видимость документа клиенту"
    TRACKING_LINK_CREATED = "tracking_link.created", "Создана ссылка отслеживания"
    TRACKING_LINK_REVOKED = "tracking_link.revoked", "Отозвана ссылка отслеживания"
    SETTINGS_CHANGED = "organization.changed", "Изменены настройки компании"
    DATA_EXPORTED = "data.exported", "Выгрузка данных"
    PLAN_REQUESTED = "billing.requested", "Запрошен тариф"
    SUBSCRIPTION_ACTIVATED = "billing.activated", "Записана оплата"
    INVOICE_CANCELLED = "billing.invoice_cancelled", "Аннулирован счёт"


class AuditLog(OrganizationScopedModel):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    actor_email = models.CharField(max_length=254, blank=True, help_text="Сохраняется, даже если пользователя удалят")
    action = models.CharField(max_length=40, choices=Action.choices)
    target_type = models.CharField(max_length=40, blank=True)
    target_id = models.CharField(max_length=40, blank=True)
    target_label = models.CharField(max_length=200, blank=True)
    data = models.JSONField(default=dict, blank=True)
    request_id = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["organization", "action"]),
        ]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.target_label}"
