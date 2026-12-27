"""
LangGraph node implementations for the AI Pakistan Intercity Travel Booking System.

Groq (`ChatGroq`) is used ONLY inside `supervisor_node` and `itinerary_agent_node`,
each guarded by a deterministic rule-based fallback that fires whenever the Groq
call fails, times out, hits a 429, or returns invalid JSON.
"""
import json
import re
from typing import Optional, Any, Dict, List

from langgraph.types import interrupt

from src import config
from src import tools
from src.state import TravelState

try:
    from langchain_groq import ChatGroq
except ImportError:  # pragma: no cover - allows the fallback-only path to run
    ChatGroq = None


# --------------------------------------------------------------------------
# Groq helpers (shared by supervisor_node and itinerary_agent_node)
# --------------------------------------------------------------------------
LAST_GROQ_ERROR = ""


def _set_groq_error(message: str) -> None:
    global LAST_GROQ_ERROR
    text = str(message or "")
    if config.GROQ_API_KEY:
        text = text.replace(config.GROQ_API_KEY, "***")
    LAST_GROQ_ERROR = text[:500]


def _get_groq_llm():
    if not config.GROQ_API_KEY:
        _set_groq_error("GROQ_API_KEY not found. Check the .env file.")
        return None
    if ChatGroq is None:
        _set_groq_error("langchain_groq is not installed. Run pip install -r requirements.txt.")
        return None
    try:
        return ChatGroq(
            model=config.GROQ_MODEL,
            api_key=config.GROQ_API_KEY,
            temperature=config.GROQ_TEMPERATURE,
            timeout=config.GROQ_TIMEOUT_SECONDS,
            max_retries=config.GROQ_MAX_RETRIES,
            max_tokens=2048,
        )
    except Exception as e:
        _set_groq_error(f"{type(e).__name__}: {e}")
        return None


def _extract_json(text: str) -> Optional[dict]:
    """Best-effort extraction of a JSON object from an LLM response."""
    if not text:
        return None
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _call_groq_json(system_prompt: str, user_prompt: str) -> Optional[dict]:
    """Calls Groq and returns a parsed JSON dict, or None on ANY failure
    (missing/invalid key, timeout, rate-limit/429, invalid JSON, etc.).
    Callers MUST treat None as "use the deterministic fallback"."""
    _set_groq_error("")
    llm = _get_groq_llm()
    if llm is None:
        return None
    try:
        response = llm.invoke(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )
        content = response.content if hasattr(response, "content") else str(response)
        parsed = _extract_json(content)
        if parsed is None:
            _set_groq_error(
                "LLM responded but not in JSON format: "
                + str(content)[:200]
            )
        return parsed
    except Exception as e:
        _set_groq_error(f"{type(e).__name__}: {e}")
        return None


def _match_option(options: List[Dict[str, Any]], choice: Any, key: str):
    """Matches a resumed selection (an id string, or a plain index) back to
    one of the offered options."""
    if isinstance(choice, int) and 0 <= choice < len(options):
        return options[choice]
    for opt in options:
        if opt.get(key) == choice:
            return opt
    # Unknown id: select nothing. The supervisor will route back to the
    # search agent and the user will be asked again, instead of silently
    # booking the first option.
    return None


# --------------------------------------------------------------------------
# supervisor_node  (Groq call #1 of 2)
# --------------------------------------------------------------------------
SUPERVISOR_SYSTEM_PROMPT = (
    "You are the routing supervisor for a Pakistani intercity travel booking "
    "assistant built with LangGraph. Given a short JSON summary of workflow "
    "state, reply with ONLY a JSON object of the form "
    '{"next_agent": "<one of weather_agent|bus_agent|hotel_agent|itinerary_agent|'
    'booking_prep|finish>"}. No other text, no markdown fences.'
)


def _rule_based_next_agent(state: TravelState) -> str:
    """Deterministic fallback router used whenever Groq is unavailable, times
    out, hits a rate limit, or returns invalid JSON."""
    if not state.get("weather_info"):
        return "weather_agent"
    if not state.get("selected_bus"):
        return "bus_agent"
    if not state.get("selected_hotel"):
        return "hotel_agent"
    if not state.get("itinerary_plan"):
        return "itinerary_agent"
    if not state.get("proposed_booking") or state.get("approval_status") not in (
        "approved",
        "rejected",
    ):
        return "booking_prep"
    return "finish"


