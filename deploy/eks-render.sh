#!/usr/bin/env bash
set -euo pipefail

: "${ACCOUNT:?set ACCOUNT}"
: "${REGION:?set REGION}"

REG="${ACCOUNT}.dkr.ecr.${REGION}.amazonaws.com"
OUT=deploy/eks/rendered

rm -rf "$OUT"
mkdir -p "$OUT"

# Copy Minikube application manifests.
cp deploy/dev-minikube/[0-9]*.yaml "$OUT"/

# Add EKS-specific StorageClass.
cp deploy/eks/05-storageclass.yaml "$OUT"/

# Add gp3 to both database PVC templates in the EKS manifests only.
perl -0pi -e '
  s/(volumeClaimTemplates:\n    - metadata: \{name: data\}\n      spec:\n)/$1        storageClassName: gp3\n/g
' "$OUT/30-databases.yaml"

# Update custom image references and pull policies.
REG="$REG" perl -pi -e '
  s#(image:\s*"?)(hrc/)#$1$ENV{REG}/$2#g;
  s#imagePullPolicy: Never.*#imagePullPolicy: Always#
' "$OUT"/*.yaml

echo "Rendered manifests to $OUT"
echo "Checking custom image references:"
grep -n "image:" "$OUT"/*.yaml | grep hrc

echo "Checking database storage:"
grep -n -A5 "volumeClaimTemplates:" "$OUT/30-databases.yaml"
