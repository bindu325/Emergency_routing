# Intelligent Emergency Vehicle Routing & Coordination System — Implementation Plan v2

## 1. Project Overview

Build a **simulation-based** Intelligent Emergency Vehicle Routing and Coordination System powered by a **Django web application** that dynamically selects the best route for emergency vehicles using real-time IoT/V2V/RSU data, multi-agent coordination, BDI reasoning, reinforcement learning, generative AI decision-support, intelligent traffic signal control, hospital resource awareness, and dynamic rerouting.

> [!IMPORTANT]
> This is a **simulation project** — all "real-time" data is generated inside the SUMO traffic simulator. No physical IoT hardware is required. Django serves as the central web backend, REST API, admin panel, and real-time dashboard server.

---

## 2. Tech Stack — With Alternatives Evaluated

### 2.1 Web Framework & API

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Django + DRF** | Full-featured ORM, Admin, Auth, mature ecosystem, DRF for REST APIs | Heavier than micro-frameworks | ✅ **Selected** |
| Flask + Flask-RESTful | Lightweight, flexible | No ORM, no admin, more manual wiring | ❌ Too barebones for this scale |
| FastAPI | Async-first, auto-docs, fast | No ORM, no admin panel, less mature ecosystem | ❌ Good for APIs but lacks Django's batteries |

### 2.2 Real-Time Communication

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Django Channels + WebSockets** | Native Django integration, ASGI support | Requires Redis as channel layer | ✅ **Selected** |
| Socket.IO (python-socketio) | Cross-language support | Extra dependency, doesn't integrate with Django auth | ❌ |
| Server-Sent Events (SSE) | Simple one-way streaming | No bidirectional communication | ❌ |

### 2.3 Task Queue & Background Processing

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Celery + Redis** | Industry standard, reliable, periodic tasks via Celery Beat | Setup complexity | ✅ **Selected** |
| Django-Q2 | Simpler than Celery, Django-native | Less scalable, smaller community | ⚠️ Viable alternative |
| Huey | Lightweight | Limited features for complex workflows | ❌ |

### 2.4 Traffic Simulation

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **SUMO + TraCI** | Industry standard, signal control, vehicle injection, GUI | Learning curve | ✅ **Selected** |
| CityFlow | Fast, RL-friendly | Limited signal control, smaller community | ❌ |
| Custom simulation | Full control | Enormous effort, not realistic | ❌ |

### 2.5 Maps & Routing Graphs

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **OSMnx + NetworkX** | Direct OSM integration, rich graph algorithms | In-memory graph | ✅ **Selected** |
| igraph | Faster for large graphs | Less Python-native API | ⚠️ Consider for optimization |
| Google Maps API | Real-world routing | Paid, no simulation integration | ❌ |

### 2.6 Multi-Agent System

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Mesa 3.x** | Pure Python, visualization built-in, active dev | Not distributed | ✅ **Selected** |
| SPADE (XMPP-based) | True distributed agents, FIPA compliant | Complex setup, XMPP server needed | ⚠️ Overkill for simulation |
| Custom agents | Full control | More code to maintain | ❌ |

### 2.7 Reinforcement Learning

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Stable-Baselines3 + Gymnasium** | Production-quality PPO/DQN/A2C, great docs | PyTorch dependency | ✅ **Selected** |
| RLlib (Ray) | Distributed training, multi-agent RL | Heavy setup, overkill for single-machine | ⚠️ Consider for scaling |
| CleanRL | Educational, single-file implementations | Not production-ready | ❌ |

### 2.8 Generative AI

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Google Gemini API** | Powerful, good free tier, structured output | Requires API key, network dependency | ✅ **Selected (primary)** |
| Ollama + Llama 3.1 | Free, offline, private | Needs GPU, slower | ✅ **Selected (fallback)** |
| OpenAI GPT-4 | High quality | Expensive, rate limits | ❌ Cost prohibitive |

### 2.9 Database

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **PostgreSQL** | Django's best-supported DB, JSON fields, full-text search, PostGIS for geospatial | Requires installation | ✅ **Selected (production)** |
| SQLite | Zero setup | Limited concurrency, no geospatial | ✅ **Selected (dev only)** |
| MySQL | Widely used | Weaker Django support than PostgreSQL | ❌ |

