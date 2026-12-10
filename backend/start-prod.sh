#!/bin/sh
# Production entrypoint of the API container: schema, bucket and static files first, then Gunicorn.
set -e
python manage.py migrate --noinput
python manage.py ensure_storage_bucket
python manage.py collectstatic --noinput --verbosity 0
exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers "${GUNICORN_WORKERS:-3}" \
  --timeout 60 \
  --access-logfile - \
  --forwarded-allow-ips "*"
