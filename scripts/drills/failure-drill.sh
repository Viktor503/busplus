#!/usr/bin/env bash
# Drill: (1) an API pod dies under load, (2) the database pod dies.
# Shows self-healing, what users see, and that the API recovers by itself.
#
#   scripts/drills/failure-drill.sh [namespace] [web-url]
set -euo pipefail
cd "$(dirname "$0")/../.."
NS="${1:-busplus-prod}"
URL="${2:-http://127.0.0.1:30081/api}"
PY=python3; "$PY" -c "" 2>/dev/null || PY=python  # Windows: python3 may be a Store stub
ts() { date -u +%H:%M:%S; }

echo "=== 1. API pod killed under load ($NS, $(kubectl -n "$NS" get deploy busplus-api -o jsonpath='{.spec.replicas}') replicas) ==="
"$PY" scripts/load_test.py "$URL" --seconds 60 --workers 4 > /tmp/podkill-load.txt &
load=$!
sleep 15
victim="$(kubectl -n "$NS" get pods -l app.kubernetes.io/name=busplus-api -o jsonpath='{.items[0].metadata.name}')"
echo "[$(ts)] deleting pod $victim (no grace period, like a node crash)"
kubectl -n "$NS" delete pod "$victim" --grace-period=0 --force 2>/dev/null
sleep 20
echo "[$(ts)] pods 20 s later:"
kubectl -n "$NS" get pods -l app.kubernetes.io/name=busplus-api | awk '{print $1, $2, $3, $5}'
wait "$load"
cat /tmp/podkill-load.txt

echo
echo "=== 2. database pod killed ==="
"$PY" scripts/load_test.py "$URL" --seconds 90 --workers 2 > /tmp/dbkill-load.txt &
load=$!
sleep 10
echo "[$(ts)] deleting busplus-db-0"
kubectl -n "$NS" delete pod busplus-db-0 --wait=false
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  sleep 5
  ready=$(curl -s -o /dev/null -w '%{http_code}' "$URL/readyz")
  echo "[$(ts)] /readyz=$ready  db pod: $(kubectl -n "$NS" get pod busplus-db-0 -o jsonpath='{.status.phase}' 2>/dev/null || echo gone)"
  [ "$ready" = "200" ] && [ "$i" -gt 2 ] && break
done
wait "$load"
cat /tmp/dbkill-load.txt
echo "[$(ts)] API restarts during the DB outage (liveness does not depend on the DB):"
kubectl -n "$NS" get pods -l app.kubernetes.io/name=busplus-api -o custom-columns=POD:.metadata.name,RESTARTS:.status.containerStatuses[0].restartCount
"$PY" scripts/smoke_test.py "$URL" | tail -1
