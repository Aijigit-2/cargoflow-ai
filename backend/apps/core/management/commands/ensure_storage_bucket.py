from botocore.exceptions import ClientError
from django.core.management.base import BaseCommand, CommandError

from apps.core.storage import s3_client, s3_options


class Command(BaseCommand):
    help = "Create the private document bucket if it does not exist (idempotent)."

    def handle(self, *args, **options):
        opts = s3_options()
        if opts is None:
            self.stdout.write("Default storage is not S3; nothing to do.")
            return
        client = s3_client(opts)
        bucket = opts["bucket_name"]
        try:
            client.head_bucket(Bucket=bucket)
            self.stdout.write(f"Bucket '{bucket}' already exists.")
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") not in ("404", "NoSuchBucket", "NotFound"):
                raise CommandError(f"Cannot access bucket '{bucket}': {exc}") from exc
            client.create_bucket(Bucket=bucket)
            self.stdout.write(self.style.SUCCESS(f"Bucket '{bucket}' created."))
