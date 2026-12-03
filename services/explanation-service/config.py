"""Settings for this service. Only this file and service.py differ between the folders."""
import os

AGENT = "explanation-service"
VLLM_URL = os.getenv("VLLM_URL", "http://host.docker.internal:8010/v1")
VLLM_MODEL = os.getenv("VLLM_MODEL", "mlx-community/Qwen2.5-0.5B-Instruct-4bit")
VLLM_API_KEY = os.getenv("VLLM_API_KEY", "local")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "4"))   # seconds; central gives up on a ping after 5
RAG_URL = os.getenv("RAG_URL", "http://rag-service:8080")

PING_REQUESTS_TOPIC = "hrc.ping.requests"
PING_REPLIES_TOPIC = "hrc.ping.replies"
