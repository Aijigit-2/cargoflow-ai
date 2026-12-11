"""Create the demo company for presentations. Never mixes with real companies (is_demo=True, *.test e-mails)."""

import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.core import demo


class Command(BaseCommand):
    help = "Create the demo company 'CargoFlow Demo' with users of every role, shipments in every stage, trips."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="delete the existing demo company first")
        parser.add_argument("--password", default=os.environ.get("DEMO_PASSWORD", ""), help="or env DEMO_PASSWORD")
        parser.add_argument(
            "--allow-production", action="store_true", help="run with DEBUG=False (a separate demo server only)"
        )

    def handle(self, *args, **opts):
        if not settings.DEBUG and not opts["allow_production"]:
            raise CommandError(
                "DEBUG=False: demo data is not created on production. Use --allow-production on a demo server."
            )
        password = opts["password"] or ("Demo-pass-2026" if settings.DEBUG else "")
        if len(password) < 10:
            raise CommandError("Set a password of at least 10 characters: --password or DEMO_PASSWORD.")
        existing = demo.find_demo()
        if existing and not opts["reset"]:
            raise CommandError(f"Demo company already exists ({existing.slug}). Use --reset to recreate it.")
        if existing:
            demo.delete_demo(existing)
            self.stdout.write("Old demo company deleted.")
        result = demo.build_demo(password)
        self.stdout.write(self.style.SUCCESS(f"Demo company: {result.organization.name} ({result.organization.slug})"))
        for email, label in result.logins:
            self.stdout.write(f"  {email:34} {label}")
        self.stdout.write(f"  password: {'(from --password / DEMO_PASSWORD)' if opts['password'] else password}")
        self.stdout.write(f"Public tracking link: {result.tracking_url}")
