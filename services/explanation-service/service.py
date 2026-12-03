"""Explanation: asks the RAG service (HTTP) for the matching policies, then asks the LLM (vLLM) to answer
using only those policies, and returns the answer with the policy ids it was based on."""
import json
import urllib.request

import config


def post(url, body, timeout):
    req = urllib.request.Request(url, data=body.encode(), method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def ask_llm(prompt):
    """Send one prompt to vLLM's OpenAI-compatible API and return the answer text."""
    payload = {"model": config.VLLM_MODEL, "max_tokens": 20,       # short: a CPU-only vLLM writes ~6 tokens/s
               "messages": [{"role": "system", "content": "Answer directly. Do not repeat the question."},
                            {"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        f"{config.VLLM_URL}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {config.VLLM_API_KEY}"},
    )
    with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT) as resp:
        return json.load(resp)["choices"][0]["message"]["content"]


def build_prompt(question, policies):
    context = "\n".join(f"[{p['policy_id']}] {p['text']}" for p in policies) or "No policy found."
    return (f"Policies:\n{context}\n\nUsing only these policies, answer in at most 15 words "
            f"and name the policy id: {question}")


def cited(policies):
    return list(dict.fromkeys(p["policy_id"] for p in policies))   # unique ids, in order


class Service:
    HELLO_TOPICS = []

    def __init__(self, bus):
        self.bus = bus

    def policies(self, text):
        try:
            return post(config.RAG_URL, text, timeout=2)["passages"]
        except Exception as exc:              # still answer without policies if RAG is down
            print(f"[{config.AGENT}] RAG not reachable: {exc}", flush=True)
            return []

    def answer(self, text):
        policies = self.policies(text)
        answer = ask_llm(build_prompt(text, policies))
        return f"{answer} (sources: {', '.join(cited(policies)) or 'none'})"

    def http(self, path, text):
        policies = self.policies(text)
        try:
            llm = ask_llm(build_prompt(text, policies))
        except Exception as exc:              # still answer when vLLM is not running
            llm = f"LLM not reachable: {exc}"
        return 200, {"service": config.AGENT, "received": text, "reply": f"hit {config.AGENT}",
                     "llm": llm, "citations": cited(policies)}