### 2.10 Caching & Message Broker

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Redis** | Cache + message broker + Celery backend + Channels layer — one tool, four roles | Requires Redis server | ✅ **Selected** |
| Memcached | Fast caching | No pub/sub, no persistence | ❌ |
| RabbitMQ | Robust message broker | Another service to manage alongside Redis | ❌ |

### 2.11 Frontend

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Django Templates + HTMX + Leaflet.js** | No build step, server-rendered, real-time via HTMX/WebSocket, Leaflet for maps | Less fancy than SPA | ✅ **Selected** |
| React + Vite (SPA) | Rich interactivity | Separate build pipeline, CORS config | ⚠️ Optional upgrade |
| Streamlit | Fastest to build | Not production-grade, no custom UI | ❌ Replaced by Django |

### 2.12 Visualization & Charts

| Option | Pros | Cons | **Verdict** |
|---|---|---|---|
| **Chart.js** (frontend) | Lightweight, beautiful, real-time capable | JS-only | ✅ **Selected (dashboard)** |
| **Matplotlib** (backend) | Static plots, report generation | Not interactive | ✅ **Selected (analysis/reports)** |
| **Folium / Leaflet.js** | Interactive maps, heatmaps | — | ✅ **Selected (route maps)** |
| Plotly | Interactive, Python+JS | Heavier bundle size | ⚠️ Alternative |

---

## 3. Final Tech Stack Summary

```
┌─────────────────────────────────────────────────────────────┐
│                     TECH STACK OVERVIEW                      │
├──────────────────────┬──────────────────────────────────────┤
│  Web Framework       │  Django 5.x + Django REST Framework  │
│  Real-Time           │  Django Channels + WebSockets         │
│  Task Queue          │  Celery + Redis                       │
│  Database            │  PostgreSQL (prod) / SQLite (dev)     │
│  Cache / Broker      │  Redis (unified)                      │
│  Frontend            │  Django Templates + HTMX + Leaflet.js │
│  Charts              │  Chart.js + Matplotlib                │
│  Traffic Simulation  │  SUMO + TraCI                         │
│  Maps / Graphs       │  OSMnx + NetworkX                     │
│  Multi-Agent         │  Mesa 3.x                             │
│  BDI Reasoning       │  Custom Python engine                 │
│  Reinforcement Learning │  Gymnasium + Stable-Baselines3 + PyTorch │
│  Generative AI       │  Google Gemini API (+ Ollama fallback)│
│  Perception / CV     │  OpenCV + NumPy                       │
│  Communication       │  Redis Pub/Sub (replaces MQTT)        │
│  Testing             │  pytest-django + factory_boy          │
│  Code Quality        │  ruff + mypy + pre-commit             │
│  Package Mgmt        │  uv (or pip + venv)                   │
└──────────────────────┴──────────────────────────────────────┘
```

---

## 4. System Architecture

```mermaid
graph TD
    subgraph "Data Collection Layer"
        IoT["IoT Sensors<br/>(Simulated)"]
        V2V["V2V Communication<br/>(Redis Pub/Sub)"]
        RSU["Roadside Units<br/>(Redis Pub/Sub)"]
    end

    subgraph "Processing Layer"
        PL["Perception Layer<br/>(OpenCV + NumPy)"]
        EC["Edge Computing Node<br/>(Redis Cache)"]
    end

    subgraph "Intelligence Layer"
        MAS["Multi-Agent System<br/>(Mesa 3.x)"]
        BDI["BDI Coordinator<br/>(Custom Engine)"]
        RL["Reinforcement Learning<br/>(SB3 + Gymnasium)"]
        GAI["Generative AI<br/>(Gemini API)"]
    end

    subgraph "Action Layer"
        TSC["Traffic Signal Control<br/>(TraCI)"]
        HRC["Hospital Resource Check<br/>(Django Model)"]
        DRO["Dynamic Route Optimizer<br/>(NetworkX)"]
    end

    subgraph "Django Web Application"
        API["Django REST Framework<br/>API Endpoints"]
        WS["Django Channels<br/>WebSocket Server"]
        ADMIN["Django Admin<br/>Management Panel"]
        TPL["Templates + HTMX<br/>Dashboard UI"]
        CEL["Celery Workers<br/>Background Tasks"]
    end

    subgraph "Infrastructure"
        SUMO["SUMO Traffic<br/>Simulator"]
        PG["PostgreSQL"]
        RD["Redis"]
    end

    IoT --> PL
    V2V --> PL
    RSU --> PL
    PL --> EC
    EC -->|filtered data| MAS
    MAS --> BDI
    BDI --> RL
    BDI --> GAI
    RL --> DRO
    GAI --> DRO
    DRO --> TSC
    DRO --> HRC
    TSC --> SUMO
    HRC --> DRO
    DRO --> SUMO
    SUMO -->|TraCI feedback| PL

    DRO --> API
    DRO --> WS
    API --> PG
    WS --> RD
    ADMIN --> PG
    TPL --> WS
    CEL --> SUMO
    CEL --> RD
```

