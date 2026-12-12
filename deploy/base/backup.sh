#!/bin/sh
# pg_dump to the backups volume, keeping the newest $KEEP dumps.
# Used by the nightly CronJob and by the Argo CD PreSync hook (backup before
# every deployment). On the very first sync there is no database yet: that is
# not an error, there is simply nothing to back up.
set -eu
KEEP="${KEEP:-7}"
REASON="${REASON:-scheduled}"
export PGPASSWORD="$POSTGRES_PASSWORD"

if ! pg_isready -h busplus-db -U busplus -d busplus -t 5 >/dev/null 2>&1; then
  echo "database not reachable (first install?) - nothing to back up"
  exit 0
fi

file="/backups/busplus-$(date -u +%Y%m%dT%H%M%SZ)-${REASON}.dump"
pg_dump -h busplus-db -U busplus -d busplus --format=custom --file="$file.partial"
mv "$file.partial" "$file"
echo "backup written: $file ($(du -h "$file" | cut -f1))"

ls -1t /backups/busplus-*.dump | tail -n +"$((KEEP + 1))" | xargs -r rm -v
