"""Dependency checks used by the health endpoint."""

import time

import redis
from django.conf import settings
from django.db import connection

from .storage import s3_client, s3_options


def check_database() -> dict:
    started = time.perf_counter()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return {"status": "ok", "latency_ms": round((time.perf_counter() - started) * 1000, 1)}
    except Exception as exc:  # noqa: BLE001 - report any failure as unhealthy
        return {"status": "error", "error": exc.__class__.__name__}


def check_redis() -> dict:
    started = time.perf_counter()
    try:
        client = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1)
        client.ping()
        return {"status": "ok", "latency_ms": round((time.perf_counter() - started) * 1000, 1)}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": exc.__class__.__name__}


def check_storage() -> dict:
    options = s3_options()
    if options is None:
        return {"status": "ok", "backend": "local"}
    started = time.perf_counter()
    try:
        s3_client(options).head_bucket(Bucket=options["bucket_name"])
        return {"status": "ok", "latency_ms": round((time.perf_counter() - started) * 1000, 1)}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": exc.__class__.__name__}