---

## 5. Django Project Structure

```
Emergency Routing System/
├── manage.py
├── pyproject.toml                    # all dependencies
├── .env.example                      # API keys, DB config, Redis URL
├── requirements/
│   ├── base.txt
│   ├── dev.txt
│   └── prod.txt
│
├── config/                           # Django project config
│   ├── __init__.py
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py                   # shared settings
│   │   ├── dev.py                    # SQLite, DEBUG=True
│   │   └── prod.py                   # PostgreSQL, DEBUG=False
│   ├── urls.py                       # root URL conf
│   ├── asgi.py                       # ASGI entry (Channels)
│   ├── wsgi.py                       # WSGI entry
│   └── celery.py                     # Celery app config
│
├── apps/
│   ├── core/                         # shared models, utils
│   │   ├── models.py                 # BaseModel with timestamps
│   │   ├── utils.py
│   │   └── management/
│   │       └── commands/
│   │           └── seed_data.py      # populate hospitals, map data
│   │
│   ├── simulation/                   # SUMO simulation management
│   │   ├── models.py                 # SimulationRun, SimulationStep
│   │   ├── serializers.py
│   │   ├── views.py                  # API: start/stop/status simulation
│   │   ├── urls.py
│   │   ├── tasks.py                  # Celery tasks: run_simulation
│   │   ├── consumers.py             # WebSocket: live simulation feed
│   │   ├── routing.py               # Channels URL routing
│   │   └── services/
│   │       ├── sumo_bridge.py        # TraCI wrapper
│   │       ├── iot_simulator.py      # synthetic sensor data
│   │       ├── v2v_comm.py           # Redis Pub/Sub V2V messaging
│   │       └── rsu_node.py           # RSU data aggregation
│   │
│   ├── perception/                   # perception & edge computing
│   │   ├── models.py                 # WorldState snapshots
│   │   ├── services/
│   │   │   ├── perception_engine.py  # fuse sensor data
│   │   │   ├── cv_processor.py       # OpenCV processing
│   │   │   └── edge_node.py          # Redis caching layer
│   │   └── serializers.py
│   │
│   ├── agents/                       # multi-agent system + BDI
│   │   ├── models.py                 # AgentLog, AgentMessage
│   │   ├── services/
│   │   │   ├── mesa_model.py         # Mesa Model with all agents
│   │   │   ├── ambulance_agent.py
│   │   │   ├── traffic_agent.py
│   │   │   ├── signal_agent.py
│   │   │   ├── hospital_agent.py
│   │   │   ├── coordinator_agent.py
│   │   │   └── bdi_engine.py         # BDI belief-desire-intention loop
│   │   └── serializers.py
│   │
│   ├── intelligence/                 # RL + GenAI
│   │   ├── models.py                 # RLModelVersion, TrainingRun
│   │   ├── services/
│   │   │   ├── rl_env.py             # Gymnasium env wrapping SUMO
│   │   │   ├── rl_trainer.py         # SB3 training logic
│   │   │   ├── rl_evaluator.py       # evaluation & metrics
│   │   │   └── genai_advisor.py      # Gemini API integration
│   │   ├── tasks.py                  # Celery: train_rl_model
│   │   ├── serializers.py
│   │   └── views.py                  # API: trigger training, get predictions
│   │
│   ├── routing/                      # route optimization + signal + hospital
│   │   ├── models.py                 # Route, Hospital, TrafficSignal
│   │   ├── services/
│   │   │   ├── optimizer.py          # multi-criteria route scoring
│   │   │   ├── green_corridor.py     # TraCI signal control
│   │   │   └── hospital_checker.py   # hospital resource queries
│   │   ├── serializers.py
│   │   ├── views.py                  # API: get optimal route, hospital status
│   │   └── urls.py
│   │
│   ├── emergency/                    # emergency dispatch management
│   │   ├── models.py                 # EmergencyRequest, DispatchLog
│   │   ├── serializers.py
│   │   ├── views.py                  # API: create emergency, track status
│   │   ├── urls.py
│   │   └── tasks.py                  # Celery: process_emergency
│   │
│   └── dashboard/                    # frontend templates
│       ├── templates/
│       │   ├── base.html             # layout with Leaflet + Chart.js
│       │   ├── dashboard/
│       │   │   ├── index.html        # main dashboard (live map + metrics)
│       │   │   ├── simulation.html   # simulation control panel
│       │   │   ├── hospitals.html    # hospital status grid
│       │   │   ├── analytics.html    # charts & performance metrics
│       │   │   └── emergency.html    # dispatch an emergency
│       │   └── partials/
│       │       ├── _map.html         # Leaflet map partial (HTMX swap)
│       │       ├── _metrics.html     # live metrics cards
│       │       └── _route_info.html  # current route details
│       ├── static/
│       │   ├── css/
│       │   │   └── dashboard.css
│       │   └── js/
│       │       ├── websocket.js      # WebSocket client
│       │       ├── map.js            # Leaflet map logic
│       │       └── charts.js         # Chart.js config
│       ├── views.py                  # template views
│       └── urls.py
│
├── sumo_config/                      # SUMO simulation files
│   ├── city.sumocfg
│   ├── city.net.xml                  # road network
│   ├── city.rou.xml                  # background traffic routes
│   └── city.poly.xml                 # polygons (buildings, etc.)
│
├── ml_models/                        # saved RL model checkpoints
│   └── .gitkeep
│
├── scripts/
│   ├── download_osm.py              # download & convert OSM map
│   ├── generate_routes.py           # generate SUMO route files
│   └── run_full_demo.py             # orchestrate full demo
│
├── tests/
│   ├── conftest.py                   # pytest-django fixtures, factories
│   ├── factories.py                  # factory_boy model factories
│   ├── unit/
│   │   ├── test_perception.py
│   │   ├── test_agents.py
│   │   ├── test_bdi.py
│   │   ├── test_rl_env.py
│   │   ├── test_routing.py
│   │   ├── test_hospital.py
│   │   ├── test_signal_control.py
│   │   └── test_genai.py
│   ├── integration/
│   │   ├── test_api_endpoints.py     # DRF API tests
│   │   ├── test_websocket.py         # Channels WebSocket tests
│   │   ├── test_celery_tasks.py      # task execution tests
│   │   ├── test_sumo_integration.py
│   │   └── test_end_to_end.py
│   └── simulation/
│       ├── test_scenario_congestion.py
│       ├── test_scenario_accident.py
│       └── test_scenario_reroute.py
│
└── docs/
    ├── architecture.md
    ├── api_reference.md
    └── setup_guide.md
```

