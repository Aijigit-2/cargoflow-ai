"""Tenancy: organizations, memberships (roles) and invitations."""

import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel


class Country(models.TextChoices):
    KG = "KG", "Кыргызстан"
    KZ = "KZ", "Казахстан"
    UZ = "UZ", "Узбекистан"


class RouteCountry(models.TextChoices):
    """Countries that appear on routes (origin/destination). Wider than the countries we serve."""

    KG = "KG", "Кыргызстан"
    KZ = "KZ", "Казахстан"
    UZ = "UZ", "Узбекистан"
    TJ = "TJ", "Таджикистан"
    RU = "RU", "Россия"
    CN = "CN", "Китай"
    TR = "TR", "Турция"


class Currency(models.TextChoices):
    KGS = "KGS", "Сом"
    KZT = "KZT", "Тенге"
    UZS = "UZS", "Сум"
    USD = "USD", "Доллар США"
    CNY = "CNY", "Юань"


class Role(models.TextChoices):
    OWNER = "OWNER", "Владелец"
    MANAGER = "MANAGER", "Менеджер"
    WAREHOUSE = "WAREHOUSE", "Склад"
    DISPATCHER = "DISPATCHER", "Диспетчер"
    CLIENT = "CLIENT", "Клиент"


STAFF_ROLES = frozenset({Role.OWNER, Role.MANAGER, Role.WAREHOUSE, Role.DISPATCHER})
STAFF_ROLE_CHOICES = [choice for choice in Role.choices if choice[0] != Role.CLIENT]


class Organization(TimeStampedModel):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=64, unique=True)
    country = models.CharField(max_length=2, choices=Country.choices, default=Country.KG)
    default_currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.KGS)
    is_demo = models.BooleanField(default=False, help_text="Demo data only; never mixed with real companies.")
    public_tracking_enabled = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class OrganizationScopedModel(TimeStampedModel):
    """Base class for every business table: it always belongs to exactly one organization."""

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+", db_index=True)

    class Meta:
        abstract = True


class Membership(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=16, choices=Role.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "organization"], name="uniq_membership_user_org"),
        ]
        indexes = [models.Index(fields=["organization", "role"])]

    def __str__(self) -> str:
        return f"{self.user} @ {self.organization} ({self.role})"

    @property
    def is_staff_role(self) -> bool:
        return self.role in STAFF_ROLES


def _invitation_token() -> str:
    return secrets.token_urlsafe(32)


class Invitation(OrganizationScopedModel):
    email = models.EmailField()
    role = models.CharField(max_length=16, choices=Role.choices)
    token = models.CharField(max_length=64, unique=True, default=_invitation_token, editable=False)
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Only one open invitation per email per organization.
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=Q(accepted_at__isnull=True, revoked_at__isnull=True),
                name="uniq_open_invitation_per_email",
            ),
            models.CheckConstraint(condition=~Q(role="CLIENT"), name="invitation_role_not_client"),
        ]

    def __str__(self) -> str:
        return f"Invitation {self.email} → {self.organization}"


class Counter(models.Model):
    """Per-organization sequential numbers (e.g. shipment numbers). Use services.next_number()."""

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    key = models.CharField(max_length=32)
    value = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "key"], name="uniq_counter_org_key")]

    def __str__(self) -> str:
        return f"{self.key}={self.value}"