def _allowed_next_agents(state: TravelState) -> set:
    """Agents that are actually safe to run next, given the current state.

    The Groq supervisor may only choose from this set. Without this check a
    single wrong LLM answer could finish the trip before it starts, jump to
    booking_prep before a bus/hotel exists (crash), or re-run booking_prep
    after the booking is already confirmed (duplicate booking).
    Bus and hotel may run in either order, so the supervisor still has a
    real choice to make there.
    """
    if state.get("final_response"):
        return {"finish"}
    if not state.get("weather_info"):
        return {"weather_agent"}
    allowed = set()
    if not state.get("selected_bus") and state.get("selected_slot"):
        allowed.add("bus_agent")
    if not state.get("selected_hotel"):
        allowed.add("hotel_agent")
    if allowed:
        return allowed
    if not state.get("selected_bus"):
        # Weather done but no slot selected (approval still pending in a
        # recovered thread): re-check weather instead of searching buses
        # with slot=None.
        return {"weather_agent"}
    if not state.get("itinerary_plan"):
        return {"itinerary_agent"}
    if state.get("approval_status") in ("approved", "rejected"):
        return {"finish"}
    return {"booking_prep"}


def supervisor_node(state: TravelState) -> dict:
    step_count = state.get("step_count", 0) + 1

    if step_count > config.MAX_STEPS:
        return {
            "step_count": step_count,
            "next_agent": "finish",
            "final_response": (
                "Sorry - the planning workflow hit its safety step limit "
                f"({config.MAX_STEPS} supervisor steps) without completing. "
                "Please start a new trip request."
            ),
        }

    fallback_choice = _rule_based_next_agent(state)
    allowed = _allowed_next_agents(state)

    summary = {
        "weather_info_present": bool(state.get("weather_info")),
        "weather_alert": bool(state.get("weather_alert")),
        "selected_slot": state.get("selected_slot"),
        "selected_bus_present": bool(state.get("selected_bus")),
        "selected_hotel_present": bool(state.get("selected_hotel")),
        "itinerary_plan_present": bool(state.get("itinerary_plan")),
        "proposed_booking_present": bool(state.get("proposed_booking")),
        "approval_status": state.get("approval_status"),
        "final_response_present": bool(state.get("final_response")),
    }

    parsed = _call_groq_json(
        SUPERVISOR_SYSTEM_PROMPT,
        f"Workflow state summary: {json.dumps(summary)}\n"
        f"Rule-based suggestion (use this unless the state clearly disagrees): "
        f"{fallback_choice}",
    )

    # Groq may choose, but only from the agents that are safe right now.
    next_agent = fallback_choice if fallback_choice in allowed else sorted(allowed)[0]
    if parsed and parsed.get("next_agent") in allowed:
        next_agent = parsed["next_agent"]

    return {"step_count": step_count, "next_agent": next_agent}


# --------------------------------------------------------------------------
# Weather agent + Pause #1 (weather_approval)
# --------------------------------------------------------------------------
def weather_agent_node(state: TravelState) -> dict:
    weather_info = tools.get_weather(
        city=state["destination"],
        travel_day=state["travel_day"],
        preferred_slot=state["preferred_slot"],
    )

    # Only pause if there is actually a clear slot to switch to. If every
    # slot is rain, suggested_slot is None and pausing would offer
    # "Switch to None".
    weather_alert = bool(weather_info["rain_alert"] and weather_info["suggested_slot"])
    update: Dict[str, Any] = {
        "weather_info": weather_info,
        "weather_alert": weather_alert,
    }
    if weather_alert:
        update["suggested_slot"] = weather_info["suggested_slot"]
    else:
        update["selected_slot"] = state["preferred_slot"]
        update["suggested_slot"] = None
    return update


def weather_approval_node(state: TravelState) -> dict:
    decision = interrupt(
        {
            "type": "weather_approval",
            "city": state["destination"],
            "travel_day": state["travel_day"],
            "preferred_slot": state["preferred_slot"],
            "suggested_slot": state["suggested_slot"],
            "weather_slots": state["weather_info"]["slots"],
            "message": (
                f"Rain is expected in {state['destination']} during the "
                f"{state['preferred_slot']} slot on {state['travel_day']}. "
                f"Switch to {state['suggested_slot']}, or keep "
                f"{state['preferred_slot']} anyway?"
            ),
        }
    )
    if decision == "keep":
        return {"selected_slot": state["preferred_slot"], "user_override": True}
    # "switch" (and anything unexpected) takes the safe, clear slot.
    return {"selected_slot": state["suggested_slot"], "user_override": False}


