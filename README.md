# hrc-platform
Hospital Resource Coordination platform, CS7CS3 Group 8 project

## Python agents and AI services (thin slice skeleton)

Hello-world skeletons with no real logic yet. Each service gets `hello` and replies `hit <service>`.
Plain Python, laid out like `services/hospital`: `config.py` and `service.py` are specific to each
service, while `app.py`, `event.py`, `ping.py`, `kafka_bus.py` and `metrics.py` are the same copy in every
folder because CI builds each service folder on its own. `allocation-coordinator`,
`ambulance-coordination-agent` and `patient-transfer-agent` also exchange hello messages over **Kafka**.
The coordinator's RAG and LLM calls stay plain HTTP.

| Service | Port | What it does now |
|---|---|---|
| allocation-coordinator | 8101 | Consumes `hrc.hello.requests` from Kafka and publishes a reply; HTTP still calls `rag-service` and `explanation-service` |
| patient-transfer-agent | 8102 | Publishes hello to Kafka, consumes the reply |
| emergency-coordination-agent | 8103 | Replies only |
| ambulance-coordination-agent | 8104 | Publishes hello to Kafka, consumes the reply |
| rag-service | 8105 | Returns a placeholder policy passage |
| explanation-service | 8106 | Sends one prompt to vLLM (the LLM) and returns the answer |
| forecasting-service | 8107 | Very simple model: base rate per hospital x scenario multipliers (snow, concert, flu season...). `POST /forecast` with `{"hospital": "mater", "hours": 4, "scenarios": ["snow"]}` |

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

### Monitoring (Prometheus + Grafana)

Every Python service exposes metrics on port 9100. Prometheus (http://localhost:9090) collects them and
Grafana (http://localhost:3001) shows a dashboard. Setup, the demo script and how to add more services:
see [observability/README.md](observability/README.md).
For Kubernetes (minikube now, EKS later) see [deploy/README.md](deploy/README.md).

```bash
cp .env.example .env     # set GRAFANA_ADMIN_PASSWORD
docker compose -f docker-compose.agents.yml -f docker-compose.observability.yml up -d --build
./load.sh
```
