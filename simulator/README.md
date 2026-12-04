# HRC External Systems Simulator

Plays the HIS (EXT-01), Ambulance Tracking (EXT-02) and Travel-Time Source (EXT-04) for the
Hospital Resource Coordination Platform. See [CLAUDE.md](CLAUDE.md) for the full spec.

## Run locally

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn simulator.app:app --reload --port 8080   # http://localhost:8080/docs
```

## Docker

```bash
docker build -t hrc-simulator .
docker run -p 8080:8080 -e SIM_AUTOSTART=true hrc-simulator
```

## Status

Implemented and tested (`pytest`: all tests run, none skipped). Not built yet: `HttpSink`
(`ADT_SINK=http`), `/metrics`, and the optional ED→ICU transfer (`edToIcuTransferProbability`,
off by default).

## Demo

One emergency call taken all the way through, publishing to Kafka:
[demo/README.md](demo/README.md).
