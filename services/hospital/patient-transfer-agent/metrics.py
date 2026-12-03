"""Prometheus metrics for this agent. Our rule: metrics are served at /metrics on port 9100."""
from prometheus_client import start_http_server


def start(port=9100):
    start_http_server(port)
