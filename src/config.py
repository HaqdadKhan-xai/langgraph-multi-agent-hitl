import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

load_dotenv(BASE_DIR / ".env")


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


MOCK_BUSES_PATH = DATA_DIR / "mock_buses.json"
MOCK_HOTELS_PATH = DATA_DIR / "mock_hotels.json"
MOCK_WEATHER_PATH = DATA_DIR / "mock_weather.json"
CHECKPOINT_DB_PATH = DATA_DIR / "checkpoints.sqlite"
BOOKINGS_DEMO_PATH = DATA_DIR / "bookings_demo.json"

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
RETIRED_GROQ_MODELS = {"llama-3.3-70b-versatile", "llama-3.1-8b-instant"}
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
if GROQ_MODEL in RETIRED_GROQ_MODELS:
    GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_TEMPERATURE = _env_float("GROQ_TEMPERATURE", 0.2)
GROQ_TIMEOUT_SECONDS = _env_float("GROQ_TIMEOUT_SECONDS", 12)
GROQ_MAX_RETRIES = _env_int("GROQ_MAX_RETRIES", 0)

CITIES = ["Multan", "Lahore", "Faisalabad", "Islamabad"]
SLOTS = ["morning", "afternoon", "night"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_TO_NUM = {day: i + 1 for i, day in enumerate(WEEKDAYS)}

MAX_STEPS = 14

VALID_NEXT_AGENTS = [
    "weather_agent",
    "bus_agent",
    "hotel_agent",
    "itinerary_agent",
    "booking_prep",
    "finish",
]
