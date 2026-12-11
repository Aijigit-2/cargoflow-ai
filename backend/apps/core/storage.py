"""Helpers for the private S3-compatible bucket configured in settings.STORAGES['default']."""

import boto3
from botocore.config import Config
from django.conf import settings


def s3_options() -> dict | None:
    """Return S3 options if default storage is S3, else None (e.g. in-memory storage in tests)."""
    default = settings.STORAGES["default"]
    if not default["BACKEND"].endswith("S3Storage"):
        return None
    return default["OPTIONS"]


def s3_client(options: dict):
    return boto3.client(
        "s3",
        endpoint_url=options.get("endpoint_url"),
        aws_access_key_id=options.get("access_key"),
        aws_secret_access_key=options.get("secret_key"),
        region_name=options.get("region_name"),
        config=Config(connect_timeout=2, read_timeout=3, retries={"max_attempts": 1}),
    )
