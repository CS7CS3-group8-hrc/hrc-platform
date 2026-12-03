# hrc-platform
Hospital Resource Coordination platform, CS7CS3 Group 8 project

## Python agents and AI services (thin slice skeleton)

Hello-world skeletons with no real logic yet. Each service gets `hello` and replies `hit <service>`.
Python with FastAPI, laid out like `services/hospital`: `config.py` and `service.py` are specific to each
service, while `app.py`, `event.py`, `ping.py`, `kafka_bus.py` and `metrics.py` are the same copy in every
folder because CI builds each service folder on its own. `allocation-coordinator` and
`ambulance-coordination-agent` also exchange hello messages over **Kafka**.
The coordinator calls the AI services over HTTP (their FastAPI endpoints).

| Service | Port | What it does now |
|---|---|---|
| allocation-coordinator | 8101 | Consumes `hrc.hello.requests` from Kafka and replies; asks `explanation-service` for an answer with policy citations |
| emergency-coordination-agent | 8103 | Replies only |
| ambulance-coordination-agent | 8104 | Publishes hello to Kafka, consumes the reply |
| rag-service | 8105 | Splits the policy documents into chunks (LangChain), embeds them with sentence-transformers (CPU) and stores them in pgvector; returns the closest chunks with their policy id. Reads `policies/` in the image, or S3 when `S3_BUCKET` is set |
| explanation-service | 8106 | Gets the matching policies from `rag-service`, asks vLLM to answer using only those, returns the answer and the policy ids |
| forecasting-service | 8107 | StatsForecast baseline (from `forecast-trainer`) x scenario multipliers (snow, concert, flu season...); falls back to a fixed base rate. `POST /forecast` with `{"hospital": "mater", "hours": 4, "scenarios": ["snow"]}` |
| forecast-trainer | - | One-shot job: fits StatsForecast (AutoETS, daily season) on the hourly ED arrivals in TimescaleDB and stores the next 24 hours. The history is **synthetic** for now. Re-run: `docker compose -f docker-compose.agents.yml up forecast-trainer` |
| central-db (schema `ai`) | 5440 | Revanthraj's regional Postgres 16 (pgvector + TimescaleDB). RAG and forecasting keep their tables in their own `ai` schema |

All services run FastAPI on 8080 (API docs at `/docs`) and talk to central over Kafka. The sample policies in
`services/rag-service/policies/` are made up for the thin slice. RAG and forecasting need `central-db`, so start them together with
`docker/central/compose.yaml`; without it (or on minikube) they fall back to the placeholder answers.

Each agent follows a perceive -> decide -> act structure; real rules go in `decide()` later.

### Kafka message flow (the thin slice)

```
curl -> ambulance/transfer agent --produce--> hrc.hello.requests --consume--> allocation-coordinator
                    ^                                                              |
                    +------consume------ hrc.hello.replies <-------produce---------+
```

The HTTP call to an agent returns `202` with a `correlation_id` (the message is queued, not answered yet).
Kafka runs as one KRaft container (`kafka`); `kafka-init` creates the two topics; `kafka-ui` is at
http://localhost:8090. From your Mac, the broker is `localhost:9094`; inside Docker it is `kafka:9092`.

### Through the central API

Every service also answers pings sent through central (`hrc.ping.requests` -> `hrc.ping.replies`).
Set `target` to the service name. `forecasting-service` takes its forecast request as JSON in `text`.

```bash
curl -H 'Content-Type: application/json' localhost:8080/api/ping \
  -d '{"target":"explanation-service","hospitalId":"H001","text":"hello"}'
```

### Run it

Needs only Docker. Ports 8101-8107, 8090 and 9094 must be free (plus 3001 and 9090 for monitoring).

```bash
docker compose -f docker-compose.agents.yml up -d --build
./send-hello.sh        # sends "hello" to every service, then prints what went through Kafka
docker compose -f docker-compose.agents.yml down
```

`send-hello.sh` is a bash script. On Windows use Git Bash or WSL, or send a request directly:
`curl -X POST -d hello http://localhost:8101`

### The LLM (optional)

`explanation-service` talks to vLLM running on the host machine, outside Docker, on port 8010.
Without it everything still runs and the reply says `LLM not reachable`.

- **Apple Silicon Mac:** install vllm-metal, then start a small model:
  ```bash
  brew tap vllm-project/vllm-metal https://github.com/vllm-project/vllm-metal
  brew install vllm-project/vllm-metal/vllm-metal
  vllm serve mlx-community/Qwen2.5-0.5B-Instruct-4bit --host 0.0.0.0 --port 8010 --api-key local
  ```
- **Linux or Windows with an NVIDIA GPU:** run standard vLLM with any small model on port 8010.
- To use a different server or model, set `VLLM_URL` and `VLLM_MODEL` on `explanation-service`.

### AWS (vLLM on EC2 + policies in S3)

For the thin slice the LLM can also run on AWS (eu-north-1): one EC2 `m7i-flex.large` (2 vCPU, 8 GiB, CPU only)
runs the official vLLM CPU image with `Qwen/Qwen2.5-0.5B-Instruct`, and the policy documents live in a private S3
bucket. vLLM's port is closed to the internet; it is reached through an **SSH tunnel** (key-only login), so it
works from any network and any laptop that has the SSH key (`~/.ssh/hrc-vllm`) and the `.env` values.

```bash
aws login                                  # needed for start / stop / status (not for the tunnel)
./deploy/aws/vllm.sh start                 # start EC2, reload the policies from S3, print the address
./deploy/aws/vllm.sh tunnel <address>      # on this or any laptop: tunnel to localhost:8011, use vLLM on AWS
./deploy/aws/vllm.sh untunnel              # back to vLLM on the laptop (port 8010)
./deploy/aws/vllm.sh stop                  # stop EC2 (only the 30 GB disk is charged)
```

The address changes on every start (`start` and `status` print it). On 2 CPU cores the model writes about
6 tokens a second, so answers are kept to about 15 words to stay inside central's 5 second ping timeout.

### Monitoring (Prometheus + Grafana)

Every Python service exposes metrics on port 9100. Prometheus (http://localhost:9090) collects them and
Grafana (http://localhost:3001) shows a dashboard. Setup, the demo script and how to add more services:
see [observability/README.md](observability/README.md).
For Kubernetes (minikube now, EKS later) see [deploy/README.md](deploy/README.md).

```bash
cp .env.example .env     # set GRAFANA_ADMIN_PASSWORD and the DB passwords
docker compose -f docker-compose.agents.yml -f docker-compose.observability.yml up -d --build
./load.sh
```
