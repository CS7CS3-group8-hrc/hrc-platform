"""Settings for this service. Only this file and service.py differ between the folders."""
import os

AGENT = "allocation-coordinator"
RAG_URL = os.getenv("RAG_URL", "http://rag-service:8080")
EXPLANATION_URL = os.getenv("EXPLANATION_URL", "http://explanation-service:8080")

PING_REQUESTS_TOPIC = "hrc.ping.requests"
PING_REPLIES_TOPIC = "hrc.ping.replies"
