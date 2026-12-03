import json
import urllib.request
import uuid

import config
from kafka_bus import REPLIES_TOPIC, REQUESTS_TOPIC


def call(url, message):
    req = urllib.request.Request(url, data=message.encode(), method="POST")
    with urllib.request.urlopen(req, timeout=4.5) as resp:
        return json.load(resp)


class Service:
    HELLO_TOPICS = [REQUESTS_TOPIC]

    def __init__(self, bus):
        self.bus = bus

    # Agent loop: perceive -> decide -> act. Ranking and offers go in decide() later.
    def perceive(self, text):
        return text

    def decide(self, observation):
        # The Explanation service looks up the policies (RAG) and asks the LLM.
        try:
            answer = call(config.EXPLANATION_URL, observation)
            explanation, citations = answer["llm"], answer["citations"]
        except Exception as exc:
            explanation, citations = f"explanation not available: {exc}", []
        return {"reply": f"hit {config.AGENT}", "explanation": explanation, "citations": citations}

    def act(self, decision):
        return decision

    def answer(self, text):
        result = self.act(self.decide(self.perceive(text)))
        return f"hit {config.AGENT} | {result['explanation']} | cites {', '.join(result['citations']) or 'none'}"

    def http(self, path, text):
        return 200, {"agent": config.AGENT, "received": text, **self.act(self.decide(self.perceive(text)))}

    def on_hello(self, message):
        """Runs for every message on the requests topic: log it and publish a reply."""
        print(f"[{config.AGENT}] CONSUMED request: {message}", flush=True)
        self.bus.publish(REPLIES_TOPIC, {"id": str(uuid.uuid4()), "correlation_id": message["id"],
                                         "from": config.AGENT, "to": message["from"],
                                         "text": f"hit {config.AGENT}"}, key=message["id"])
