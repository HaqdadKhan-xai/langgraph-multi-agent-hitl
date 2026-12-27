import sqlite3

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from src import config
from src import agents
from src.state import TravelState


def _route_from_supervisor(state: TravelState) -> str:
    return state.get("next_agent", "finish")


def _route_after_weather(state: TravelState) -> str:
    return "weather_approval" if state.get("weather_alert") else "supervisor"


def _route_after_booking_approval(state: TravelState) -> str:
    return "execute_booking" if state.get("approval_status") == "approved" else "finalize_response"


def build_graph():
    workflow = StateGraph(TravelState)

    workflow.add_node("supervisor", agents.supervisor_node)
    workflow.add_node("weather_agent", agents.weather_agent_node)
    workflow.add_node("weather_approval", agents.weather_approval_node)
    workflow.add_node("bus_agent", agents.bus_agent_node)
    workflow.add_node("bus_selection", agents.bus_selection_node)
    workflow.add_node("hotel_agent", agents.hotel_agent_node)
    workflow.add_node("hotel_selection", agents.hotel_selection_node)
    workflow.add_node("itinerary_agent", agents.itinerary_agent_node)
    workflow.add_node("booking_prep", agents.booking_prep_node)
    workflow.add_node("human_approval", agents.human_approval_node)
    workflow.add_node("execute_booking", agents.execute_booking_node)
    workflow.add_node("finalize_response", agents.final_response_node)

    workflow.add_edge(START, "supervisor")
    workflow.add_conditional_edges(
        "supervisor",
        _route_from_supervisor,
        {
            "weather_agent": "weather_agent",
            "bus_agent": "bus_agent",
            "hotel_agent": "hotel_agent",
            "itinerary_agent": "itinerary_agent",
            "booking_prep": "booking_prep",
            "finish": END,
        },
    )

    workflow.add_conditional_edges(
        "weather_agent",
        _route_after_weather,
        {"weather_approval": "weather_approval", "supervisor": "supervisor"},
    )
    workflow.add_edge("weather_approval", "supervisor")

    workflow.add_edge("bus_agent", "bus_selection")
    workflow.add_edge("bus_selection", "supervisor")

    workflow.add_edge("hotel_agent", "hotel_selection")
    workflow.add_edge("hotel_selection", "supervisor")

    workflow.add_edge("itinerary_agent", "supervisor")

    workflow.add_edge("booking_prep", "human_approval")
    workflow.add_conditional_edges(
        "human_approval",
        _route_after_booking_approval,
        {"execute_booking": "execute_booking", "finalize_response": "finalize_response"},
    )
    workflow.add_edge("execute_booking", "finalize_response")
    workflow.add_edge("finalize_response", "supervisor")

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(config.CHECKPOINT_DB_PATH), check_same_thread=False)
    checkpointer = SqliteSaver(conn)

    return workflow.compile(checkpointer=checkpointer)


def get_pending_interrupt(graph, cfg):
    snapshot = graph.get_state(cfg)
    for task in snapshot.tasks:
        if task.interrupts:
            return task.interrupts[0].value
    return None


def delete_thread(graph, thread_id: str) -> None:
    """Delete all checkpoints for one thread only."""
    checkpointer = getattr(graph, "checkpointer", None)
    if checkpointer is not None and hasattr(checkpointer, "delete_thread"):
        checkpointer.delete_thread(thread_id)
        return

    conn = sqlite3.connect(str(config.CHECKPOINT_DB_PATH), check_same_thread=False)
    try:
        for table in ("writes", "checkpoints"):
            try:
                conn.execute(f"DELETE FROM {table} WHERE thread_id = ?", (thread_id,))
            except sqlite3.Error:
                pass
        conn.commit()
    finally:
        conn.close()


def make_initial_state(
    *,
    user_id: str,
    thread_id: str,
    origin: str,
    destination: str,
    travel_day: str,
    nights: int,
    passengers: int,
    preferred_slot: str,
    user_query: str = "",
) -> TravelState:
    return TravelState(
        user_id=user_id,
        thread_id=thread_id,
        user_query=user_query,
        origin=origin,
        destination=destination,
        travel_day=travel_day,
        travel_day_num=config.WEEKDAY_TO_NUM[travel_day],
        nights=nights,
        passengers=passengers,
        preferred_slot=preferred_slot,
        suggested_slot=None,
        selected_slot=None,
        weather_alert=False,
        user_override=False,
        weather_info=None,
        next_agent="",
        step_count=0,
        bus_results=None,
        selected_bus=None,
        hotel_results=None,
        selected_hotel=None,
        itinerary_plan=None,
        proposed_booking=None,
        approval_status=None,
        booking_confirmation=None,
        final_response=None,
        messages=[],
    )
