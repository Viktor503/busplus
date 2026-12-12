#!/usr/bin/env bash
# docker compose: restore a dump made by scripts/backup.sh.
#   scripts/restore.sh                        # newest file in ./backups
#   scripts/restore.sh backups/<file>.dump
set -euo pipefail
cd "$(dirname "$0")/.."
file="${1:-$(ls -1t backups/busplus-*.dump | head -1)}"
echo "restoring $file"
docker compose stop api
docker compose exec -T db sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' < "$file"
docker compose start api
echo "restore complete"
