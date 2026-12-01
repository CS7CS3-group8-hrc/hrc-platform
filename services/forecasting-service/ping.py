"""Answers pings sent through central's POST /api/ping (same contract as services/hospital)."""
import config
from event import Event


class PingService:
    def __init__(self, service):
        self.service = service

    def handle(self, event):
        """Returns the reply Event, or None if the ping is not for this service.

        These services are regional, so they answer for any hospital and echo its id back."""
        if event.payload.get("target") != config.AGENT:
            return None
        try:
            # Central only returns HTTP 200 for "PingSaved", so that name is used here too.
            status, message = "PingSaved", self.service.answer(event.payload.get("text", "hello"))
        except Exception as exc:
            status, message = "PingFailed", str(exc)

        print(f"[{config.AGENT}] {event.correlationId}: {status} '{message}'", flush=True)
        return Event(type=status, hospitalId=event.hospitalId, correlationId=event.correlationId,
                     payload={"agent": config.AGENT, "message": message})