# --------------------------------------------------------------------------
# Bus agent + Pause #2 (bus_selection)
# --------------------------------------------------------------------------
def bus_agent_node(state: TravelState) -> dict:
    bus_results = tools.search_buses(
        origin=state["origin"],
        destination=state["destination"],
        travel_day=state["travel_day"],
        slot=state["selected_slot"],
        passengers=state["passengers"],
    )
    return {"bus_results": bus_results}


def bus_selection_node(state: TravelState) -> dict:
    options = state.get("bus_results") or []
    choice = interrupt(
        {
            "type": "bus_selection",
            "message": "Please choose a bus for your trip.",
            "options": options,
        }
    )
    return {"selected_bus": _match_option(options, choice, key="bus_id")}


# --------------------------------------------------------------------------
# Hotel agent + Pause #3 (hotel_selection)
# --------------------------------------------------------------------------
def hotel_agent_node(state: TravelState) -> dict:
    hotel_results = tools.search_hotels(
        destination=state["destination"],
        nights=state["nights"],
        passengers=state["passengers"],
    )
    return {"hotel_results": hotel_results}


def hotel_selection_node(state: TravelState) -> dict:
    options = state.get("hotel_results") or []
    choice = interrupt(
        {
            "type": "hotel_selection",
            "message": "Please choose a hotel for your stay.",
            "options": options,
        }
    )
    return {"selected_hotel": _match_option(options, choice, key="hotel_id")}


# --------------------------------------------------------------------------
# itinerary_agent_node  (Groq call #2 of 2)
# --------------------------------------------------------------------------
ITINERARY_SYSTEM_PROMPT = (
    "You write short, practical day-by-day travel itineraries for intercity "
    "trips within Pakistan. Reply with ONLY a JSON object of the form "
    '{"itinerary": "<itinerary text>"}. No other text, no markdown fences. '
    "Do NOT write an intro line, start directly with Day 1. "
    "Use this EXACT format for every day, with no blank lines between bullets "
    "and exactly one blank line before each Day heading:\n"
    "Day 1: <origin> to <destination>\n"
    "\u2022 Bus: <operator and class, departure terminal and time, arrival "
    "terminal and time, fare only if given in the data>\n"
    "\u2022 Hotel: <hotel name, rating, price only if given in the data, check-in>\n"
    "\u2022 Weather: <condition, temperature and short tip from the data>\n"
    "\u2022 Sightseeing: <one short evening suggestion near the hotel>\n\n"
    "Day 2: <destination>\n"
    "\u2022 Breakfast: <local breakfast suggestion, never say included "
    "unless the hotel data says so>\n"
    "\u2022 Sightseeing: <2 or 3 famous places in one bullet>\n"
    "\u2022 Lunch: <local food suggestion>\n"
    "\u2022 Dinner: <local food suggestion>\n\n"
    "Last day heading is Day <total_days>: <destination> checkout, with "
    "Hotel check-out and a Note bullet saying the return journey is not "
    "included in this booking. "
    "Rules: every bullet starts with \u2022 then a label and colon, labels "
    "only from Bus, Hotel, Weather, Breakfast, Sightseeing, Lunch, Dinner, "
    "Note. No hyphen bullets, no numbering, no bold, no markdown, no extra "
    "headings, no Travel Tip section. Each day has 3 to 5 bullets, the last "
    "day has 2 or 3. Use only the exact bus, hotel and weather details "
    "given, never change times, names or prices, and never invent prices "
    "for food or sightseeing. The return journey is NOT booked, so never "
    "invent a return bus or fare. Keep each bullet to one or two short "
    "sentences in simple English."
)


