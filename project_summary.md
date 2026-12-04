# Intelligent EV Routing System - Project Summary

## 🏗️ Architecture Overview

The Intelligent Emergency Vehicle Routing System (EVRS) is a modern, real-time application designed to optimize ambulance routing by bypassing traffic congestion through AI and simulation.

### Tech Stack
- **Backend:** Django 5.x, Django REST Framework
- **Asynchronous Engine:** Celery (Solo pool for Windows stability), Redis
- **Real-time Comms:** Django Channels (WebSockets) over Daphne/Redis
- **Simulation Engine:** Eclipse SUMO (Simulation of Urban MObility) with TraCI API
- **Routing Engine:** NetworkX + OSMnx + Dijkstra's Algorithm
- **Frontend:** Vanilla JavaScript, Leaflet.js (Live Mapping), Chart.js (Analytics), Bootstrap + Custom Glassmorphism CSS

---

## 🚀 Key Implementations

### 1. SUMO Traffic Simulation & TraCI Integration
The core of the project relies on **SUMO**, which actively simulates traffic in Koramangala, Bangalore.
- We used `OSM Web Wizard` to generate a real-world road network graph (`koramangala.net.xml`).
- We built a `SumoClient` wrapper (in `apps/simulation/services/sumo_client.py`) that uses the **TraCI API** to programmatically control SUMO tick-by-tick.
- The `SumoClient` extracts live vehicle velocities and exact GPS geometries of planned routes.

### 2. Multi-Agent BDI System
The system is designed around a multi-agent architecture:
- **AgentCoordinator:** The central hub routing messages between agents.
- **AmbulanceAgent:** Uses BDI (Belief-Desire-Intention) logic. Its *belief* is current traffic, its *desire* is reaching the hospital, and its *intention* is requesting a clear path or calculating a new route.

### 3. Background Processing & WebSockets
Simulating a live city is CPU intensive and cannot be done inside a standard Django HTTP request.
- We use **Celery** to run a background loop (`simulation.run_loop`). This loop ticks the SUMO simulation forward 1 second at a time.
- On every tick, the Celery worker gathers the state of all vehicles and sends it to **Django Channels (WebSockets)** via a Redis channel layer.
- The frontend browser receives this stream at 10-30 frames per second, updating the map instantly.

### 4. Interactive Dashboard
- **Live Map:** Renders the live positions of all background traffic and emergency vehicles using Leaflet. It also visually draws the exact routing polylines for active ambulances.
- **Dispatch UI:** Allows operators to manually trigger emergencies by communicating with Celery through Django's memory cache layer.
- **Analytics UI:** Parses the high-frequency WebSocket stream to calculate moving averages for network speed and active emergencies, rendering them via Chart.js.
- **Hospitals UI:** Retrieves live data from the SQLite database to display bed availability and active diversions.

---

## 🛠️ Code Quality & Environment
- **Environment:** The project runs smoothly on Windows using Docker Desktop (for Redis) and a Python virtual environment.
- **Error Handling:** We resolved initial `eventlet` compatibility issues on Windows by utilizing Celery's `-P solo` execution pool, ensuring stable background execution. We also resolved TraCI context errors to ensure robust web-to-simulation dispatching.
- **Linting:** All major unused imports (like `json`, `Count`, `Sum`) and critical structural errors have been cleaned from the codebase to ensure IDE stability.