---

## 6. Key Django Components Design

### 6.1 Core Django Models

```python
# apps/emergency/models.py
class EmergencyRequest(models.Model):
    PRIORITY_CHOICES = [("critical", "Critical"), ("high", "High"), ("medium", "Medium")]
    STATUS_CHOICES = [("pending", "Pending"), ("dispatched", "Dispatched"),
                      ("in_transit", "In Transit"), ("arrived", "Arrived")]

    location_lat = models.FloatField()
    location_lng = models.FloatField()
    emergency_type = models.CharField(max_length=50)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    assigned_hospital = models.ForeignKey("routing.Hospital", null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

# apps/routing/models.py
class Hospital(models.Model):
    name = models.CharField(max_length=200)
    location_lat = models.FloatField()
    location_lng = models.FloatField()
    total_beds = models.IntegerField()
    available_beds = models.IntegerField()
    has_icu = models.BooleanField(default=True)
    has_trauma_center = models.BooleanField(default=False)
    emergency_staff_count = models.IntegerField()

class Route(models.Model):
    emergency = models.ForeignKey(EmergencyRequest, on_delete=models.CASCADE)
    path_geojson = models.JSONField()          # GeoJSON LineString
    estimated_time = models.FloatField()       # seconds
    distance = models.FloatField()             # meters
    congestion_score = models.FloatField()
    rl_score = models.FloatField(null=True)
    genai_explanation = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

class TrafficSignal(models.Model):
    intersection_id = models.CharField(max_length=50, unique=True)
    location_lat = models.FloatField()
    location_lng = models.FloatField()
    current_phase = models.CharField(max_length=10)
    is_green_corridor = models.BooleanField(default=False)
    corridor_for = models.ForeignKey(EmergencyRequest, null=True, on_delete=models.SET_NULL)
```

