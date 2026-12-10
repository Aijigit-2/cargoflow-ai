from django.db import models

from apps.organizations.models import Country, OrganizationScopedModel


class Customer(OrganizationScopedModel):
    """A client of the forwarding company (person or business that sends or receives cargo)."""

    name = models.CharField(max_length=200, help_text="Contact person or client name")
    company_name = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    country = models.CharField(max_length=2, choices=Country.choices, blank=True)
    city = models.CharField(max_length=100, blank=True)
    address = models.CharField(max_length=300, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["organization", "name"]),
            models.Index(fields=["organization", "phone"]),
        ]

    def __str__(self) -> str:
        return self.company_name or self.name
