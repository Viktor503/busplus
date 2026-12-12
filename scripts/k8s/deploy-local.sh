#!/usr/bin/env bash
# Deploy the working tree to the kind cluster WITHOUT Argo CD and the
# registry: build the images, load them into kind and apply an overlay.
# For trying manifest changes before they are pushed.
#
#   scripts/k8s/deploy-local.sh dev [tag]
set -euo pipefail
cd "$(dirname "$0")/../.."

ENV="${1:-dev}"
TAG="${2:-local-$(git rev-parse --short HEAD)}"
NS="busplus-$ENV"

docker build -t "busplus-api:$TAG" --build-arg APP_VERSION="$TAG" .
docker build -t "busplus-web:$TAG" --build-arg APP_VERSION="$TAG" frontend
kind load docker-image --name busplus "busplus-api:$TAG" "busplus-web:$TAG"

scripts/k8s/create-secrets.sh

# A throwaway overlay (git-ignored) that swaps the registry images for the local ones.
tmp="deploy/.local/$ENV"
mkdir -p "$tmp"
cat > "$tmp/kustomization.yaml" <<EOF
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources: [../../overlays/$ENV]
images:
  - { name: ghcr.io/viktor503/busplus-api, newName: busplus-api, newTag: "$TAG" }
  - { name: ghcr.io/viktor503/busplus-web, newName: busplus-web, newTag: "$TAG" }
EOF

# Jobs are immutable; without Argo CD's hook handling, replace them by hand.
kubectl -n "$NS" delete job busplus-seed busplus-predeploy-backup --ignore-not-found
kubectl apply -k "$tmp"
kubectl -n "$NS" wait --for=condition=complete job/busplus-seed --timeout=300s
kubectl -n "$NS" rollout status deploy/busplus-api --timeout=300s
kubectl -n "$NS" rollout status deploy/busplus-web --timeout=120s
echo "deployed $TAG to $NS"