### 6.2 REST API Endpoints (DRF)

```
POST   /api/emergency/               # create emergency request
GET    /api/emergency/{id}/           # get emergency status & route
PATCH  /api/emergency/{id}/           # update status

GET    /api/hospitals/                # list all hospitals with availability
GET    /api/hospitals/{id}/           # single hospital detail

POST   /api/simulation/start/        # start SUMO simulation (Celery task)
POST   /api/simulation/stop/         # stop running simulation
GET    /api/simulation/status/       # current simulation state

GET    /api/routes/{emergency_id}/    # get computed routes for emergency
GET    /api/metrics/                  # performance metrics summary

POST   /api/intelligence/train/      # trigger RL training (Celery task)
GET    /api/intelligence/predict/     # get RL route prediction
POST   /api/intelligence/genai/      # get GenAI scenario analysis
```

### 6.3 WebSocket Consumers (Django Channels)

```python
# apps/simulation/consumers.py
class SimulationConsumer(AsyncJsonWebsocketConsumer):
    """Streams live simulation data to the dashboard."""

    async def connect(self):
        await self.channel_layer.group_add("simulation_live", self.channel_name)
        await self.accept()

    async def simulation_update(self, event):
        """Pushed every simulation step via Celery → Redis → Channels."""
        await self.send_json({
            "type": "simulation.update",
            "vehicles": event["vehicles"],         # [{id, lat, lng, speed}]
            "signals": event["signals"],           # [{id, phase, is_corridor}]
            "route": event["active_route"],        # GeoJSON
            "metrics": event["step_metrics"],      # {travel_time, congestion, ...}
            "genai_insight": event.get("genai"),   # explanation text
        })
```

### 6.4 Celery Task Flow

```python
# apps/simulation/tasks.py
@shared_task(bind=True)
def run_simulation(self, emergency_id):
    """Main simulation loop — runs as a Celery background task."""
    emergency = EmergencyRequest.objects.get(id=emergency_id)
    bridge = SumoBridge(config="sumo_config/city.sumocfg")
    bridge.start()

    perception = PerceptionEngine()
    edge = EdgeNode(redis_client)
    mesa_model = EmergencyMesaModel(...)
    bdi = BDIEngine()
    rl_agent = load_rl_model("ml_models/best_ppo.zip")
    genai = GenAIAdvisor()
    optimizer = RouteOptimizer()

    while not bridge.is_arrived(emergency.vehicle_id):
        # 1. Perceive
        world_state = perception.fuse(bridge.get_state())
        cached_state = edge.process(world_state)

        # 2. Agent coordination
        mesa_model.update_state(cached_state)
        mesa_model.step()
        agent_decisions = mesa_model.get_decisions()

        # 3. BDI reasoning
        bdi.update_beliefs(cached_state, agent_decisions)
        intention = bdi.select_intention()

        # 4. RL + GenAI
        rl_action = rl_agent.predict(cached_state.to_obs())
        genai_analysis = genai.analyze(cached_state, intention)

        # 5. Optimize route
        best_route = optimizer.compute(
            state=cached_state, intention=intention,
            rl_action=rl_action, genai=genai_analysis
        )

        # 6. Execute
        bridge.set_route(emergency.vehicle_id, best_route.edges)
        bridge.set_green_corridor(best_route.corridor_signals)
        bridge.step()

        # 7. Broadcast to dashboard via WebSocket
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)("simulation_live", {
            "type": "simulation.update",
            "vehicles": bridge.get_vehicles_json(),
            "signals": bridge.get_signals_json(),
            "active_route": best_route.to_geojson(),
            "step_metrics": optimizer.get_metrics(),
            "genai": genai_analysis.explanation,
        })

        # 8. Save to DB
        Route.objects.create(emergency=emergency, path_geojson=best_route.to_geojson(), ...)

    bridge.close()
    emergency.status = "arrived"
    emergency.save()
```

