"""Event sinks (CLAUDE.md Sections 2, 3, 7 and 9).

The engine is synchronous and must not know about Kafka or HTTP. It calls `sink.publish(...)`,
which must return immediately. Network sinks put the event on an asyncio.Queue and a
background task (started by `start()`) does the actual sending.

The engine gets two sinks: one for `ambulance.events` and one for ADT, because ADT_SINK can be
`http` while ambulance events go to Kafka.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from aiokafka import AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import TopicAlreadyExistsError
from aiokafka.helpers import create_ssl_context
from pydantic import BaseModel

from simulator.config import Settings

log = logging.getLogger(__name__)

# Network sink limits.
QUEUE_MAXSIZE = 10_000  # events waiting to be sent; beyond this, new events are dropped
STOP_FLUSH_TIMEOUT_SECONDS = 5.0  # on shutdown, how long to wait for the queue to drain
# Topics the simulator creates if missing (Kafka auto-create is off in the team's setup).
# Matches kafka-init in docker-compose.agents.yml: 1 partition, replication factor 1.
TOPIC_PARTITIONS = 1
TOPIC_REPLICATION_FACTOR = 1


@dataclass(frozen=True)
class Envelope:
    """One outbound event plus its routing metadata."""

    key: str  # partition key: vehicleId for ambulance events, hospitalId for ADT
    event: BaseModel
    headers: dict[str, str]  # correlationId, eventId, timestamp (CLAUDE.md 3)


def build_headers(
    event_id: str, sim_time: datetime, correlation_id: str | None = None
) -> dict[str, str]:
    """Kafka headers for an event.

    timestamp is the SIM time (not wall time) as ISO 8601 UTC with a trailing "Z", so the
    platform's freshness rules work under speed-up. A new chain's correlationId is its own id.
    """
    return {
        "correlationId": correlation_id or event_id,
        "eventId": event_id,
        "timestamp": sim_time.astimezone(UTC).isoformat().replace("+00:00", "Z"),
    }


class EventSink(Protocol):
    def publish(self, envelope: Envelope) -> None:
        """Hand off an event. Must not block or raise on transient network errors."""
        ...

    async def start(self) -> None: ...

    async def stop(self) -> None:
        """Flush what's pending, then close connections."""
        ...


class InMemorySink:
    """For tests: records everything published, in order."""

    def __init__(self) -> None:
        self.envelopes: list[Envelope] = []

    def publish(self, envelope: Envelope) -> None:
        self.envelopes.append(envelope)

    @property
    def events(self) -> list[BaseModel]:
        return [e.event for e in self.envelopes]

    def clear(self) -> None:
        self.envelopes.clear()

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass


class LogSink:
    """Writes each event as one structured JSON log line. Default when Kafka is not configured."""

    def __init__(self, stream: str) -> None:
        self.stream = stream  # "ambulance" or "adt", used in the log record

    def publish(self, envelope: Envelope) -> None:
        """Log one record with stream, key, headers and the event body as structured fields
        (the app's JSON formatter writes them as one JSON object per line)."""
        log.info(
            "event",
            extra={
                "stream": self.stream,
                "key": envelope.key,
                "headers": envelope.headers,
                "event": envelope.event.model_dump(mode="json", by_alias=True),
            },
        )

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass


