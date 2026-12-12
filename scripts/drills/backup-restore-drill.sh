#!/usr/bin/env bash
# Drill: data loss (an operator deletes the delay reports and the users) and
# recovery from the latest backup, with before/after row counts.
#
#   scripts/drills/backup-restore-drill.sh [namespace] [web-url]
set -euo pipefail
cd "$(dirname "$0")/../.."
NS="${1:-busplus-dev}"
URL="${2:-http://127.0.0.1:30080/api}"
PY=python3; "$PY" -c "" 2>/dev/null || PY=python  # Windows: python3 may be a Store stub
ts() { date -u +%H:%M:%S; }
sql() { kubectl -n "$NS" exec busplus-db-0 -- psql -U busplus -d busplus -tAc "$1"; }
counts() { echo "users=$(sql 'select count(*) from users') lates=$(sql 'select count(*) from lates') stop_times=$(sql 'select count(*) from stop_times')"; }

echo "[$(ts)] generating some real data (users + delay reports)"
"$PY" scripts/load_test.py "$URL" --seconds 20 --workers 3 --report-ratio 0.5 | grep -E "requests|success"
before="$(counts)"
echo "[$(ts)] before backup:   $before"

echo "[$(ts)] taking a backup with the CronJob's own template"
job="drill-backup-$(date +%s)"
kubectl -n "$NS" create job "$job" --from=cronjob/busplus-backup >/dev/null
kubectl -n "$NS" wait --for=condition=complete "job/$job" --timeout=180s >/dev/null
kubectl -n "$NS" logs "job/$job"

echo "[$(ts)] DISASTER: deleting all delay reports and users"
sql "delete from lates; delete from users;" >/dev/null
echo "[$(ts)] after disaster:  $(counts)"
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL/login/json" -H 'content-type: application/json' -d '{"email":"x@example.com","password":"x"}')
echo "[$(ts)] logins now fail for everyone (HTTP $code)"

echo "[$(ts)] RESTORE from the newest dump"
scripts/k8s/restore.sh "$NS"
after="$(counts)"
echo "[$(ts)] after restore:   $after"

if [ "$before" = "$after" ]; then
  echo "[$(ts)] RESULT: row counts match the backup - recovery verified"
else
  echo "[$(ts)] RESULT: MISMATCH" && exit 1
fi
"$PY" scripts/smoke_test.py "$URL" | tail -1
