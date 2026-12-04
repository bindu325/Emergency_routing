# Intelligent Emergency Vehicle Routing and Coordination System (EVRS)

An intelligent emergency response, dynamic routing, signal priority, and hospital capacity management platform built with **Django**, **DRF**, **Channels / Daphne**, **Multi-Agent BDI Reasoning**, **Reinforcement Learning (PPO)**, **Generative AI (Gemini + Clinical Fallback)**, **SUMO / TraCI**, and an interactive **Leaflet.js + Chart.js** real-time dashboard.

## System Architecture

The application implements the full 6-layer emergency coordination pipeline:

1. **Emergency Request & Web Dashboard (`/`, `/dispatch`, `/traffic-control`, `/hospitals`)**: Operators dispatch ambulances, fire engines, and police units, choose explicit destination hospitals or automated AI decision criteria, and manage hospital bed/ICU inventory across 6 Bangalore operational zones (`Koramangala`, `Indiranagar`, `MG Road`, `Whitefield`, `Jayanagar`, `Electronic City`).
2. **Perception Layer (`apps/perception/`)**: Fuses live vehicle speed, road density, signal states, and active hazards into normalized `WorldStateSnapshot` records.
3. **Multi-Agent & BDI Reasoning Layer (`apps/agents/`)**: Coordinates `AmbulanceAgent`, `TrafficAgent`, `SignalAgent`, `HospitalAgent`, `DroneAgent`, and `AgentCoordinator`, persisting inter-agent `AgentMessage` and BDI `AgentLog` records.
4. **Intelligent Decision Layer (`apps/intelligence/`)**: Combines BDI state, PPO route scoring (`RLTrainer` / `RouteSelectionEnv`), and `GenAIRouteAdvisor` (Gemini API with deterministic clinical-routing fallback) to support:
   - **Direct Hospital Override (`preferred_hospital_id`)**: routes straight to a user-selected facility.
   - **Decision-Based Auto Selection (`decision_mode`)**: `ai_balanced`, `nearest`, `max_beds`, or `specialty_icu` filtered by `icu`, `trauma`, and `burn` requirements and live hospital diversion status.
5. **Decision Support & Hospital Management (`apps/routing/`, `apps/hospitals/`, `apps/emergency/`)**: Computes road geometry paths (OSRM + multi-waypoint fallback), activates `TrafficSignal` green corridors, tracks `EmergencyRequest` dispatches, and manages real-time beds, ICU capacity, diversion flags, admissions, discharges, and audit logs.
6. **Simulation & Continuous Feedback Loop (`apps/simulation/`, `static/js/simulation_engine.js`)**: Streams live telemetry back to `/api/intelligence/pipeline/feedback/`, records `PerformanceMetric` rows, releases green corridors upon arrival, and auto-records emergency bed admissions in `apps/hospitals`.

## Web Dashboard Pages

| Route | View | Description |
|---|---|---|
| `/` | Live Map | Real-time interactive simulation map, hospital bed-aware quick dispatch (Manual Hospital Override or Decision Criteria), green corridors, candidate evaluation, and 6-layer pipeline telemetry modal. |
| `/dispatch` | Dispatch Center | Incident dispatch console with zone landmarks, hospital/decision criteria selection, live route preview map, active/historical dispatch monitor, arrival/cancel actions, and per-emergency AI Pipeline Trace inspector. |
| `/traffic-control` | Traffic Control Room | Live emergency corridor tracking, simulation pause/resume and speed controls (`1x`–`8x`), active vehicle telemetry, and event timeline. |
| `/hospitals` | Hospital Management | Live KPI strip, search/zone/specialty filters, bed/ICU quick controls, diversion toggle, Patient Admit/Discharge workflow, Chart.js bed utilization chart, Nearest Hospital Matcher, and resource audit log. |
| `/outcomes` | Project Outcomes & KPIs | Final evaluation dashboard measuring **Travel Time**, **Energy Efficiency**, **Congestion Mitigation**, and **Traffic Flow** (baseline vs AI-corridor Chart.js visualizations, per-dispatch table, and JSON export). |

## Core API Endpoints

- **Emergency Dispatch (`/api/emergency/`)**: `GET/POST /api/emergency/`, `GET/PATCH /api/emergency/<id>/`, `GET /api/emergency/stats/`
- **Hospital Management (`/api/hospitals/`)**: `GET/POST /api/hospitals/`, `GET/PATCH/DELETE /api/hospitals/<id>/`, `POST /api/hospitals/<id>/adjust-beds/`, `POST /api/hospitals/<id>/toggle-diversion/`, `GET/POST /api/hospitals/admissions/`, `POST /api/hospitals/admissions/<id>/discharge/`, `GET /api/hospitals/summary/`, `GET /api/hospitals/recommend/`, `GET /api/hospitals/logs/`
- **AI & Pipeline (`/api/intelligence/`)**: `POST /api/intelligence/genai/decide-route/`, `POST /api/intelligence/genai/`, `POST /api/intelligence/pipeline/feedback/`, `GET /api/intelligence/pipeline/telemetry/`, `GET /api/intelligence/pipeline/trace/<id>/`, `GET /api/intelligence/models/`, `GET/POST /api/intelligence/training/`
- **Routing & Simulation (`/api/routing/`, `/api/simulation/`)**: `/api/routing/hospitals/`, `/api/routing/routes/`, `/api/routing/signals/`, `/api/routing/metrics/`, `/api/routing/summary/`, `/api/routing/outcomes/`, `/api/simulation/locations/`

## Setup & Running Locally

```bash
# Activate virtual environment (Windows)
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment variables
copy .env.example .env

# Run database migrations
python manage.py migrate

# Seed hospitals aligned to Live Map operational zones
python manage.py seed_data --clear

# Start the development server (ASGI/Daphne + Channels)
python manage.py runserver 127.0.0.1:8000
```

Open `http://127.0.0.1:8000/` in your browser.

## Verification & Tests

```bash
# Django system checks
python manage.py check

# Full test suite
python manage.py test -v 2

# Pytest test suite (with coverage config in pytest.ini)
pytest --no-cov

# Static lint check
flake8 apps config
```

## Project Structure

```text
Emergency-Routing-System-main/
├── config/               # Django settings (base/dev/prod), URLs, ASGI/WSGI, Celery
├── apps/
│   ├── core/             # BaseModel, Admin registrations, seed_data command
│   ├── dashboard/        # Template views for /, /dispatch, /traffic-control, /hospitals
│   ├── emergency/        # EmergencyRequest & DispatchLog APIs
│   ├── hospitals/        # Hospital bed inventory, diversion, admissions & audit module
│   ├── intelligence/     # GenAIRouteAdvisor, PPO RLTrainer, 6-layer pipeline telemetry/trace
│   ├── perception/       # PerceptionEngine, EdgeNode, WorldStateSnapshot
│   ├── routing/          # Hospital, Route, TrafficSignal, PerformanceMetric & HospitalMatcher
│   ├── agents/           # BDI multi-agent simulation & coordinator
│   └── simulation/       # Live Map zone profiles, SUMO/TraCI client, WebSocket consumers
├── static/               # CSS theme & frontend JavaScript modules
├── templates/            # Django HTML templates (base + 4 dashboard pages)
├── sumo_config/          # SUMO network & route configuration files
└── scripts/              # OSM & standalone SUMO test scripts
```
