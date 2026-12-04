#!/usr/bin/env bash
set -euo pipefail

: "${ACCOUNT:?ACCOUNT is not set}"
: "${REGION:?REGION is not set}"
REG=$ACCOUNT.dkr.ecr.$REGION.amazonaws.com
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REG"

# name=folder containing its Dockerfile (fill in from run.sh)
while IFS='=' read -r name dir; do
  [ -z "$name" ] && continue
  echo "== $name"
  docker buildx build --platform linux/arm64 -t "$REG/hrc/$name:dev" --push "$dir"
done <<'LIST'
central=services/central
frontend=frontend
hospital-capacity-agent=services/hospital/hospital-capacity-agent
emergency-department-agent=services/hospital/emergency-department-agent
icu-management-agent=services/hospital/icu-management-agent
operating-theatre-agent=services/hospital/operating-theatre-agent
allocation-coordinator=services/allocation-coordinator
patient-transfer-agent=services/hospital/patient-transfer-agent
ambulance-coordination-agent=services/ambulance-coordination-agent
emergency-coordination-agent=services/emergency-coordination-agent
rag-service=services/rag-service
explanation-service=services/explanation-service
forecasting-service=services/forecasting-service
LIST