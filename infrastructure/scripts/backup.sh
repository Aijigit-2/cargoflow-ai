#!/usr/bin/env bash
# Nightly backup of the production stack: PostgreSQL dump + private files (S3 volume).
# Run from the repository root on the VPS, e.g. from cron:
#   15 3 * * * cd /opt/cargoflow && ./infrastructure/scripts/backup.sh >> /var/log/cargoflow-backup.log 2>&1
# Settings (environment): BACKUP_DIR (default ./backups), BACKUP_KEEP_DAYS (default 14).
# Copy BACKUP_DIR off the server (rsync / rclone to another host) — a backup on the same disk is not a backup.
set -euo pipefail

COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env.prod)
PROJECT=cargoflow-prod
BACKUP_DIR=${BACKUP_DIR:-./backups}
KEEP_DAYS=${BACKUP_KEEP_DAYS:-14}
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
TARGET="$BACKUP_DIR/$STAMP"

mkdir -p "$TARGET"
echo "[$(date -u +%FT%TZ)] backup to $TARGET"

# 1. Database: custom format (compressed, restorable table by table). Runs inside the db container.
"${COMPOSE[@]}" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$TARGET/db.dump"
test -s "$TARGET/db.dump"

# 2. Files: archive of the storage volume, read-only mount, while the stack keeps running.
docker run --rm -v "${PROJECT}_s3data:/data:ro" -v "$(realpath "$TARGET"):/backup" alpine:3.20 \
  tar -czf /backup/files.tar.gz -C /data .

( cd "$TARGET" && sha256sum db.dump files.tar.gz > SHA256SUMS )
echo "[$(date -u +%FT%TZ)] done: $(du -sh "$TARGET" | cut -f1)"

# 3. Retention: remove only our own timestamped folders older than KEEP_DAYS.
find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '20*Z' -mtime +"$KEEP_DAYS" -print -exec rm -r -- {} +
