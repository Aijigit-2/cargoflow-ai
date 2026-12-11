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


def presigned_url(name: str, ttl_seconds: int | None = None) -> str:
    """Short-lived URL to a private object.

    For S3 the URL is signed for S3_PUBLIC_ENDPOINT_URL (the host the browser can reach), so it works
    even when the API talks to S3 through an internal Docker hostname. Other storages fall back to url().
    """
    from django.core.files.storage import default_storage

    options = s3_options()
    if options is None:
        return default_storage.url(name)
    public = {**options, "endpoint_url": settings.S3_PUBLIC_ENDPOINT_URL or options.get("endpoint_url")}
    return s3_client(public).generate_presigned_url(
        "get_object",
        Params={"Bucket": options["bucket_name"], "Key": name},
        ExpiresIn=ttl_seconds or options.get("querystring_expire", 300),
    )
