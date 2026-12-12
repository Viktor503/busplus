#!/usr/bin/env bash
# Drill: a release that crashes on start reaches prod; users must not notice,
# and the previous version must come back with one command.
#
#   scripts/drills/rollback-drill.sh [namespace] [web-url]
# Needs the kind cluster with busplus deployed (scripts/k8s/deploy-local.sh prod).
set -euo pipefail
cd "$(dirname "$0")/../.."
NS="${1:-busplus-prod}"
URL="${2:-http://127.0.0.1:30081/api}"
PY=python3; "$PY" -c "" 2>/dev/null || PY=python  # Windows: python3 may be a Store stub
ts() { date -u +%H:%M:%S; }

good="$(kubectl -n "$NS" get deploy busplus-api -o jsonpath='{.spec.template.spec.containers[0].image}')"
echo "[$(ts)] current image: $good"

echo "[$(ts)] building a broken release (exits at startup, like a bad config)"
printf 'FROM %s\nCMD ["python","-c","raise SystemExit(\\"boom: broken release\\")"]\n' "$good" \
  | docker build -q -t busplus-api:1.0.1-broken - >/dev/null
kind load docker-image --name busplus busplus-api:1.0.1-broken >/dev/null

echo "[$(ts)] starting user traffic for 150 s"
"$PY" scripts/load_test.py "$URL" --seconds 150 --workers 4 > /tmp/rollback-load.txt &
load=$!
sleep 10

echo "[$(ts)] deploying the broken release"
kubectl -n "$NS" set image deploy/busplus-api api=busplus-api:1.0.1-broken
kubectl -n "$NS" annotate deploy/busplus-api kubernetes.io/change-cause="1.0.1-broken (drill)" --overwrite
sleep 45
echo "[$(ts)] state 45 s later:"
kubectl -n "$NS" get pods -l app.kubernetes.io/name=busplus-api -o wide | awk '{print $1, $2, $3, $4}'
kubectl -n "$NS" rollout status deploy/busplus-api --timeout=5s || echo "-> rollout is stuck, as intended: maxUnavailable=0 keeps the old pods serving"
echo "[$(ts)] crash reason:"
kubectl -n "$NS" logs -l app.kubernetes.io/name=busplus-api --tail=2 --prefix 2>/dev/null | grep -i boom | head -2 || true

echo "[$(ts)] ROLLBACK: kubectl rollout undo"
kubectl -n "$NS" rollout undo deploy/busplus-api
kubectl -n "$NS" rollout status deploy/busplus-api --timeout=180s
echo "[$(ts)] image after rollback: $(kubectl -n "$NS" get deploy busplus-api -o jsonpath='{.spec.template.spec.containers[0].image}')"
kubectl -n "$NS" rollout history deploy/busplus-api | tail -4

wait "$load"
echo "[$(ts)] user traffic during the whole drill:"
cat /tmp/rollback-load.txt
"$PY" scripts/smoke_test.py "$URL" | tail -1
