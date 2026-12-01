import json
import urllib.request

import config


def ask_llm(prompt):
    """Send one prompt to vLLM's OpenAI-compatible API and return the answer text."""
    payload = {"model": config.VLLM_MODEL, "messages": [{"role": "user", "content": prompt}], "max_tokens": 20}
    req = urllib.request.Request(
        f"{config.VLLM_URL}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer local"},
    )
    with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT) as resp:
        return json.load(resp)["choices"][0]["message"]["content"]


class Service:
    HELLO_TOPICS = []

    def __init__(self, bus):
        self.bus = bus

    def answer(self, text):
        return ask_llm(f"Reply to '{text}' in 5 words.")

    def http(self, path, text):
        try:
            llm = self.answer(text)
        except Exception as exc:                 # still answer when vLLM is not running
            llm = f"LLM not reachable: {exc}"
        return 200, {"service": config.AGENT, "received": text, "reply": f"hit {config.AGENT}", "llm": llm}
