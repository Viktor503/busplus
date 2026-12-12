#!/usr/bin/env bash
# docker compose: dump the database to ./backups/ (git-ignored).
#   scripts/backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p backups
file="backups/busplus-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$file"
echo "backup written: $file ($(du -h "$file" | cut -f1))"
