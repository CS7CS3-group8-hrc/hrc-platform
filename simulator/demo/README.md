# Simulator demo: one emergency call, end to end

The simulator plays the external systems the platform reads from: the hospitals' HIS (EXT-01),
the ambulance tracking system (EXT-02) and the travel-time source (EXT-04). This demo takes one
emergency call through all three and shows the events arriving in the platform's Kafka.

The platform's agents don't consume these events yet, so `run_demo.py` plays the ambulance
dispatcher. It uses the same simulator HTTP APIs the platform will call.

## What happens

| Step | System | API call or event |
|---|---|---|
| Emergency call, nearest ambulance sent | Ambulance Tracking | `PositionUpdate` every sim second → `hrc.ambulance.events` |
| Census before | HIS | `GET /his/{id}/census` |
| Patient loaded, ambulance waits for a destination | Ambulance Tracking | `GET /tracking/vehicles/{id}` → `AWAITING_DESTINATION` |
| Dispatcher ranks hospitals | Travel-Time + HIS | `POST /travel/times`, `GET /his/{id}/census` |
| Crew told where to go | Ambulance Tracking | `POST /tracking/vehicles/{id}/messages` → `CrewResponse` on `hrc.ambulance.events` |
| Arrival, hospital admits the patient | HIS | `A01` with `placementId: PL-DEMO-001` → `hrc.his.adt` |
| Census after | HIS | `GET /his/{id}/census` |
| All the time | HIS | background admissions and discharges (`A01`, `A03`) → `hrc.his.adt` |

Scenario: [`scenarios/demo.yaml`](../scenarios/demo.yaml). It has hospitals H001–H003, ambulances
A1 and A2, and one call at +1 sim minute. The clock runs at 10× speed: one real second is ten
sim seconds.

## Run it

Run these from the repo root, with `.env` filled in from `.env.example`.

**1. Start Kafka, Kafka UI and the simulator.** Grafana is optional and covered below.

```bash
docker compose up -d --build kafka kafka-init kafka-ui simulator
```

`kafka-init` is the team's own topic set-up (`hrc.hello.*`, `hrc.ping.*`). The simulator
creates its two topics, `hrc.ambulance.events` and `hrc.his.adt`, itself when it starts.

**2. Check that the simulator is connected.**

```bash
curl -s localhost:8200/health                                   # {"status":"ok"}
docker compose logs simulator | grep -E "topic created|kafka sink started"
```

The first start prints `kafka topic created` for each topic; later starts only print
`kafka sink started`. If the container keeps restarting, see Troubleshooting.

**3. Run the dispatcher.** This needs only `python3`, with no packages.

```bash
python3 simulator/demo/run_demo.py
```

It reloads the demo scenario so every run starts clean, then narrates each step. A run takes
about 1–3 minutes, mostly waiting for the scene time (5–15 sim minutes). Use `--speed 30` to go
faster, or `--url` if the simulator isn't on `localhost:8200`.

**4. Show the events in Kafka.**

- Kafka UI at http://localhost:8090 → Topics:
  - `hrc.his.adt`: search for `PL-DEMO-001`. That's the admission the dispatcher asked for,
    keyed by hospital id. The other messages are background admissions (A01) and discharges
    (A03).
  - `hrc.ambulance.events`: the `CrewResponse` for `MSG-DEMO-001` has the header
    `correlationId: demo-correlation-001`. The rest are `PositionUpdate`s, keyed by vehicle id.
- Or in a terminal:

  ```bash
  docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
    --bootstrap-server kafka:9092 --topic hrc.his.adt --from-beginning \
    --property print.key=true --property print.headers=true
  ```

**5. Optional: Grafana.** Start the observability stack too:

```bash
docker compose up -d kafka-exporter prometheus grafana
```

Open http://localhost:3001 → dashboard "HRC Platform Overview". The panel "Total messages
written to hrc topics" shows both simulator topics growing. The simulator doesn't expose
`/metrics` yet, so it isn't one of the scraped services.

## Also worth showing

- Swagger UI with every simulator API: http://localhost:8200/docs
- Everything the simulator knows (clock, counters, every bed and ambulance):
  `curl -s localhost:8200/sim/state | python3 -m json.tool | less`
- A HIS outage. The census answers `503` and that hospital's ADT events stop for 30 sim
  minutes (3 real minutes at 10×):

  ```bash
  curl -s -X POST localhost:8200/sim/inject -H 'content-type: application/json' \
    -d '{"type":"his_feed_down","params":{"hospitalId":"H001","durationMinutes":30}}'
  curl -si localhost:8200/his/H001/census | head -1     # HTTP/1.1 503 Service Unavailable
  ```

## Good to know

- **Re-runs repeat event ids.** Event ids come from the scenario's seeded random generator, so
  every reload of `demo` produces the same ids again. Kafka UI shows all runs. A consumer that
  ignores events it has seen before (by `eventId`) would skip a re-run's events.
- **Simulator logs:** `docker compose logs -f simulator` prints one JSON object per event.
- **It keeps publishing.** While RUNNING, the simulator sends a `PositionUpdate` for each of the 2
  ambulances every sim second: 20 messages a second at 10×. Stop it with
  `curl -s -X POST localhost:8200/sim/pause` once you're done.

## Troubleshooting

| Symptom | Cause |
|---|---|
| Simulator keeps restarting | It can't reach `kafka:9092`. Check `docker compose ps kafka` is healthy and read `docker compose logs simulator`. |
| `Cannot reach the simulator at http://localhost:8200` | The container isn't up, or something else is using port 8200. |
| `No hospital has a free ED bed` | The simulator ran a long time without a reset. Run the script again without `--no-reset`. |
| Timed out waiting for something | Speed set very low. Check `curl -s localhost:8200/sim/state` shows `"status": "RUNNING"`. |
