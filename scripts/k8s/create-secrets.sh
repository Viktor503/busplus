#!/usr/bin/env bash
# Create the runtime secrets that are deliberately NOT in Git (docs/adr/0006).
# Random values are generated in the cluster's namespace once; re-running the
# script keeps existing secrets (rotating the DB password would lock the API
# out of an initialised database).
#
#   scripts/k8s/create-secrets.sh            # busplus-dev, busplus-prod, monitoring
set -euo pipefail

rand() { python3 -c "import secrets; print(secrets.token_hex(24))" 2>/dev/null || python -c "import secrets; print(secrets.token_hex(24))"; }

ensure_ns() { kubectl get ns "$1" >/dev/null 2>&1 || kubectl create ns "$1"; }

for ns in busplus-dev busplus-prod; do
  ensure_ns "$ns"
  if kubectl -n "$ns" get secret busplus-secrets >/dev/null 2>&1; then
    echo "$ns/busplus-secrets exists - kept"
  else
    kubectl -n "$ns" create secret generic busplus-secrets \
      --from-literal=SECRET_KEY="$(rand)" \
      --from-literal=POSTGRES_PASSWORD="$(rand)"
  fi
done

ensure_ns monitoring
if kubectl -n monitoring get secret grafana-admin >/dev/null 2>&1; then
  echo "monitoring/grafana-admin exists - kept"
else
  pw="$(rand)"
  kubectl -n monitoring create secret generic grafana-admin \
    --from-literal=admin-user=admin --from-literal=admin-password="$pw"
  echo "Grafana admin password: kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d"
fi
