#!/usr/bin/env bash
# From nothing to a GitOps-managed cluster, idempotently:
#   1. kind cluster from deploy/kind/cluster.yaml
#   2. Argo CD (pinned version) in namespace argocd
#   3. runtime secrets (not in Git)
#   4. the root Application; Argo CD then deploys dev, prod and monitoring from Git
#
# Requires: docker, kind, kubectl.   Usage: scripts/k8s/bootstrap.sh
set -euo pipefail
cd "$(dirname "$0")/../.."

ARGOCD_VERSION="v3.6.6"
CLUSTER="busplus"

if ! kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  kind create cluster --config deploy/kind/cluster.yaml
fi
kubectl config use-context "kind-$CLUSTER"

kubectl get ns argocd >/dev/null 2>&1 || kubectl create ns argocd
kubectl apply -n argocd --server-side --force-conflicts \
  -f "https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests/install.yaml"
kubectl -n argocd patch svc argocd-server --type merge \
  -p '{"spec":{"type":"NodePort","ports":[{"name":"https","port":443,"targetPort":8080,"nodePort":30443}]}}'
kubectl -n argocd rollout status deploy/argocd-server --timeout=300s
kubectl -n argocd rollout status deploy/argocd-repo-server --timeout=300s

scripts/k8s/create-secrets.sh

kubectl apply -f deploy/argocd/root.yaml

cat <<EOF

Bootstrap done. Argo CD now syncs from Git (deploy/argocd/apps):
  Argo CD   https://127.0.0.1:30443   user: admin
            password: kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d
  dev web   http://127.0.0.1:30080
  prod web  http://127.0.0.1:30081
  Grafana   http://127.0.0.1:30300
Watch:      kubectl -n argocd get applications -w
EOF