def _clean_itinerary_format(text: str, state: TravelState) -> str:
    nights = state.get("nights", 1)
    intro = (
        f"Based on your query, I've created a {nights + 1}-day "
        f"{state['origin']} to {state['destination']} trip itinerary, "
        "including bus, hotel, and sightseeing."
    )
    cleaned: List[str] = []
    seen_day = False
    for raw in str(text or "").splitlines():
        line = raw.strip().replace("**", "").replace("__", "").strip()
        line = line.lstrip("#").strip()
        if not line:
            continue
        if line.lower().startswith("based on your query"):
            continue
        day_match = re.match(r"Day\s+(\d+)\s*[:\-]?\s*(.*)", line, re.IGNORECASE)
        if day_match:
            seen_day = True
            day_num = int(day_match.group(1))
            title = day_match.group(2).strip(" :-")
            if not title:
                if day_num == 1:
                    title = f"{state['origin']} to {state['destination']}"
                elif day_num == nights + 1:
                    title = f"{state['destination']} checkout"
                else:
                    title = state["destination"]
            if cleaned:
                cleaned.append("")
            cleaned.append(f"Day {day_num}: {title}")
            continue
        if not seen_day:
            continue
        is_bullet = line[:1] in ("\u2022", "-", "*", "\u2013")
        line = re.sub(r"^[\u2022\-*\u2013]\s*", "", line)
        line = re.sub(r"^\d+[.)]\s*", "", line).strip()
        if not line:
            continue
        if (
            not is_bullet
            and cleaned
            and cleaned[-1].startswith("\u2022")
            and line[:1].islower()
        ):
            cleaned[-1] = cleaned[-1] + " " + line
            continue
        label_match = re.match(r"([A-Za-z][A-Za-z ]{1,18}):\s*(.*)", line)
        if label_match:
            label = label_match.group(1).strip().title()
            line = f"{label}: {label_match.group(2).strip()}"
        cleaned.append(f"\u2022 {line}")
    if not cleaned:
        return ""
    return intro + "\n\n" + "\n".join(cleaned)


def _deterministic_itinerary(state: TravelState) -> str:
    bus = state.get("selected_bus") or {}
    hotel = state.get("selected_hotel") or {}
    weather = state.get("weather_info") or {}
    slot = state.get("selected_slot") or state.get("preferred_slot")
    nights = state.get("nights", 1)

    lines = [
        f"Based on your query, I've created a {nights + 1}-day "
        f"{state['origin']} to {state['destination']} trip itinerary, "
        "including bus, hotel, and sightseeing.",
        "",
        f"Day 1: {state['origin']} to {state['destination']}",
        f"\u2022 Bus: Depart {state['origin']} from "
        f"{bus.get('origin_terminal', 'the bus terminal')} at "
        f"{bus.get('departure_time', 'N/A')} via "
        f"{bus.get('operator', 'your chosen operator')} "
        f"({bus.get('bus_class', '')}), arrive {state['destination']} at "
        f"{bus.get('destination_terminal', 'the bus terminal')} around "
        f"{bus.get('arrival_time', 'N/A')}"
        f"{' (next day)' if bus.get('arrival_next_day') else ''}.",
        f"\u2022 Hotel: Check in at {hotel.get('name', 'your selected hotel')} "
        f"({hotel.get('rating', 'N/A')}* rating).",
    ]

    slots_weather = weather.get("slots", {})
    if slots_weather and slot in slots_weather:
        w = slots_weather[slot]
        lines.append(
            f"\u2022 Weather: {w.get('condition', 'N/A')}, "
            f"{w.get('temp_c', 'N/A')}C. {w.get('travel_tip', '')}"
        )

    if state.get("user_override"):
        lines.append(
            f"\u2022 Note: You chose to keep the {slot} slot despite the "
            f"earlier rain warning for {state['destination']}, travel with "
            "extra caution."
        )

    for day_num in range(2, nights + 1):
        lines.append("")
        lines.append(f"Day {day_num}: {state['destination']}")
        lines.append(
            f"\u2022 Sightseeing: Free day to explore {state['destination']}."
        )
        lines.append(
            f"\u2022 Hotel: Overnight at {hotel.get('name', 'your hotel')}."
        )

    lines.append("")
    lines.append(f"Day {nights + 1}: {state['destination']} checkout")
    lines.append(
        f"\u2022 Hotel: Check out of {hotel.get('name', 'your hotel')}."
    )
    lines.append(
        f"\u2022 Note: The return journey to {state['origin']} is not "
        "included in this booking."
    )

    return "\n".join(lines)


