"""Entry point: HTTP on 8080, metrics on 9100, Kafka in a background thread."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

import config
import metrics
from event import Event
from kafka_bus import Bus
from ping import PingService
from service import Service

bus = Bus(config.AGENT)
service = Service(bus)
pings = PingService(service)


def on_message(topic, data):
    if topic != config.PING_REQUESTS_TOPIC:
        return service.on_hello(data)
    reply = pings.handle(Event.from_dict(data))
    if reply:
        bus.publish(config.PING_REPLIES_TOPIC, reply.to_dict(), key=reply.hospitalId)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        text = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode() or "hello"
        try:
            status, body = service.http(self.path, text)
        except ValueError as exc:                # bad input, e.g. the body is not valid JSON
            status, body = 400, {"agent": config.AGENT, "error": str(exc)}
        except Exception as exc:                 # Kafka or another service is down
            status, body = 503, {"agent": config.AGENT, "error": str(exc)}
        out = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def log_request(self, code="-", size="-"):
        metrics.HTTP_REQUESTS.labels(config.AGENT, str(code)).inc()
        super().log_request(code, size)

    do_GET = do_POST


if __name__ == "__main__":
    bus.subscribe([config.PING_REQUESTS_TOPIC, *service.HELLO_TOPICS], on_message)
    metrics.start()
    print(f"{config.AGENT} listening on port 8080", flush=True)
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
