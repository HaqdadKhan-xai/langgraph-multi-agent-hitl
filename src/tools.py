import json
import math
import random
import string
from datetime import datetime
from typing import List, Dict, Any

from src import config


def _load_json(path) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def search_buses(
    origin: str,
    destination: str,
    travel_day: str,
    slot: str,
    passengers: int,
) -> List[Dict[str, Any]]:
    origin_key = (origin or "").strip().title()
    destination_key = (destination or "").strip().title()
    slot_key = (slot or "").strip().lower()
    passengers_safe = max(1, int(passengers or 1))

    all_buses = _load_json(config.MOCK_BUSES_PATH)
    route_buses = [
        b
        for b in all_buses
        if b["origin"] == origin_key
        and b["destination"] == destination_key
        and (not slot_key or b["slot"] == slot_key)
        and b["seats_available"] >= passengers_safe
    ]
    return route_buses


def search_hotels(destination: str, nights: int, passengers: int = 1) -> List[Dict[str, Any]]:
    destination_key = (destination or "").strip().title()
    all_hotels = _load_json(config.MOCK_HOTELS_PATH)
    city_hotels = [h for h in all_hotels if h["city"] == destination_key]
    results = []
    passengers_safe = max(1, int(passengers or 1))
    for h in city_hotels:
        capacity = max(1, int(h.get("max_guests_per_room", 2)))
        rooms = math.ceil(passengers_safe / capacity)
        enriched = dict(h)
        enriched["nights"] = nights
        enriched["rooms"] = rooms
        enriched["total_cost_pkr"] = h["price_per_night_pkr"] * nights * rooms
        results.append(enriched)
    return results


def get_weather(city: str, travel_day: str, preferred_slot: str) -> Dict[str, Any]:
    city_key = (city or "").strip().title()
    travel_day_key = (travel_day or "").strip().title()
    slot_key = (preferred_slot or "").strip().lower()

    all_weather = _load_json(config.MOCK_WEATHER_PATH)
    day_weather = all_weather.get(city_key, {}).get(travel_day_key)
    if day_weather is None:
        raise ValueError(f"No mock weather data for {city_key} on {travel_day_key}")
    if slot_key not in day_weather:
        raise ValueError(
            f"'{preferred_slot}' is not a valid slot for {city_key} on {travel_day_key} "
            f"(expected one of {list(day_weather.keys())})"
        )

    preferred_condition = day_weather[slot_key]["condition"]
    rain_alert = preferred_condition.lower() == "rain"

    suggested_slot = None
    if rain_alert:
        for candidate_slot in config.SLOTS:
            if day_weather[candidate_slot]["condition"].lower() != "rain":
                suggested_slot = candidate_slot
                break

    return {
        "city": city_key,
        "travel_day": travel_day_key,
        "preferred_slot": slot_key,
        "slots": day_weather,
        "rain_alert": rain_alert,
        "suggested_slot": suggested_slot,
    }


def confirm_booking(
    user_id: str,
    proposed_booking: Dict[str, Any] = None,
    thread_id: str = None,
) -> Dict[str, Any]:
    proposed_booking = proposed_booking if proposed_booking is not None else {}

    try:
        existing = _load_json(config.BOOKINGS_DEMO_PATH)
        if not isinstance(existing, list):
            existing = []
    except (FileNotFoundError, json.JSONDecodeError):
        existing = []

    if thread_id:
        for saved in existing:
            if saved.get("thread_id") == thread_id and saved.get("status") == "CONFIRMED":
                return saved

    existing_ids = {saved.get("booking_id") for saved in existing}
    booking_id = "PKB-" + "".join(random.choices(string.digits, k=6))
    while booking_id in existing_ids:
        booking_id = "PKB-" + "".join(random.choices(string.digits, k=6))

    confirmation = {
        "booking_id": booking_id,
        "user_id": user_id,
        "thread_id": thread_id,
        "status": "CONFIRMED",
        "confirmed_at": datetime.now().isoformat(timespec="seconds"),
        "booking": proposed_booking,
    }
    existing.append(confirmation)
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.BOOKINGS_DEMO_PATH, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)

    return confirmation


def format_pkr(amount: float) -> str:
    return f"PKR {amount:,.0f}"
