"""Settings for this service. Only this file and service.py differ between the folders."""
import os

AGENT = "rag-service"
AI_DB_URL = os.getenv("AI_DB_URL")        # central-db, schema "ai" (unset = placeholder answers)
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"   # 384-dimension vectors, runs on CPU
S3_BUCKET = os.getenv("S3_BUCKET")        # unset = read the policies/ folder in the image
S3_PREFIX = os.getenv("S3_PREFIX", "policies/")

PING_REQUESTS_TOPIC = "hrc.ping.requests"
PING_REPLIES_TOPIC = "hrc.ping.replies"
