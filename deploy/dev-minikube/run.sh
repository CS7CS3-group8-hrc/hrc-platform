#!/usr/bin/env bash
# Builds every image INTO minikube from your local source (no registry, no CI images), then deploys
# Kafka, the databases, the agents, central, Keycloak, the frontend and the Kafka exporter.
#   deploy/dev-minikube/run.sh                 # build + deploy everything
#   SKIP_BUILD=1 deploy/dev-minikube/run.sh    # redeploy without rebuilding images (much faster)
set -euo pipefail
cd "$(dirname "$0")/../.."
D=deploy/dev-minikube

# Passwords come from .env (git-ignored), never from the manifests.
[ -f .env ] && { set -a; . ./.env; set +a; }
for v in NODE_DB_USER NODE_DB_PASSWORD CENTRAL_DB_USER CENTRAL_DB_PASSWORD KEYCLOAK_ADMIN_PASSWORD HRC_TEST_USER_PASSWORD; do
  [ -n "${!v:-}" ] || { echo "ERROR: set $v in .env (copy .env.example to .env first)"; exit 1; }
done
# NODE_DB_PASSWORD is placed inside a connection URL, so it must not contain URL-special characters.
[[ "$NODE_DB_PASSWORD" =~ ^[A-Za-z0-9._~-]+$ ]] || { echo "ERROR: NODE_DB_PASSWORD may only use letters, digits and . _ ~ -"; exit 1; }

# image name = folder to build from
IMAGES="
allocation-coordinator=services/allocation-coordinator
patient-transfer-agent=services/hospital/patient-transfer-agent
emergency-coordination-agent=services/emergency-coordination-agent
ambulance-coordination-agent=services/ambulance-coordination-agent
rag-service=services/rag-service
explanation-service=services/explanation-service
forecasting-service=services/forecasting-service
hospital-capacity-agent=services/hospital/hospital-capacity-agent
emergency-department-agent=services/hospital/emergency-department-agent
icu-management-agent=services/hospital/icu-management-agent
operating-theatre-agent=services/hospital/operating-theatre-agent
central=services/central
frontend=frontend
"

echo "Cluster: $(kubectl config current-context)"
if [ -z "${SKIP_BUILD:-}" ]; then
  for pair in $IMAGES; do
    echo "== building hrc/${pair%%=*}:dev   (central and frontend take a few minutes the first time)"
    minikube image build -t "hrc/${pair%%=*}:dev" "${pair#*=}"
  done
fi

kubectl apply -f $D/00-namespace.yaml
EXISTING=$(kubectl -n hrc get deployments -o name 2>/dev/null || true)

# Secrets and DB init script, created from your .env and from the repo's SQL file.
kubectl -n hrc create secret generic hrc-db \
  --from-literal=NODE_DB_USER="$NODE_DB_USER" --from-literal=NODE_DB_PASSWORD="$NODE_DB_PASSWORD" \
  --from-literal=CENTRAL_DB_USER="$CENTRAL_DB_USER" --from-literal=CENTRAL_DB_PASSWORD="$CENTRAL_DB_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n hrc create configmap node-db-init --from-file=docker/hospital/node-db/init \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n hrc create configmap keycloak-realm --from-file=realm-hrc.json=docker/keycloak/realm-hrc.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n hrc create secret generic hrc-keycloak \
  --from-literal=KEYCLOAK_ADMIN_USER="${KEYCLOAK_ADMIN_USER:-admin}" \
  --from-literal=KEYCLOAK_ADMIN_PASSWORD="$KEYCLOAK_ADMIN_PASSWORD" \
  --from-literal=HRC_TEST_USER_PASSWORD="$HRC_TEST_USER_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -

# Kafka first. The topic job is deleted first because a finished Job cannot be edited in place.
kubectl -n hrc delete job kafka-init --ignore-not-found
kubectl apply -f $D/10-kafka.yaml
kubectl -n hrc rollout status statefulset/kafka --timeout=240s
kubectl -n hrc wait --for=condition=complete job/kafka-init --timeout=240s

# Databases next, so the apps that need them do not crash-loop at start-up.
kubectl apply -f $D/30-databases.yaml
kubectl -n hrc rollout status statefulset/central-db --timeout=300s
kubectl -n hrc rollout status statefulset/node-db-h001 --timeout=300s

for f in 20-services 40-hospital 50-central 15-keycloak 60-frontend 70-kafka-exporter 80-kafka-ui; do kubectl apply -f $D/$f.yaml; done

# Same :dev tag is not re-pulled, so restart anything that was already running to pick up new images.
if [ -z "${SKIP_BUILD:-}" ]; then for d in $EXISTING; do kubectl -n hrc rollout restart "$d"; done; fi
for d in $(kubectl -n hrc get deployments -o name); do kubectl -n hrc rollout status "$d" --timeout=420s; done
kubectl -n hrc get pods
echo; echo "Next: deploy/dev-minikube/check.sh"
echo "Keycloak browser access: kubectl -n hrc port-forward svc/keycloak 8180:8080"
echo "Kafka UI browser access: kubectl -n hrc port-forward svc/kafka-ui 8090:8080"
