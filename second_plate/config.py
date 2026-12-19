"""Settings from .env."""
import os

from dotenv import load_dotenv

from second_plate.klaviyo.client import Klaviyo

load_dotenv()
DEMO_EMAIL = os.getenv("DEMO_EMAIL") or None
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def klaviyo_from_env():
    key = os.getenv("KLAVIYO_API_KEY")
    return Klaviyo(key) if key else None
