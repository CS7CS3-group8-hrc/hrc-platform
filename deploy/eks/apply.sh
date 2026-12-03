#!/usr/bin/env bash
set -euo pipefail

EXPECTED_CONTEXT="arn:aws:eks:eu-north-1:304166770981:cluster/hrc-eks"
OUT="deploy/eks/rendered"

# Safety check: never deploy to Minikube or another cluster.
ctx=$(kubectl config current-context)
if [[ "$ctx" != "$EXPECTED_CONTEXT" ]]; then
  echo "ERROR: Not connected to the expected EKS cluster."
  echo "Current context: $ctx"
  echo "Expected context: $EXPECTED_CONTEXT"
  exit 1
fi

if [[ ! -f .env ]]; then
  echo "ERROR: .env file not found."
  exit 1
fi

if [[ ! -d "$OUT" ]]; then
  echo "ERROR: Rendered manifests not found. Run deploy/eks-render.sh first."
  exit 1
fi

echo "== Creating namespace"
kubectl apply -f "$OUT/00-namespace.yaml"

echo "== Applying gp3 StorageClass"
kubectl apply -f "$OUT/05-storageclass.yaml"

echo "== Creating database Secret"
umask 077
TMP_ENV=$(mktemp)
trap 'rm -f "$TMP_ENV"' EXIT

for key in CENTRAL_DB_USER CENTRAL_DB_PASSWORD NODE_DB_USER NODE_DB_PASSWORD; do
  if ! grep -q "^${key}=" .env; then
    echo "ERROR: $key is missing from .env"
    exit 1
  fi
done

grep -E '^(CENTRAL_DB_USER|CENTRAL_DB_PASSWORD|NODE_DB_USER|NODE_DB_PASSWORD)=' .env > "$TMP_ENV"

kubectl -n hrc create secret generic hrc-db \
  --from-env-file="$TMP_ENV" \
  --dry-run=client -o yaml | kubectl apply -f -

rm -f "$TMP_ENV"
trap - EXIT

echo "== Creating database initialization ConfigMap"
kubectl -n hrc create configmap node-db-init \
  --from-file=docker/hospital/node-db/init \
  --dry-run=client -o yaml | kubectl apply -f -

echo "== Deploying Kafka"
kubectl -n hrc delete job kafka-init --ignore-not-found
kubectl apply -f "$OUT/10-kafka.yaml"

kubectl -n hrc rollout status statefulset/kafka --timeout=300s
kubectl -n hrc wait --for=condition=complete job/kafka-init --timeout=300s

echo "== Deploying databases"
kubectl apply -f "$OUT/30-databases.yaml"

kubectl -n hrc rollout status statefulset/central-db --timeout=300s
kubectl -n hrc rollout status statefulset/node-db-h001 --timeout=300s

echo "== Deploying application services"
for f in 20-services.yaml 40-hospital.yaml 50-central.yaml 60-frontend.yaml 70-kafka-exporter.yaml; do
  kubectl apply -f "$OUT/$f"
done

echo "== Current pod status"
kubectl -n hrc get pods -o wide