---

## 7. Phased Implementation Plan

### Phase 1 — Django Project Foundation (Week 1–2)

| # | Task | Details |
|---|---|---|
| 1.1 | **Django project scaffold** | `django-admin startproject config .`, create all apps, split settings (dev/prod) |
| 1.2 | **Dependencies** | Set up `pyproject.toml` with all packages; create virtual env with `uv` |
| 1.3 | **Database models** | Define all models (Emergency, Hospital, Route, Signal, SimulationRun); run migrations |
| 1.4 | **Django Admin** | Register all models; customize admin for Hospital, Emergency management |
| 1.5 | **DRF setup** | Configure DRF, create serializers and viewsets for all models |
| 1.6 | **Celery + Redis** | Configure Celery app, verify task execution, set up Redis |
| 1.7 | **Django Channels** | Configure ASGI, create WebSocket consumer skeleton, test connection |
| 1.8 | **Seed data command** | `python manage.py seed_data` — populate hospitals, map nodes |

**Deliverable:** Django app running with admin panel, REST API, WebSocket endpoint, and Celery worker.

---

### Phase 2 — SUMO Simulation & Data Layer (Week 3–4)

| # | Task | Details |
|---|---|---|
| 2.1 | **Download city map** | OSMnx → export to SUMO `.net.xml`; generate background traffic routes |
| 2.2 | **SUMO TraCI bridge** | Build `SumoBridge` service: start/stop SUMO, inject vehicles, read positions, control signals |
| 2.3 | **IoT/V2V/RSU simulators** | Generate synthetic data streams; publish via Redis Pub/Sub |
| 2.4 | **Perception Engine** | Fuse IoT/V2V/RSU data into `WorldState` dataclass |
| 2.5 | **Edge Node** | Redis caching layer: filter noise, aggregate per-intersection, TTL expiry |
| 2.6 | **Celery simulation task** | Wire `run_simulation` Celery task to the TraCI bridge |

**Deliverable:** SUMO simulation running as a Celery background task; `WorldState` updated each step.

---

### Phase 3 — Multi-Agent System & BDI (Week 5–6)

| # | Task | Details |
|---|---|---|
| 3.1 | **Mesa model** | Create `EmergencyMesaModel` with 5 agent types |
| 3.2 | **Agent behaviors** | Implement `step()` for Ambulance, Traffic, Signal, Hospital agents |
| 3.3 | **Coordinator** | Message-passing, conflict resolution, consensus |
| 3.4 | **BDI Engine** | Beliefs, desires, intentions; belief update from WorldState; intention selection |
| 3.5 | **Agent logging** | Log all agent decisions to `AgentLog` Django model for debugging/analytics |

**Deliverable:** Agents coordinate via BDI; decisions logged to Django DB.

---

### Phase 4 — Reinforcement Learning (Week 7–8)

| # | Task | Details |
|---|---|---|
| 4.1 | **Gymnasium env** | Wrap SUMO+TraCI into `gymnasium.Env` with proper state/action/reward |
| 4.2 | **PPO training** | Train with Stable-Baselines3; log to TensorBoard |
| 4.3 | **Reward shaping** | Collision penalty, corridor bonus, hospital-match bonus |
| 4.4 | **Evaluation** | Compare RL vs. shortest-path vs. fastest-path on 50+ episodes |
| 4.5 | **Celery training task** | Trigger training from Django API; save model checkpoints |
| 4.6 | **Model serving** | Load trained model in simulation loop for inference |

**Deliverable:** Trained RL model outperforming baselines; training triggerable from API.

---

### Phase 5 — GenAI, Signal Control & Hospital (Week 9)

| # | Task | Details |
|---|---|---|
| 5.1 | **Gemini integration** | `GenAIAdvisor` service: structured prompts → JSON response parsing |
| 5.2 | **Fallback to Ollama** | Detect API failure → switch to local Llama model |
| 5.3 | **Green Corridor** | TraCI signal phase control for upcoming intersections on route |
| 5.4 | **Hospital checker** | Query `Hospital` model; factor availability into route scoring |
| 5.5 | **Route Optimizer** | Multi-criteria scoring combining all inputs; dynamic rerouting logic |

**Deliverable:** Full intelligence pipeline with GenAI explanations and green corridors.

---

