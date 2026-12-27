from typing import TypedDict, List, Dict, Optional, Any


class TravelState(TypedDict, total=False):
    user_id: str
    thread_id: str

    user_query: str
    origin: str
    destination: str
    travel_day: str
    travel_day_num: int
    nights: int
    passengers: int
    preferred_slot: str

    suggested_slot: Optional[str]
    selected_slot: Optional[str]
    weather_alert: bool
    user_override: bool
    weather_info: Optional[Dict[str, Any]]

    next_agent: str
    step_count: int

    bus_results: Optional[List[Dict[str, Any]]]
    selected_bus: Optional[Dict[str, Any]]
    hotel_results: Optional[List[Dict[str, Any]]]
    selected_hotel: Optional[Dict[str, Any]]

    itinerary_plan: Optional[str]
    itinerary_source: Optional[str]
    groq_error: Optional[str]
    proposed_booking: Optional[Dict[str, Any]]
    approval_status: Optional[str]
    booking_confirmation: Optional[Dict[str, Any]]
    final_response: Optional[str]

    messages: List[Dict[str, str]]
