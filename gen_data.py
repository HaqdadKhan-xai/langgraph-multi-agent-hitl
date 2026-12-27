import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

CITIES = ["Multan", "Lahore", "Faisalabad", "Islamabad"]
SLOTS = ["morning", "afternoon", "night"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

DEPARTURE_TIMES = {"morning": "07:00", "afternoon": "14:00", "night": "22:00"}

TERMINALS = {
    "Lahore": {
        "Daewoo Express": "Thokar Niaz Baig",
        "Faisal Movers": "Kalma Chowk",
        "Silk Line": "Thokar Niaz Baig",
    },
    "Multan": {
        "Daewoo Express": "Vehari Chowk",
        "Faisal Movers": "Vehari Chowk",
        "Silk Line": "Vehari Chowk",
    },
    "Islamabad": {
        "Daewoo Express": "Faizabad",
        "Faisal Movers": "Faizabad",
        "Silk Line": "Faizabad",
    },
    "Faisalabad": {
        "Daewoo Express": "Abdullah Pur",
        "Faisal Movers": "Abdullah Pur",
        "Silk Line": "Abdullah Pur",
    },
}

OPERATORS = [
    {"name": "Daewoo Express", "bus_class": "Executive", "rating": 4.8, "departure_offset_min": 0},
    {"name": "Faisal Movers", "bus_class": "Business", "rating": 4.7, "departure_offset_min": 30},
    {"name": "Silk Line", "bus_class": "Standard", "rating": 4.2, "departure_offset_min": 60},
]

ROUTES = {
    frozenset(["Lahore", "Faisalabad"]): {
        "duration_min": 120,
        "fare": {"Executive": 1500, "Business": 1200, "Standard": 800},
    },
    frozenset(["Lahore", "Multan"]): {
        "duration_min": 300,
        "fare": {"Executive": 3000, "Business": 2500, "Standard": 1800},
    },
    frozenset(["Lahore", "Islamabad"]): {
        "duration_min": 300,
        "fare": {"Executive": 3300, "Business": 2800, "Standard": 2000},
    },
    frozenset(["Multan", "Faisalabad"]): {
        "duration_min": 210,
        "fare": {"Executive": 2200, "Business": 1800, "Standard": 1200},
    },
    frozenset(["Multan", "Islamabad"]): {
        "duration_min": 450,
        "fare": {"Executive": 4800, "Business": 4000, "Standard": 3000},
    },
    frozenset(["Faisalabad", "Islamabad"]): {
        "duration_min": 240,
        "fare": {"Executive": 2600, "Business": 2200, "Standard": 1500},
    },
}


SEATS_CYCLE = [32, 8, 18, 6, 26, 14, 22, 4, 11]


def fmt_duration(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m"


def add_minutes(hhmm: str, minutes: int) -> str:
    h, m = (int(x) for x in hhmm.split(":"))
    total = h * 60 + m + minutes
    total %= 24 * 60
    return f"{total // 60:02d}:{total % 60:02d}"


def minutes_of(hhmm: str) -> int:
    h, m = (int(x) for x in hhmm.split(":"))
    return h * 60 + m


def gen_buses():
    buses = []
    seat_i = 0
    for origin in CITIES:
        for destination in CITIES:
            if origin == destination:
                continue
            route = ROUTES[frozenset([origin, destination])]
            duration_min = route["duration_min"]
            for slot in SLOTS:
                for op in OPERATORS:
                    dep = add_minutes(DEPARTURE_TIMES[slot], op["departure_offset_min"])
                    arr = add_minutes(dep, duration_min)
                    seats = SEATS_CYCLE[seat_i % len(SEATS_CYCLE)]
                    seat_i += 1
                    code = "".join(w[0] for w in op["name"].split())
                    bus_id = f"BUS-{origin[:3].upper()}-{destination[:3].upper()}-{slot[:3].upper()}-{code}"
                    buses.append(
                        {
                            "bus_id": bus_id,
                            "operator": op["name"],
                            "bus_class": op["bus_class"],
                            "origin": origin,
                            "destination": destination,
                            "origin_terminal": TERMINALS[origin][op["name"]],
                            "destination_terminal": TERMINALS[destination][op["name"]],
                            "slot": slot,
                            "departure_time": dep,
                            "arrival_time": arr,                                                    
                            "arrival_next_day": minutes_of(dep) + duration_min >= 24 * 60,
                            "rating": op["rating"],
                            "duration": fmt_duration(duration_min),
                            "fare_pkr": route["fare"][op["bus_class"]],
                            "seats_available": seats,
                        }
                    )
    return buses


HOTELS = {
    "Multan": [
        ("Multan Budget Lodge", "Budget", 4000, 3.1, ["WiFi", "AC"], 2),
        ("Multan Garden Hotel", "Mid-range", 8000, 4.0, ["WiFi", "AC", "Breakfast", "Parking"], 2),
        ("Multan Royal Suites", "Premium", 15000, 4.6, ["WiFi", "AC", "Breakfast", "Parking", "Pool", "Gym"], 3),
    ],
    "Lahore": [
        ("Lahore City Inn", "Budget", 5000, 3.3, ["WiFi", "AC"], 2),
        ("Lahore Heritage Hotel", "Mid-range", 10000, 4.1, ["WiFi", "AC", "Breakfast", "Parking"], 2),
        ("Lahore Skyline Suites", "Premium", 18000, 4.7, ["WiFi", "AC", "Breakfast", "Parking", "Pool", "Gym"], 3),
    ],
    "Faisalabad": [
        ("Faisalabad Comfort Inn", "Budget", 4500, 3.2, ["WiFi", "AC"], 2),
        ("Faisalabad Clock Tower Hotel", "Mid-range", 9000, 3.9, ["WiFi", "AC", "Breakfast", "Parking"], 2),
        ("Faisalabad Elite Suites", "Premium", 16000, 4.5, ["WiFi", "AC", "Breakfast", "Parking", "Pool", "Gym"], 3),
    ],
    "Islamabad": [
        ("Islamabad Margalla Inn", "Budget", 6000, 3.4, ["WiFi", "AC"], 2),
        ("Islamabad Capital Hotel", "Mid-range", 12000, 4.2, ["WiFi", "AC", "Breakfast", "Parking"], 2),
        ("Islamabad Diplomatic Suites", "Premium", 22000, 4.8, ["WiFi", "AC", "Breakfast", "Parking", "Pool", "Gym"], 3),
    ],
}


def gen_hotels():
    hotels = []
    for city, entries in HOTELS.items():
        for i, (name, tier, price, rating, amenities, capacity) in enumerate(entries, start=1):
            hotel_id = f"HTL-{city[:3].upper()}-{i:02d}"
            hotels.append(
                {
                    "hotel_id": hotel_id,
                    "name": name,
                    "city": city,
                    "tier": tier,
                    "price_per_night_pkr": price,
                    "rating": rating,
                    "amenities": amenities,
                    "max_guests_per_room": capacity,
                }
            )
    return hotels


BASE_TEMPS = {
    "Multan": {"morning": 26, "afternoon": 38, "night": 29},
    "Lahore": {"morning": 21, "afternoon": 32, "night": 24},
    "Faisalabad": {"morning": 22, "afternoon": 34, "night": 25},
    "Islamabad": {"morning": 17, "afternoon": 27, "night": 19},
}

CLEAR_TIPS = {
    "morning": "Clear skies and cool air — a good time to start the journey.",
    "afternoon": "Sunny and warm — carry water and wear light clothing.",
    "night": "Clear and calm — comfortable for overnight travel or check-in.",
}
RAIN_TIP = "Rain expected — roads may be slower, carry an umbrella and allow extra travel time."


def gen_weather():
    weather = {}
    for city in CITIES:
        weather[city] = {}
        for day in WEEKDAYS:
            day_data = {}
            for slot in SLOTS:
                is_rain = (day == "Friday" and slot == "morning") or (
                    day == "Sunday" and slot == "night"
                )
                if is_rain:
                    condition = "Rain"
                    temp = BASE_TEMPS[city][slot] - 5
                    tip = RAIN_TIP
                elif day in ("Monday", "Tuesday", "Wednesday", "Thursday", "Saturday"):
                    condition = "Sunny"
                    temp = BASE_TEMPS[city][slot]
                    tip = CLEAR_TIPS[slot]
                else:  # Friday/Sunday non-rain slots
                    condition = "Clear"
                    temp = BASE_TEMPS[city][slot]
                    tip = CLEAR_TIPS[slot]
                day_data[slot] = {
                    "condition": condition,
                    "temp_c": temp,
                    "travel_tip": tip,
                }
            weather[city][day] = day_data
    return weather


if __name__ == "__main__":
    buses = gen_buses()
    hotels = gen_hotels()
    weather = gen_weather()

    with open(DATA_DIR / "mock_buses.json", "w", encoding="utf-8") as f:
        json.dump(buses, f, indent=2, ensure_ascii=False)
    with open(DATA_DIR / "mock_hotels.json", "w", encoding="utf-8") as f:
        json.dump(hotels, f, indent=2, ensure_ascii=False)
    with open(DATA_DIR / "mock_weather.json", "w", encoding="utf-8") as f:
        json.dump(weather, f, indent=2, ensure_ascii=False)

    print(f"buses: {len(buses)} entries")
    print(f"hotels: {len(hotels)} entries")
    print("weather: ok")
