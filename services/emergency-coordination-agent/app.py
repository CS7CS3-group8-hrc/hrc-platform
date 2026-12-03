"""Entry point (same file in every service): FastAPI on 8080, metrics on 9100, Kafka in a background thread."""
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

import config
import metrics
from event import Event
from kafka_bus import Bus
from ping import PingService
from service import Service

bus = Bus(config.AGENT)
service = Service(bus)
pings = PingService(service)
app = FastAPI(title=config.AGENT)          # API docs at /docs


def on_message(topic, data):
    if topic != config.PING_REQUESTS_TOPIC:   # agent-to-agent hello messages
        return service.on_hello(data)
    reply = pings.handle(Event.from_dict(data))
    if reply:
        bus.publish(config.PING_REPLIES_TOPIC, reply.to_dict(), key=reply.hospitalId)


@app.api_route("/{path:path}", methods=["GET", "POST"])
async def handle(path: str, request: Request):
    text = (await request.body()).decode() or "hello"
    try:
        status, body = await run_in_threadpool(service.http, "/" + path, text)
    except ValueError as exc:                # bad input, e.g. the body is not valid JSON
        status, body = 400, {"agent": config.AGENT, "error": str(exc)}
    except Exception as exc:                 # a database or another service is down
        status, body = 503, {"agent": config.AGENT, "error": str(exc)}
    metrics.HTTP_REQUESTS.labels(config.AGENT, str(status)).inc()
    return JSONResponse(body, status_code=status)


if __name__ == "__main__":
    bus.subscribe([config.PING_REQUESTS_TOPIC, *service.HELLO_TOPICS], on_message)
    metrics.start()
    print(f"{config.AGENT} listening on port 8080", flush=True)
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="warning")
