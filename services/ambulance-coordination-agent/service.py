import uuid

import config
from kafka_bus import REPLIES_TOPIC, REQUESTS_TOPIC


class Service:
    HELLO_TOPICS = [REPLIES_TOPIC]

    def __init__(self, bus):
        self.bus = bus

    # Agent loop: perceive -> decide -> act. Real rules go in decide() later.
    def perceive(self, text):
        return text

    def decide(self, observation):
        # Build the message to hand to the Allocation Coordinator (via Kafka, not HTTP).
        return {"id": str(uuid.uuid4()), "from": config.AGENT, "text": observation}

    def act(self, decision):
        self.bus.publish(REQUESTS_TOPIC, decision, key=decision["id"])
        return decision

    def answer(self, text):
        sent = self.act(self.decide(self.perceive(text)))
        return f"hit {config.AGENT}, sent to allocation-coordinator as {sent['id']}"

    def http(self, path, text):
        sent = self.act(self.decide(self.perceive(text)))
        return 202, {"agent": config.AGENT, "received": text, "status": "published to Kafka",
                     "topic": REQUESTS_TOPIC, "correlation_id": sent["id"]}

    def on_hello(self, message):
        """Runs for every message on the replies topic; only react to replies addressed to us."""
        if message.get("to") == config.AGENT:
            print(f"[{config.AGENT}] CONSUMED reply: {message}", flush=True)
