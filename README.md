<div align="center">

# 🧭 LangGraph Multi-Agent HITL
### Supervisor Routing, Checkpointing & Human Approval
#### PK Travel Studio: AI Pakistan Intercity Travel Booking System

[Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
[LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-1C3C3C?style=for-the-badge)
[Groq](https://img.shields.io/badge/Groq-LLM-F55036?style=for-the-badge)
[Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
[SQLite](https://img.shields.io/badge/SQLite-Checkpointing-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
[HITL](https://img.shields.io/badge/HITL-4%20Pauses-orange?style=for-the-badge)
[Agents](https://img.shields.io/badge/Agents-5-blue?style=for-the-badge)
[Cities](https://img.shields.io/badge/Cities-4-green?style=for-the-badge)
[Team](https://img.shields.io/badge/Team-3%20Members-purple?style=for-the-badge)
[Status](https://img.shields.io/badge/Status-Research%20Project-success?style=for-the-badge)

**🌦 Weather &nbsp;•&nbsp; 🚌 Bus &nbsp;•&nbsp; 🏨 Hotel &nbsp;•&nbsp; 🗺 Itinerary &nbsp;•&nbsp; 🎯 Final Coordinator**

[👥 Team](#team) &nbsp;|&nbsp; [✨ Features](#features) &nbsp;|&nbsp; [🕸 Graph](#how-the-graph-works) &nbsp;|&nbsp; [⏸ Pauses](#human-in-the-loop-pauses) &nbsp;|&nbsp; [🚀 Run](#how-to-run) &nbsp;|&nbsp; [⚠️ Limitations](#limitations) &nbsp;|&nbsp; [🏁 Conclusion](#conclusion)

</div>

---

A team research project on multi-agent coordination with **LangGraph**, applied to intercity travel booking in Pakistan. A supervisor agent routes the flow between weather, bus, hotel and itinerary agents, while the user stays in control through **human-in-the-loop (HITL)** approvals.

We built a complete booking flow for **Lahore, Multan, Faisalabad and Islamabad** with **4 HITL pauses**, Groq-powered routing and itinerary generation, and SQLite checkpointing, so every trip is saved as a separate thread that can be reloaded, resumed or deleted.

> [!IMPORTANT]
> The graph never books on its own. It **pauses 4 times** and waits for the user's decision before continuing.

## 👥 Team

| Member | GitHub |
|---|---|
| Member 1 Name | [@username1](https://github.com/username1) |
| Member 2 Name | [@username2](https://github.com/username2) |
| Member 3 Name | [@username3](https://github.com/username3) |

## ✨ Features

| | Feature | What it does |
|---|---|---|
| 🧭 | **Supervisor pattern** | An LLM-based supervisor decides which agent runs next |
| ⏸ | **4 HITL pauses** | Weather approval, bus selection, hotel selection, booking approval |
| 🗄 | **Checkpointing** | Trip state saved in SQLite against a unique `thread_id` |
| 🧵 | **Thread management** | <kbd>➕ New Thread</kbd> <kbd>↻ Reload</kbd> <kbd>🗑 Delete This Thread</kbd> |
| 🗺 | **AI itinerary** | Day-by-day travel plan generated with Groq |
| 📍 | **Supported cities** | Lahore, Multan, Faisalabad and Islamabad |
| 🎫 | **Booking summary** | Bus ticket, hotel voucher, grand total, downloadable plan |

## 🤖 Meet the Agents

| Agent | Job |
|---|---|
| 🧭 **Supervisor** | Reads the state, sets `next_agent`, routes the flow |
| 🌦 **Weather Agent** | Checks the slot, raises a rain alert if needed |
| 🚌 **Bus Agent** | Searches buses for the route and selected slot |
| 🏨 **Hotel Agent** | Searches hotels at the destination |
| 🗺 **Itinerary Agent** | Writes the day-by-day plan with Groq |
| 🎯 **Final Coordinator** | Builds the proposed booking and final response |

## 🕸 How the Graph Works

```mermaid
flowchart TD
    START([START]) --> SUP[Supervisor]
    SUP -->|next_agent| W[Weather Agent]
    W -->|rain alert| WA{{Pause 1: Weather Approval}}
    W -->|weather clear| SUP
    WA -->|resume: switch / keep| SUP
    SUP --> B[Bus Agent]
    B --> BS{{Pause 2: Bus Selection}}
    BS -->|resume: bus_id| SUP
    SUP --> H[Hotel Agent]
    H --> HS{{Pause 3: Hotel Selection}}
    HS -->|resume: hotel_id| SUP
    SUP --> I[Itinerary Agent]
    I --> SUP
    SUP --> BP["Booking Prep (Final Coordinator)"]
    BP --> HA{{Pause 4: Booking Approval}}
    HA -->|resume: approve| EB[Execute Booking]
    HA -->|resume: reject| FR[Finalize Response]
    EB --> FR
    FR --> SUP
    SUP -->|finish| END([END])

    classDef supervisor fill:#FFF1EC,stroke:#FF6B6B,stroke-width:2px,color:#0F172A
    classDef agent fill:#EFF6FF,stroke:#0EA5E9,stroke-width:1.5px,color:#0F172A
    classDef pause fill:#FFFBEB,stroke:#F59E0B,stroke-width:2px,color:#78350F
    classDef done fill:#ECFDF5,stroke:#22C55E,stroke-width:2px,color:#065F46
    class SUP supervisor
    class W,B,H,I,BP,EB,FR agent
    class WA,BS,HS,HA pause
    class START,END done
```

1. 🧭 The graph starts at the **Supervisor**, which reads the current state and sets `next_agent`.
2. 🔀 Conditional edges route the flow to the selected agent.
3. 🔁 After every agent, control returns to the Supervisor, which decides the next step.
4. ⏸ Where a user decision is needed, the node calls `interrupt()` and the graph pauses. The state is saved in the SQLite checkpoint.
5. ▶️ When the user clicks a button, the app sends `Command(resume=...)` with the same `thread_id`, and the graph continues from exactly where it stopped.
6. 🏁 When the final response is ready, the Supervisor routes to `finish` and the graph ends.

<details>
<summary>👆 <b>Click to see how interrupt + resume works in code</b></summary>

<br>

**Graph side, `agents.py`: the node pauses and waits**

```python
decision = interrupt({
    "type": "weather_approval",
    "message": "Rain is expected. Switch slot, or keep it anyway?",
})
# graph is paused here, state saved in SQLite
if decision == "keep":
    return {"selected_slot": state["preferred_slot"], "user_override": True}
```

**App side, `app.py`: the button resumes the same thread**

```python
run_graph(graph, Command(resume="keep"), cfg)
# "keep" lands in the decision variable above,
# and the graph continues from the pause point
```

> [!TIP]
> The `thread_id` inside `cfg` is what tells LangGraph **which** paused thread to resume.

</details>

## ⏸ Human-in-the-Loop Pauses

| Pause | Node | User Decision | Resume Value |
|---|---|---|---|
| 🌦 1 | `weather_approval` | Switch slot or keep the rainy slot | `"switch"` / `"keep"` |
| 🚌 2 | `bus_selection` | Choose a bus | `bus_id` |
| 🏨 3 | `hotel_selection` | Choose a hotel | `hotel_id` |
| 🎯 4 | `human_approval` | Approve or reject the booking | `"approve"` / `"reject"` |

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| 🕸 Agent orchestration | LangGraph (`StateGraph`, conditional edges, `interrupt`) |
| ⚡ LLM | Groq (supervisor routing and itinerary generation) |
| 🧾 State | `TravelState` TypedDict |
| 🗄 Persistence | SQLite via `SqliteSaver` checkpointer |
| 🎨 Frontend | Streamlit |
| 📦 Data | Local mock JSON files for buses, hotels and weather |

<details>
<summary>📁 <b>Click to see the project structure</b></summary>

<br>

```text
travel_system/
├── app.py                  # Streamlit UI, thread management, resume buttons
├── assets/                 # City and bus images
├── data/
│   ├── mock_buses.json
│   ├── mock_hotels.json
│   ├── mock_weather.json
│   └── checkpoints.sqlite  # Saved thread states (auto-created)
├── src/
│   ├── agents.py           # Supervisor and all agent nodes
│   ├── graph.py            # Graph wiring, checkpointer, thread delete
│   ├── state.py            # TravelState schema
│   ├── tools.py            # Bus/hotel/weather search helpers
│   └── config.py           # Cities, slots, Groq and path settings
├── travel_plans/           # Auto-saved confirmed plans
├── .env                    # GROQ_API_KEY (not committed)
└── requirements.txt
```

</details>

## 🚀 How to Run

```bash
cd travel_system
pip install -r requirements.txt
```

Create a `.env` file in the `travel_system` folder:

```env
GROQ_API_KEY=your_groq_api_key_here
```

Then start the app:

```bash
streamlit run app.py
```

> [!WARNING]
> Never commit your `.env` file or Groq API key to GitHub. Add `.env` to `.gitignore`.

## 💬 Example

```text
Lahore to Multan, Friday morning, 2 nights, 2 passengers
```

🌦 Weather check &nbsp;➜&nbsp; ⏸ slot approval if rain &nbsp;➜&nbsp; 🚌 bus selection &nbsp;➜&nbsp; 🏨 hotel selection &nbsp;➜&nbsp; 🗺 AI itinerary &nbsp;➜&nbsp; 🎯 booking approval &nbsp;➜&nbsp; ✅ confirmed

## ✅ Research Checklist

- [x] Supervisor-based multi-agent routing
- [x] Shared state schema with `TravelState`
- [x] SQLite checkpointing with unique thread IDs
- [x] Human-in-the-loop pauses with `interrupt()` and `Command(resume=...)`
- [x] Thread reload, switch and delete
- [x] LLM itinerary generation with fallback
- [ ] Live bus, hotel and weather APIs
- [ ] Real payment and booking integration
- [ ] Quantitative evaluation against a single-agent baseline

## 📝 Notes

- 📦 Bus, hotel and weather data is mock data stored in local JSON files, used for demonstration.
- 🧵 Each trip runs on its own thread, for example `PKT-20261227-001`. Old threads can be reopened from the sidebar, reloaded from the SQLite checkpoint, or deleted.
- 🔁 If the Groq API is unavailable, the itinerary falls back to a built-in template so the flow still completes.

## ⚠️ Limitations

- **Mock data:** Buses, hotels and weather come from local JSON files, not live APIs, so fares, seats and weather are not real-time.
- **Limited coverage:** Only 4 cities (Lahore, Multan, Faisalabad, Islamabad) and 3 time slots (morning, afternoon, night) are supported.
- **No real booking:** Approval creates a demo confirmation only. There is no payment gateway, seat locking or integration with bus and hotel operators.
- **LLM dependence:** Supervisor routing and itinerary generation depend on the Groq API. If the API or key fails, the system falls back to rule-based routing and a template itinerary, which reduces output quality.
- **Routing guardrails:** Because LLM output can be unpredictable, supervisor decisions are validated against a fixed list of allowed agents. The system is therefore not a fully autonomous agent.
- **No quantitative evaluation:** This is an exploratory proof of concept. Routing accuracy, response latency, itinerary quality and task success rate were observed during testing but not measured against a baseline, such as a single-agent system.
- **Local persistence:** SQLite checkpointing works well for a single local user, but it is not designed for many concurrent users. There is also no login or per-user access control.
- **Limited language understanding:** Trip details are extracted with rule-based parsing, so unusual phrasing, spelling mistakes or unsupported cities may not be understood correctly.

## 🏁 Conclusion

This project shows that a supervisor-based multi-agent design is a practical way to break a travel booking task into smaller, specialised steps. The Weather, Bus, Hotel and Itinerary agents each handle one responsibility, while the Supervisor keeps track of the overall state and decides what should happen next. Keeping the agents separate made the system easier to build, test and debug as a team.

The most important finding of this research work is the value of human-in-the-loop control. Instead of letting the system book automatically, `interrupt()` pauses the graph at four decision points and `Command(resume=...)` continues it with the user's choice. Combined with SQLite checkpointing, this means a trip can be stopped, reloaded and resumed on the same thread without losing progress.

At the same time, the project shows the limits of LLM-based routing: guardrails and fallbacks are necessary for reliability. With live bus, hotel and weather APIs, real payment integration, more cities and a proper evaluation against a single-agent baseline, this proof of concept could be extended into a usable travel booking product.

---

<div align="center">

**🧭 PK Travel Studio** &nbsp;•&nbsp; Built with LangGraph, Groq, Streamlit and SQLite &nbsp;•&nbsp; Team Research Project

</div>
