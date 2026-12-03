"""Settings for this service. Only this file and service.py differ between the folders."""
import os

AGENT = "forecasting-service"
AI_DB_URL = os.getenv("AI_DB_URL")        # central-db, schema "ai" (unset = placeholder answers)

PING_REQUESTS_TOPIC = "hrc.ping.requests"
PING_REPLIES_TOPIC = "hrc.ping.replies"
