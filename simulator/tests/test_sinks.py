"""Milestone 7: sink selection, Kafka headers and KafkaSink against fake aiokafka clients
(tests never need a real broker, CLAUDE.md 10)."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from simulator import sinks
from simulator.config import Settings
from simulator.contracts import AdtEvent
from simulator.sinks import Envelope, KafkaSink, LogSink, build_headers, make_sinks

T = datetime(2026, 11, 20, 8, 0, 5, tzinfo=UTC)


def _envelope(n: int) -> Envelope:
    event = AdtEvent(
        event_id=f"e{n}",
        event_type="A01",
        hospital_id="H001",
        ward_id="H001-ED",
        bed_id="H001-ED-01",
        department="ED",
        patient_ref=f"SIM-PT-{n:06d}",
        occurred_at=T,
    )
    return Envelope(key="H001", event=event, headers=build_headers(event.event_id, T))


class FakeAdmin:
    existing: set[str] = set()
    error_code = 0
    created: list[str] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    async def start(self) -> None: ...

    async def close(self) -> None: ...

    async def list_topics(self) -> list[str]:
        return sorted(self.existing)

    async def create_topics(self, topics: list[Any]) -> Any:
        FakeAdmin.created += [t.name for t in topics]
        return SimpleNamespace(topic_errors=[(t.name, FakeAdmin.error_code, None) for t in topics])


class FakeProducer:
    instances: list[FakeProducer] = []
    fail_keys: set[bytes] = set()

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs
        self.sent: list[dict[str, Any]] = []
        self.stopped = False
        FakeProducer.instances.append(self)

    async def start(self) -> None: ...

    async def stop(self) -> None:
        self.stopped = True

    async def send_and_wait(self, topic: str, **kwargs: Any) -> None:
        if kwargs["key"] in self.fail_keys:
            raise RuntimeError("broker said no")
        self.sent.append({"topic": topic, **kwargs})


@pytest.fixture
def fake_kafka(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeAdmin.existing, FakeAdmin.error_code, FakeAdmin.created = set(), 0, []
    FakeProducer.instances, FakeProducer.fail_keys = [], set()
    monkeypatch.setattr(sinks, "AIOKafkaAdminClient", FakeAdmin)
    monkeypatch.setattr(sinks, "AIOKafkaProducer", FakeProducer)


def _kafka_settings() -> Settings:
    return Settings(kafka_bootstrap_servers="kafka:9092", adt_sink="kafka")


def test_build_headers_use_sim_time_and_default_correlation() -> None:
    assert build_headers("e1", T) == {
        "correlationId": "e1",
        "eventId": "e1",
        "timestamp": "2026-11-20T08:00:05Z",
    }
    assert build_headers("e1", T, "c9")["correlationId"] == "c9"


def test_make_sinks_without_kafka_uses_log() -> None:
    ambulance, adt = make_sinks(Settings(kafka_bootstrap_servers=None, adt_sink="log"))
    assert isinstance(ambulance, LogSink) and isinstance(adt, LogSink)


def test_make_sinks_with_kafka_uses_configured_topics() -> None:
    settings = Settings(
        kafka_bootstrap_servers="kafka:9092",
        adt_sink="kafka",
        ambulance_topic="hrc.ambulance.events",
        adt_topic="hrc.his.adt",
    )
    ambulance, adt = make_sinks(settings)
    assert isinstance(ambulance, KafkaSink) and ambulance.topic == "hrc.ambulance.events"
    assert isinstance(adt, KafkaSink) and adt.topic == "hrc.his.adt"


def test_make_sinks_rejects_incomplete_config() -> None:
    with pytest.raises(ValueError):
        make_sinks(Settings(kafka_bootstrap_servers=None, adt_sink="kafka"))
    with pytest.raises(ValueError):
        make_sinks(Settings(adt_sink="http", adt_http_url_template=None))


async def test_kafka_sink_creates_missing_topic_and_sends_in_order(fake_kafka: None) -> None:
    sink = KafkaSink(_kafka_settings(), "hrc.his.adt")
    await sink.start()
    assert FakeAdmin.created == ["hrc.his.adt"]
    for n in range(3):
        sink.publish(_envelope(n))
    await sink.stop()

    (producer,) = FakeProducer.instances
    assert producer.kwargs["acks"] == "all"
    assert producer.kwargs["bootstrap_servers"] == "kafka:9092"
    assert producer.stopped
    assert [m["topic"] for m in producer.sent] == ["hrc.his.adt"] * 3
    first = producer.sent[0]
    assert first["key"] == b"H001"
    body = json.loads(first["value"])
    assert body["eventId"] == "e0" and body["eventType"] == "A01"  # camelCase on the wire
    assert body["occurredAt"] == "2026-11-20T08:00:05Z"
    assert dict(first["headers"]) == {
        "correlationId": b"e0",
        "eventId": b"e0",
        "timestamp": b"2026-11-20T08:00:05Z",
    }
    assert [json.loads(m["value"])["eventId"] for m in producer.sent] == ["e0", "e1", "e2"]
    assert (sink.sent, sink.failed, sink.dropped) == (3, 0, 0)


async def test_kafka_sink_leaves_existing_topic_alone(fake_kafka: None) -> None:
    FakeAdmin.existing = {"hrc.his.adt"}
    sink = KafkaSink(_kafka_settings(), "hrc.his.adt")
    await sink.start()
    await sink.stop()
    assert FakeAdmin.created == []


async def test_kafka_sink_accepts_topic_created_concurrently(fake_kafka: None) -> None:
    FakeAdmin.error_code = 36  # TOPIC_ALREADY_EXISTS: someone else created it just now
    sink = KafkaSink(_kafka_settings(), "hrc.his.adt")
    await sink.start()
    await sink.stop()


async def test_kafka_sink_fails_start_if_topic_cannot_be_created(fake_kafka: None) -> None:
    FakeAdmin.error_code = 29  # TOPIC_AUTHORIZATION_FAILED
    with pytest.raises(RuntimeError, match="could not create topic"):
        await KafkaSink(_kafka_settings(), "hrc.his.adt").start()


async def test_kafka_sink_keeps_going_after_a_failed_send(fake_kafka: None) -> None:
    FakeProducer.fail_keys = {b"H001"}
    sink = KafkaSink(_kafka_settings(), "hrc.his.adt")
    await sink.start()
    sink.publish(_envelope(1))
    sink.publish(_envelope(2))
    await sink.stop()
    assert (sink.sent, sink.failed) == (0, 2)


async def test_kafka_sink_drops_when_queue_full(
    fake_kafka: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sinks, "QUEUE_MAXSIZE", 2)
    sink = KafkaSink(_kafka_settings(), "hrc.his.adt")  # not started: nothing drains
    for n in range(5):
        sink.publish(_envelope(n))
    assert sink.dropped == 3


async def test_kafka_sink_stop_gives_up_after_timeout(
    fake_kafka: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sinks, "STOP_FLUSH_TIMEOUT_SECONDS", 0.05)

    async def hang(*_: Any, **__: Any) -> None:
        await asyncio.sleep(3600)

    sink = KafkaSink(_kafka_settings(), "hrc.his.adt")
    await sink.start()
    FakeProducer.instances[0].send_and_wait = hang  # type: ignore[method-assign]
    sink.publish(_envelope(1))
    await asyncio.wait_for(sink.stop(), 2)  # returns instead of hanging
    assert FakeProducer.instances[0].stopped


def test_app_publishes_to_kafka_end_to_end(fake_kafka: None) -> None:
    """The real app (lifespan, run_forever, both KafkaSinks) with the demo's settings: topics
    are created, the clock runs, and events reach the right topic with the right key."""
    import time

    from fastapi.testclient import TestClient

    from simulator.app import create_app

    settings = Settings(
        sim_scenario="demo",
        kafka_bootstrap_servers="kafka:9092",
        adt_sink="kafka",
        ambulance_topic="hrc.ambulance.events",
        adt_topic="hrc.his.adt",
    )
    with TestClient(create_app(settings)) as client:
        assert sorted(FakeAdmin.created) == ["hrc.ambulance.events", "hrc.his.adt"]
        client.post("/sim/speed", json={"multiplier": 2000})
        assert client.post("/sim/start").json()["status"] == "RUNNING"
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and client.get("/sim/state").json()["tick"] < 3600:
            time.sleep(0.05)
    # Leaving the block ran shutdown, which flushes both sinks.
    by_topic: dict[str, list[dict[str, Any]]] = {}
    for producer in FakeProducer.instances:
        assert producer.stopped
        for message in producer.sent:
            by_topic.setdefault(message["topic"], []).append(message)
    positions = by_topic["hrc.ambulance.events"]
    assert {json.loads(m["value"])["eventType"] for m in positions} == {"PositionUpdate"}
    assert {m["key"] for m in positions} == {b"A1", b"A2"}
    admissions = by_topic["hrc.his.adt"]  # an hour of background load produces some ADT
    assert all(json.loads(m["value"])["hospitalId"].encode() == m["key"] for m in admissions)
    assert admissions