### Phase 6 — Dashboard & Frontend (Week 10)

| # | Task | Details |
|---|---|---|
| 6.1 | **Base template** | Dark-themed layout with sidebar nav; load Leaflet.js, Chart.js, HTMX |
| 6.2 | **Live map** | Leaflet map showing vehicles (moving markers), route (polyline), hospitals (icons), green corridors |
| 6.3 | **Metrics cards** | Real-time KPI cards (travel time, distance, congestion, RL reward) via WebSocket |
| 6.4 | **Charts page** | Chart.js line/bar charts for historical performance across simulation runs |
| 6.5 | **Emergency dispatch page** | Form to create emergency request → triggers simulation |
| 6.6 | **Hospital status page** | Grid of hospital cards with live bed/ICU availability |
| 6.7 | **GenAI panel** | Sidebar showing GenAI explanations updated each simulation step |

**Deliverable:** Fully functional, real-time web dashboard.

---

### Phase 7 — Testing, Polish & Documentation (Week 11–12)

| # | Task | Details |
|---|---|---|
| 7.1 | **Unit tests** | All services, models, serializers |
| 7.2 | **API tests** | DRF test client for all endpoints |
| 7.3 | **WebSocket tests** | Channels test for consumer lifecycle |
| 7.4 | **Simulation scenario tests** | Congestion, accident, reroute, hospital-full, multi-emergency |
| 7.5 | **RL evaluation report** | Metrics table comparing RL vs. baselines |
| 7.6 | **Code quality** | ruff + mypy + coverage ≥ 80% |
| 7.7 | **Documentation** | Architecture docs, API reference, setup guide, README |
| 7.8 | **Demo recording** | Record full demo flow as video |

**Deliverable:** Production-quality, tested, documented project.

---

## 8. Testing Strategy

### 8.1 Unit Tests (pytest-django + factory_boy)

```python
# tests/factories.py
class HospitalFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Hospital
    name = factory.Faker("company")
    total_beds = 100
    available_beds = factory.LazyAttribute(lambda o: random.randint(0, o.total_beds))
    has_icu = True

# tests/unit/test_hospital.py
def test_hospital_checker_skips_full_hospital(db):
    full = HospitalFactory(available_beds=0)
    available = HospitalFactory(available_beds=10)
    checker = HospitalChecker()
    result = checker.find_best(location=(12.97, 77.59))
    assert result.id == available.id
```

| Module | Key Test Cases |
|---|---|
| `perception_engine` | Multi-source fusion; handles missing sensors |
| `edge_node` | Caching; TTL expiry; noise filtering |
| All agents | Step behavior; message handling; state updates |
| `bdi_engine` | Belief update; desire ranking; intention selection |
| `rl_env` | Reset; step validity; episode termination |
| `optimizer` | Multi-criteria scoring; all-routes-blocked edge case |
| `hospital_checker` | Best match; no availability; ICU filter |
| `green_corridor` | Timing; overlapping corridors |
| `genai_advisor` | Prompt construction; response parsing; fallback |
| DRF serializers | Validation; nested relations; edge cases |

### 8.2 API & Integration Tests

```python
# tests/integration/test_api_endpoints.py
class TestEmergencyAPI(APITestCase):
    def test_create_emergency(self):
        response = self.client.post("/api/emergency/", {
            "location_lat": 12.97, "location_lng": 77.59,
            "emergency_type": "cardiac", "priority": "critical"
        })
        assert response.status_code == 201
        assert EmergencyRequest.objects.count() == 1

# tests/integration/test_websocket.py
class TestSimulationWebSocket(ChannelsLiveServerTestCase):
    async def test_receives_simulation_updates(self):
        communicator = WebsocketCommunicator(SimulationConsumer.as_asgi(), "/ws/simulation/")
        connected, _ = await communicator.connect()
        assert connected
```

### 8.3 Simulation Scenario Tests

| Scenario | Trigger | Expected Outcome |
|---|---|---|
| **Congestion** | Heavy traffic on primary route | Reroutes via secondary road |
| **Accident** | Accident injected mid-journey | Dynamic reroute within 2 sim-steps |
| **Hospital Full** | Nearest hospital = 0 beds | Selects next-best hospital |
| **Multi-Emergency** | 2 simultaneous ambulances | No corridor conflicts |
| **Signal Failure** | Signal stuck on red | Routes around intersection |

