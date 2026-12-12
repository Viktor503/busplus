#!/usr/bin/env bash
# Restore a pg_dump from the backups volume into the namespace's database.
#
#   scripts/k8s/restore.sh busplus-dev                 # newest dump
#   scripts/k8s/restore.sh busplus-dev <file.dump>     # a specific one
#   scripts/k8s/restore.sh busplus-dev --list
#
# The API is scaled to 0 during the restore so no writes race with it.
set -euo pipefail
export MSYS_NO_PATHCONV=1  # Git Bash on Windows would rewrite /backups/... paths
NS="${1:?namespace, e.g. busplus-dev}"
WHICH="${2:-latest}"

POD="restore-$(date +%s)"
kubectl -n "$NS" run "$POD" --restart=Never --image=postgres:19 \
  --labels="busplus.io/db-client=true" \
  --overrides='{"spec":{"securityContext":{"runAsUser":999,"runAsGroup":999,"fsGroup":999},
    "volumes":[{"name":"b","persistentVolumeClaim":{"claimName":"busplus-backups"}}],
    "containers":[{"name":"r","image":"postgres:19","command":["sleep","3600"],
      "env":[{"name":"PGPASSWORD","valueFrom":{"secretKeyRef":{"name":"busplus-secrets","key":"POSTGRES_PASSWORD"}}}],
      "volumeMounts":[{"name":"b","mountPath":"/backups"}]}]}}' >/dev/null
trap 'kubectl -n "$NS" delete pod "$POD" --wait=false >/dev/null' EXIT
kubectl -n "$NS" wait --for=condition=Ready "pod/$POD" --timeout=120s >/dev/null

if [ "$WHICH" = "--list" ]; then
  kubectl -n "$NS" exec "$POD" -- ls -lt /backups
  exit 0
fi
if [ "$WHICH" = "latest" ]; then
  WHICH="$(kubectl -n "$NS" exec "$POD" -- sh -c 'ls -1t /backups/busplus-*.dump | head -1')"
fi
echo "restoring $WHICH into $NS"

replicas="$(kubectl -n "$NS" get deploy busplus-api -o jsonpath="{.spec.replicas}")"
[ "$replicas" -gt 0 ] || replicas=1  # never "restore" a scaled-to-zero API
kubectl -n "$NS" scale deploy/busplus-api --replicas=0
kubectl -n "$NS" wait --for=delete pod -l app.kubernetes.io/name=busplus-api --timeout=120s || true

kubectl -n "$NS" exec "$POD" -- pg_restore -h busplus-db -U busplus -d busplus \
  --clean --if-exists --no-owner --single-transaction "$WHICH"

kubectl -n "$NS" scale deploy/busplus-api --replicas="$replicas"
kubectl -n "$NS" rollout status deploy/busplus-api --timeout=180s
echo "restore complete"
