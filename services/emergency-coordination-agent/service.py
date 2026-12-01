import config


class Service:
    HELLO_TOPICS = []

    def __init__(self, bus):
        self.bus = bus

    # Agent loop: perceive -> decide -> act. Real rules and messaging go here later.
    def perceive(self, text):
        return text

    def decide(self, observation):
        return f"hit {config.AGENT}"

    def act(self, decision):
        return decision

    def answer(self, text):
        return self.act(self.decide(self.perceive(text)))

    def http(self, path, text):
        return 200, {"agent": config.AGENT, "received": text, "reply": self.answer(text)}
