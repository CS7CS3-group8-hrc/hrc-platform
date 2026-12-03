#!/usr/bin/env bash
# End-to-end checks from inside the cluster.
set -uo pipefail
run_curl() { kubectl -n hrc run "chk-$RANDOM" --rm -i --restart=Never --image=curlimages/curl --quiet -- "$@"; }

echo "== 1. Python agents: hello over Kafka"
for svc in ambulance-coordination-agent; do
  run_curl curl -s -X POST -d hello "http://$svc:8080"; echo
done
sleep 3
kubectl -n hrc logs deploy/allocation-coordinator | grep -E 'CONSUMED|produced' | tail -4

echo; echo "== 2. central -> Kafka -> hospital agent -> hospital database -> back (ping)"
for agent in icu-management-agent hospital-capacity-agent patient-transfer-agent; do
  run_curl curl -s -X POST -H 'Content-Type: application/json' \
    -d "{\"target\":\"$agent\",\"hospitalId\":\"H001\",\"text\":\"hello from k8s\"}" http://central:8080/api/ping; echo
done
echo "-- rows written by the agents into the hospital database:"
kubectl -n hrc exec statefulset/node-db-h001 -- sh -c \
  'psql -U "$POSTGRES_USER" -d node_h001 -c "select agent, hospital_id, message from ping_log order by id desc limit 5"'
echo "-- rows central recorded in the regional database:"
kubectl -n hrc exec statefulset/central-db -- sh -c \
  'psql -U "$POSTGRES_USER" -d central -c "select target, status, reply_message from ping_log order by id desc limit 5"'

echo; echo "== 3. every service answers /metrics on port 9100 (the platform rule)"
for d in $(kubectl -n hrc get pods -l monitoring=hrc -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'); do
  ip=$(kubectl -n hrc get pod "$d" -o jsonpath='{.status.podIP}')
  port=$(kubectl -n hrc get pod "$d" -o jsonpath='{.spec.containers[0].ports[?(@.name=="metrics")].containerPort}')
  code=$(run_curl curl -s -o /dev/null -w '%{http_code}' "http://$ip:$port/metrics"); echo "$d  :$port/metrics  -> HTTP $code"
done
echo; echo "Frontend:  kubectl -n hrc port-forward svc/frontend 3000:80   (http://localhost:3000)"