class KafkaSink:
    """aiokafka producer. publish() only queues; a background task sends, in order."""

    def __init__(self, settings: Settings, topic: str) -> None:
        self.settings = settings
        self.topic = topic
        self._queue: asyncio.Queue[Envelope] = asyncio.Queue(maxsize=QUEUE_MAXSIZE)
        self._producer: AIOKafkaProducer | None = None
        self._task: asyncio.Task[None] | None = None
        self.sent = 0
        self.dropped = 0  # queue full
        self.failed = 0  # Kafka rejected or unreachable

    def _connection_args(self) -> dict[str, object]:
        ssl = self.settings.kafka_security_protocol == "SSL"
        return {
            "bootstrap_servers": self.settings.kafka_bootstrap_servers,
            "security_protocol": self.settings.kafka_security_protocol,
            "ssl_context": create_ssl_context() if ssl else None,
        }

    def publish(self, envelope: Envelope) -> None:
        try:
            self._queue.put_nowait(envelope)
        except asyncio.QueueFull:
            self.dropped += 1
            log.warning("kafka_queue_full", extra={"topic": self.topic, "dropped": self.dropped})

    async def start(self) -> None:
        """Create the topic if missing, then start the producer and the send task. Raises if
        Kafka is unreachable, so a misconfigured simulator fails at start-up."""
        await self._ensure_topic()
        self._producer = AIOKafkaProducer(acks="all", **self._connection_args())
        await self._producer.start()
        self._task = asyncio.create_task(self._drain())
        log.info("kafka sink started", extra={"topic": self.topic})

    async def _ensure_topic(self) -> None:
        admin = AIOKafkaAdminClient(**self._connection_args())
        await admin.start()
        try:
            if self.topic in await admin.list_topics():
                return
            response = await admin.create_topics(
                [NewTopic(self.topic, TOPIC_PARTITIONS, TOPIC_REPLICATION_FACTOR)]
            )
            # create_topics doesn't raise per topic: check each (topic, error_code, ...) entry.
            for entry in response.topic_errors:
                code = entry[1]
                if code not in (0, TopicAlreadyExistsError.errno):
                    raise RuntimeError(f"could not create topic {entry[0]}: {entry}")
            log.info("kafka topic created", extra={"topic": self.topic})
        finally:
            await admin.close()

    async def _drain(self) -> None:
        assert self._producer is not None
        while True:
            envelope = await self._queue.get()
            try:
                await self._producer.send_and_wait(
                    self.topic,
                    value=envelope.event.model_dump_json(by_alias=True).encode(),
                    key=envelope.key.encode(),
                    headers=[(k, v.encode()) for k, v in envelope.headers.items()],
                )
                self.sent += 1
            except Exception:
                self.failed += 1
                log.exception("kafka_send_failed", extra={"topic": self.topic, "key": envelope.key})
            finally:
                self._queue.task_done()

    async def stop(self) -> None:
        """Wait up to STOP_FLUSH_TIMEOUT_SECONDS for queued events, then close."""
        if self._task is not None:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._queue.join(), STOP_FLUSH_TIMEOUT_SECONDS)
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        if self._producer is not None:
            await self._producer.stop()
        log.info(
            "kafka sink stopped",
            extra={
                "topic": self.topic,
                "sent": self.sent,
                "failed": self.failed,
                "dropped": self.dropped,
                "unsent": self._queue.qsize(),
            },
        )


class HttpSink:
    """POST each ADT event to the hospital's Capacity Agent (ADT_SINK=http). Milestone 7."""

    def __init__(self, url_template: str) -> None:
        self.url_template = url_template  # e.g. "http://capacity-agent.{hospitalId}.svc/..."
        # TODO: self._queue, self._client (httpx.AsyncClient), self._task

    def publish(self, envelope: Envelope) -> None:
        """TODO: queue.put_nowait(envelope)."""
        raise NotImplementedError

    async def start(self) -> None:
        """TODO: create httpx.AsyncClient(timeout=...), spawn _drain."""
        raise NotImplementedError

    async def _drain(self) -> None:
        """TODO: url = url_template.format(hospitalId=env.key); POST JSON with the headers as
        HTTP headers (X-Correlation-Id, X-Event-Id ...). Retry a couple of times, then log."""
        raise NotImplementedError

    async def stop(self) -> None:
        """TODO: drain with timeout, cancel task, close client."""
        raise NotImplementedError


def make_sinks(settings: Settings) -> tuple[EventSink, EventSink]:
    """Choose (ambulance_sink, adt_sink) from settings (CLAUDE.md 9).

    ambulance: Kafka if KAFKA_BOOTSTRAP_SERVERS is set, else the log.
    adt: by ADT_SINK. `http` needs ADT_HTTP_URL_TEMPLATE and `kafka` needs
    KAFKA_BOOTSTRAP_SERVERS, otherwise ValueError (fail at start-up, not on the first event).
    """
    ambulance: EventSink
    if settings.kafka_bootstrap_servers:
        ambulance = KafkaSink(settings, settings.ambulance_topic)
    else:
        ambulance = LogSink("ambulance")

    adt: EventSink
    if settings.adt_sink == "log":
        adt = LogSink("adt")
    elif settings.adt_sink == "http":
        if not settings.adt_http_url_template:
            raise ValueError("ADT_SINK=http needs ADT_HTTP_URL_TEMPLATE")
        adt = HttpSink(settings.adt_http_url_template)
    else:
        if not settings.kafka_bootstrap_servers:
            raise ValueError("ADT_SINK=kafka needs KAFKA_BOOTSTRAP_SERVERS")
        adt = KafkaSink(settings, settings.adt_topic)
    return ambulance, adt