def itinerary_agent_node(state: TravelState) -> dict:
    fallback_text = _deterministic_itinerary(state)

    slot = state.get("selected_slot") or state.get("preferred_slot")
    prompt_payload = {
        "origin": state["origin"],
        "destination": state["destination"],
        "travel_day": state["travel_day"],
        "nights": state["nights"],
        "total_days": state["nights"] + 1,
        "selected_slot": slot,
        "bus": state.get("selected_bus"),
        "hotel": state.get("selected_hotel"),
        "weather": (state.get("weather_info") or {}).get("slots", {}).get(slot, {}),
        "user_query": state.get("user_query", ""),
    }

    parsed = _call_groq_json(
        ITINERARY_SYSTEM_PROMPT, f"Trip details: {json.dumps(prompt_payload)}"
    )

    itinerary_text = fallback_text
    source = "fallback"
    if parsed and isinstance(parsed.get("itinerary"), str) and parsed["itinerary"].strip():
        cleaned = _clean_itinerary_format(parsed["itinerary"], state)
        if "Day 1:" in cleaned:
            itinerary_text = cleaned
            source = "llm"
        elif not LAST_GROQ_ERROR:
            _set_groq_error("LLM responded but not in the Day 1 format.")
    elif parsed and not LAST_GROQ_ERROR:
        _set_groq_error("LLM responded but it did not contain an itinerary field.")

    return {
        "itinerary_plan": itinerary_text,
        "itinerary_source": source,
        "groq_error": "" if source == "llm" else LAST_GROQ_ERROR,
    }


# --------------------------------------------------------------------------
# booking_prep_node
# --------------------------------------------------------------------------
def booking_prep_node(state: TravelState) -> dict:
    bus = state.get("selected_bus")
    hotel = state.get("selected_hotel")
    if not bus or not hotel:
        # Supervisor validation should prevent this; never crash on it.
        return {}
    bus_total = bus["fare_pkr"] * state["passengers"]
    hotel_total = hotel["total_cost_pkr"]
    grand_total = bus_total + hotel_total

    proposed_booking = {
        "origin": state["origin"],
        "destination": state["destination"],
        "travel_day": state["travel_day"],
        "travel_day_num": state["travel_day_num"],
        "passengers": state["passengers"],
        "nights": state["nights"],
        "selected_slot": state.get("selected_slot"),
        "bus": bus,
        "hotel": hotel,
        "bus_total_pkr": bus_total,
        "hotel_total_pkr": hotel_total,
        "grand_total_pkr": grand_total,
        "grand_total_display": tools.format_pkr(grand_total),
    }
    return {"proposed_booking": proposed_booking, "approval_status": "pending"}


# --------------------------------------------------------------------------
# human_approval_node  -- Pause #4 (main HITL, right before confirm_booking)
# --------------------------------------------------------------------------
def human_approval_node(state: TravelState) -> dict:
    decision = interrupt(
        {
            "type": "booking_approval",
            "message": "Please review and approve or reject this booking.",
            "proposed_booking": state["proposed_booking"],
        }
    )
    status = "approved" if decision == "approve" else "rejected"
    return {"approval_status": status}


def execute_booking_node(state: TravelState) -> dict:
    if state.get("approval_status") == "approved":
        confirmation = tools.confirm_booking(
            user_id=state["user_id"],
            proposed_booking=state["proposed_booking"],
            thread_id=state.get("thread_id"),
        )
        return {"booking_confirmation": confirmation}
    return {
        "booking_confirmation": {
            "status": "CANCELLED",
            "reason": "User rejected the proposed booking.",
        }
    }


def final_response_node(state: TravelState) -> dict:
    confirmation = state.get("booking_confirmation") or {}

    weather_note = ""
    if state.get("user_override"):
        kept_slot = state.get("selected_slot") or state.get("preferred_slot")
        weather_note = (
            f"\nWeather Note: you chose to keep the {kept_slot} slot in "
            f"{state['destination']} despite the earlier rain warning for "
            f"{state['travel_day']} — travel with extra caution.\n"
        )

    if confirmation.get("status") == "CONFIRMED":
        booking = state["proposed_booking"]
        text = (
            f"Booking Confirmed! ID: {confirmation['booking_id']}\n\n"
            f"{state['origin']} -> {state['destination']}, {state['travel_day']} "
            f"({booking['selected_slot']} departure), {state['passengers']} passenger(s), "
            f"{state['nights']} night(s).\n"
            f"{weather_note}\n"
            f"Bus: {booking['bus']['operator']} ({booking['bus']['bus_class']}) - "
            f"{tools.format_pkr(booking['bus_total_pkr'])}\n"
            f"Hotel: {booking['hotel']['name']} - {tools.format_pkr(booking['hotel_total_pkr'])}\n"
            f"Total: {booking['grand_total_display']}\n\n"
            f"Itinerary:\n{state.get('itinerary_plan', '')}"
        )
    else:
        text = "Booking was rejected / cancelled. No booking was saved."
        if not confirmation:
            confirmation = {
                "status": "CANCELLED",
                "reason": "User rejected the proposed booking.",
            }
    return {"final_response": text, "booking_confirmation": confirmation}
