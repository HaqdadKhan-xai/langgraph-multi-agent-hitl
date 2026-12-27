import json

from langgraph.types import Command

from src.graph import build_graph, make_initial_state, get_pending_interrupt


def _print_interrupt(payload: dict) -> None:
    print("\n--- PAUSED (human input required) ---")
    print(f"type: {payload.get('type')}")
    print(f"message: {payload.get('message')}")
    if payload.get("options"):
        for i, opt in enumerate(payload["options"]):
            print(f"  [{i}] {json.dumps(opt)}")
    print("--------------------------------------\n")


def _auto_resume_value(payload: dict, final_decision: str):
    itype = payload.get("type")
    if itype == "weather_approval":
        return "switch"
    if itype == "bus_selection":
        options = payload.get("options") or []
        return options[0]["bus_id"] if options else 0
    if itype == "hotel_selection":
        options = payload.get("options") or []
        return options[0]["hotel_id"] if options else 0
    if itype == "booking_approval":
        return final_decision
    raise ValueError(f"Unknown interrupt type: {itype}")


def run_thread(graph, thread_id: str, final_decision: str) -> None:
    print(f"\n=========== THREAD: {thread_id} (final decision: {final_decision}) ===========")
    cfg = {"configurable": {"thread_id": thread_id}}

    state = make_initial_state(
        user_id="demo_user",
        thread_id=thread_id,
        origin="Lahore",
        destination="Multan",
        travel_day="Friday",
        nights=2,
        passengers=2,
        preferred_slot="morning",
        user_query="Plan my Lahore to Multan trip.",
    )

    result = graph.invoke(state, config=cfg)

    while True:
        payload = get_pending_interrupt(graph, cfg)
        if payload is None:
            break
        _print_interrupt(payload)
        resume_value = _auto_resume_value(payload, final_decision)
        print(f"Resuming thread '{thread_id}' with: {resume_value!r}")
        result = graph.invoke(Command(resume=resume_value), config=cfg)

    print("\n=== FINAL RESPONSE ===")
    print(result.get("final_response"))
    print("=======================\n")


def main():
    graph = build_graph()

    run_thread(graph, thread_id="cli-demo-thread-approve", final_decision="approve")

    run_thread(graph, thread_id="cli-demo-thread-reject", final_decision="reject")


if __name__ == "__main__":
    main()