### 8.4 RL Model Validation

| Metric | Shortest Path (baseline) | RL Target |
|---|---|---|
| Avg Travel Time | baseline | ≥ 15% reduction |
| Avg Congestion | baseline | ≥ 20% reduction |
| Successful Arrivals | 100% | 100% |

### 8.5 Commands

```bash
# Full test suite
pytest tests/ -v --cov=apps --cov-report=html --timeout=300

# Just API tests
pytest tests/integration/test_api_endpoints.py -v

# RL evaluation
python -m apps.intelligence.services.rl_evaluator --model ml_models/best_ppo.zip --episodes 100

# Code quality
ruff check apps/ tests/
mypy apps/ --ignore-missing-imports
```

---

## 9. Emergency Request — Full Data Flow

```mermaid
sequenceDiagram
    participant User as Dashboard (Browser)
    participant Django as Django API
    participant Celery as Celery Worker
    participant SUMO as SUMO + TraCI
    participant PL as Perception Layer
    participant EC as Edge Node (Redis)
    participant MAS as Mesa Agents
    participant BDI as BDI Engine
    participant RL as RL Agent (SB3)
    participant GAI as Gemini API
    participant TSC as Signal Control
    participant HRC as Hospital Check
    participant DRO as Route Optimizer
    participant WS as WebSocket (Channels)
    participant DB as PostgreSQL

    User->>Django: POST /api/emergency/
    Django->>DB: Save EmergencyRequest
    Django->>Celery: run_simulation.delay(emergency_id)
    Django-->>User: 201 Created + emergency_id
    User->>WS: Connect ws://host/ws/simulation/

    loop Every simulation step
        Celery->>SUMO: bridge.step() + get_state()
        SUMO-->>PL: Vehicle positions, speeds, signals
        PL->>EC: Raw WorldState
        EC-->>MAS: Filtered + cached state
        MAS->>BDI: Agent observations + decisions
        BDI->>RL: State → predict action
        RL-->>BDI: Recommended action
        BDI->>GAI: Scenario context
        GAI-->>BDI: Analysis + explanation
        BDI->>HRC: Check hospital availability
        HRC-->>DRO: Hospital status
        BDI->>DRO: All inputs
        DRO->>TSC: Request green corridor
        TSC->>SUMO: Set signals green
        DRO->>SUMO: Update vehicle route
        DRO->>DB: Save Route + metrics
        Celery->>WS: group_send("simulation_live", data)
        WS-->>User: Live update (vehicles, route, metrics, GenAI text)
    end

    Celery->>DB: Emergency status = "arrived"
    WS-->>User: Simulation complete + final metrics
```

---

## 10. Open Questions

> [!IMPORTANT]
> **Please clarify these before I begin implementation:**

1. **City selection**: Which city/area for the road network? (e.g., a real neighborhood like "Koramangala, Bangalore" or a synthetic grid?)
2. **GenAI provider**: Do you have a Google Gemini API key, or should I default to Ollama + Llama for fully offline operation?
3. **Scope priority**: Build all layers with basic functionality first, or go deep on fewer layers?
4. **Frontend preference**: Are you happy with **Django Templates + HTMX + Leaflet** (simpler), or do you want a **React SPA** (fancier but more complex)?
5. **Academic submission**: Do you need a specific report format or presentation alongside the code?
6. **Hardware**: What's your machine spec? (SUMO + RL training + Redis + PostgreSQL all need resources)

---

## 11. Verification Plan

### Automated Tests
```bash
# Full test suite with coverage
pytest tests/ -v --cov=apps --cov-report=html --timeout=300

# RL evaluation
python -m apps.intelligence.services.rl_evaluator --model ml_models/best_ppo.zip --episodes 100

# Code quality
ruff check apps/ tests/ && mypy apps/
```

### Manual Verification
- Launch SUMO-GUI and visually confirm ambulance follows optimized route
- Open Django dashboard → verify real-time map updates via WebSocket
- Verify green corridor activates ahead of the ambulance in SUMO
- Trigger accidents/congestion mid-simulation and observe rerouting on dashboard
- Open Django Admin → verify all data persisted correctly
- Test API endpoints with `curl` or DRF's browsable API
- Confirm GenAI explanations appear in the dashboard sidebar
- Check hospital status page updates when beds are consumed
