import config


# Placeholder: later this embeds the question and searches pgvector / S3 policy documents.
def retrieve(question):
    return [{"policy_id": "POL-HELLO-001", "text": "Hello policy: every recommendation is approved by a person."}]


class Service:
    HELLO_TOPICS = []

    def __init__(self, bus):
        self.bus = bus

    def answer(self, text):
        passage = retrieve(text)[0]
        return f"[{passage['policy_id']}] {passage['text']}"

    def http(self, path, text):
        return 200, {"service": config.AGENT, "received": text, "reply": f"hit {config.AGENT}",
                     "passages": retrieve(text)}
