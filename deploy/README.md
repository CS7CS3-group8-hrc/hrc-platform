# Deploying and monitoring on Kubernetes

```
deploy/
  dev-minikube/   TEST-ONLY manifests: everything in the platform, for trying it on minikube
  monitoring/     Helm settings + install script for Prometheus and Grafana (kube-prometheus-stack)
```

Images are **built from your local source straight into minikube** (`minikube image build`, tagged
`hrc/<name>:dev`, `imagePullPolicy: Never`). Nothing is pulled from GHCR and the docker-compose files are
not used. The real cluster (EKS) and its manifests are owned by the infra team; that is where the
CI-built images (`ghcr.io/<org>/<service>:<version>`) come in.

## What runs in the `hrc` namespace

| Part | Pods |
|---|---|
| Kafka | `kafka` (one broker) + `kafka-init` job (creates `hrc.hello.*` and `hrc.ping.*` topics) + `kafka-exporter` |
| Kafka UI | `kafka-ui` (browse topics and messages) |
| Databases | `central-db` (regional), `node-db-h001` (hospital H001); both Postgres + TimescaleDB |
| Python agents / AI services | allocation-coordinator, emergency-coordination-agent, ambulance-coordination-agent, rag-service, explanation-service, forecasting-service |
| Hospital H001 agents | hospital-capacity, emergency-department, icu-management, operating-theatre, patient-transfer-agent |
| Regional backend | `central` (Spring Boot) |
| Identity gateway | `keycloak` (realm `hrc`, test users, JWT issuer) |
| Frontend | `frontend` (React, served by nginx) |

Not included: the `simulator` (its own README says it is still templates).

## THE MONITORING RULE (for every service, including the EKS ones)

A service is monitored if its pod has **both**:

1. the label **`monitoring: hrc`** (and an `app` label, which becomes the `service` name on every metric), and
2. a container port **named `metrics`** serving Prometheus metrics at **`/metrics`**.

That is the whole rule. There are no exceptions: a service that exposes metrics somewhere else (another
path, another style) must be changed to follow it. (`central` was changed: it now serves `/metrics`
on 9100 via `application.properties`.) One shared PodMonitor
(`monitoring/podmonitor-hrc.yaml`) scrapes everything that follows the rule, in any namespace.

Separately, with no change to any service, **every pod in the cluster** gets CPU, memory and restart
monitoring from the kubelet.

Other needs: Kafka at `kafka:9092` (env `KAFKA_BOOTSTRAP`); and **no HTTP health probes on port 8080 of the
Python agents** (any request there is treated as a message; use a TCP probe or the metrics port).

## Try it on minikube

Prerequisites: `brew install minikube kubectl helm`.

This is a bigger system than before (two databases, a JVM, 13 app pods plus monitoring), so give minikube room:
`minikube start --driver=docker --cpus=4 --memory=8192` (Docker Desktop needs more than that allocated, about 10 GB).
Changing the memory of an existing cluster needs `minikube delete` first.

**1. Passwords.** `cp .env.example .env` and set `NODE_DB_PASSWORD`, `CENTRAL_DB_PASSWORD` (and the two `*_DB_USER`
names), `KEYCLOAK_ADMIN_PASSWORD`, and `HRC_TEST_USER_PASSWORD`. `NODE_DB_PASSWORD` may only use letters, digits and `. _ ~ -`
(it is placed inside a connection URL). `.env` is git-ignored.

**2. Deploy the platform**
```bash
deploy/dev-minikube/run.sh      # builds 13 images (central and frontend take minutes the first time), deploys, waits
deploy/dev-minikube/check.sh    # hello flow, ping flow through the databases, and a /metrics check on every pod
```
Rebuilt code? `deploy/dev-minikube/run.sh` again. Only redeploying, no code changes? `SKIP_BUILD=1 deploy/dev-minikube/run.sh`.

**3. Install Prometheus and Grafana**
```bash
deploy/monitoring/install.sh    # also applies the PodMonitor and loads the "HRC Platform Overview" dashboard
```

**4. Look at it** (each command blocks its terminal; use one per terminal)
```bash
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80                      # http://localhost:3000
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090  # http://localhost:9090
kubectl -n hrc port-forward svc/frontend 3000:80                                       # http://localhost:3000
kubectl -n hrc port-forward svc/keycloak 8180:8080                                    # Keycloak sign-in: http://localhost:8180
kubectl -n hrc port-forward svc/kafka-ui 8090:8080                                   # http://localhost:8090
```

**Checkpoints**
- Prometheus, Status, Targets: group `podMonitor/monitoring/hrc-services/0` with **13 targets, all UP**.
- Keep the frontend, Keycloak and Kafka UI port-forwards running while using the app; the frontend redirects to Keycloak at `localhost:8180`.
- In Kafka UI, select cluster `minikube`, then topic `hrc.ping.requests` or `hrc.ping.replies`. Keep the topic view open, send a ping from the frontend, and refresh/load messages to see the JSON events. The request carries the text and target; the reply carries the agent response.
- A successful Ping page call is real even though the app-wide header still says “Mock data”: Ping uses Central, Kafka and the database. Other pages still use mock data. Kafka UI shows the events; the Ping page's recent list is read from Central's database.
- Grafana, Dashboards, **HRC Platform Overview** (service status for all 13, Kafka messages in and out,
  consumer lag, total messages per topic, HTTP traffic). Run `deploy/dev-minikube/check.sh` to generate traffic.
- Grafana, **Kubernetes / Compute Resources / Namespace (Pods)**, namespace `hrc`: CPU and memory of every pod.
- Demo: `kubectl -n hrc scale deploy/allocation-coordinator --replicas=0`, watch its status go DOWN and the
  waiting-message count climb; `--replicas=1` and watch it drain. Or `kubectl -n hrc delete pod <pod>` and watch the restart.

## Troubleshooting

- **A pod is `Pending`:** not enough memory. See the minikube start flags above.
- **`central` keeps restarting:** `kubectl -n hrc logs deploy/central`. Usual causes are the database not ready
  (re-run `SKIP_BUILD=1 deploy/dev-minikube/run.sh`) or the `.env` password not matching an existing database
  volume (passwords are only applied the first time a database is created; `kubectl -n hrc delete pvc --all`
  after deleting the StatefulSets wipes the data).
- **`central` target is DOWN or the `/metrics` check in `check.sh` shows a non-200 for it:** the actuator settings
  in `services/central/src/main/resources/application.properties` did not take effect (this was written without
  being able to build the Java project). Check `kubectl -n hrc port-forward deploy/central 9100:9100` then
  `curl localhost:9100/metrics`.
- **`ErrImageNeverPull`:** the image is not inside minikube. Re-run `run.sh` without `SKIP_BUILD`.
- **Kubelet targets `401 Unauthorized`, pod dashboards empty:** recreate the cluster with
  `minikube delete && minikube start --driver=docker --cpus=4 --memory=8192 --extra-config=kubelet.authentication-token-webhook=true --extra-config=kubelet.authorization-mode=Webhook`
- **Start over:** `kubectl delete namespace hrc` and `helm uninstall monitoring -n monitoring`.

## Not covered yet

Database monitoring (a Postgres exporter), the simulator, Kafka UI, alerts, logs and tracing, and the EKS values file.
