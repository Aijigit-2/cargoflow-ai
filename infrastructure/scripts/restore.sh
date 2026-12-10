#!/usr/bin/env bash
# Restore a backup made by backup.sh. THIS OVERWRITES the current database and files.
# Usage: ./infrastructure/scripts/restore.sh backups/20261210T031500Z --i-understand-this-overwrites-data
# Test restores on a separate server or a copy first (docs/deployment.md, "Проверка бэкапа").
set -euo pipefail

SOURCE=${1:?"backup folder, e.g. backups/20261210T031500Z"}
if [[ "${2:-}" != "--i-understand-this-overwrites-data" ]]; then
  echo "Refusing: pass --i-understand-this-overwrites-data as the second argument." >&2
  exit 1
fi
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env.prod)
PROJECT=cargoflow-prod

( cd "$SOURCE" && sha256sum -c SHA256SUMS )

echo "Stopping the application (database and storage stay up)…"
"${COMPOSE[@]}" stop nginx backend celery-worker
"${COMPOSE[@]}" stop ocr-worker 2>/dev/null || true

echo "Restoring the database…"
"${COMPOSE[@]}" exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' \
  < "$SOURCE/db.dump"

echo "Restoring files…"
"${COMPOSE[@]}" stop storage
docker run --rm -v "${PROJECT}_s3data:/data" -v "$(realpath "$SOURCE"):/backup:ro" alpine:3.20 \
  sh -c 'find /data -mindepth 1 -delete && tar -xzf /backup/files.tar.gz -C /data'

"${COMPOSE[@]}" up -d
echo "Done. Check: curl https://\$DOMAIN/api/v1/health/"
