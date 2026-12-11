"""Record a received payment from the command line (same rules as the admin form)."""

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from apps.billing import services
from apps.billing.models import Plan
from apps.organizations.models import Organization


class Command(BaseCommand):
    help = "Activate a company's plan after its payment was received: activate_subscription <slug> <plan> --ref ..."

    def add_arguments(self, parser):
        parser.add_argument("organization", help="slug компании")
        parser.add_argument("plan", help="код тарифа: starter / business / pro")
        parser.add_argument("--months", type=int, default=1)
        parser.add_argument("--ref", required=True, help="номер платежа / перевода")
        parser.add_argument("--amount", type=Decimal, default=None, help="по умолчанию цена × месяцы")

    def handle(self, *args, **opts):
        try:
            organization = Organization.objects.get(slug=opts["organization"])
            plan = Plan.objects.get(code=opts["plan"])
        except (Organization.DoesNotExist, Plan.DoesNotExist) as exc:
            raise CommandError(str(exc)) from exc
        try:
            invoice = services.activate(
                organization=organization,
                plan=plan,
                months=opts["months"],
                payment_reference=opts["ref"],
                amount=opts["amount"],
            )
        except ValidationError as exc:
            raise CommandError(str(exc.detail)) from exc
        self.stdout.write(
            f"{invoice.number}: {plan.name} до {invoice.period_end:%d.%m.%Y} ({invoice.amount} {invoice.currency})"
        )
