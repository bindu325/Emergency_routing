"""
Celery tasks for running the SUMO simulation loop.
"""
import time
import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
# pyrefly: ignore [missing-import]
from celery import shared_task #ignore 

from django.utils import timezone

from apps.simulation.models import SimulationRun
from apps.simulation.services.sumo_client import SumoClient
import traci
from apps.agents.coordinator import AgentCoordinator
from apps.agents.ambulance_agent import AmbulanceAgent
from apps.agents.signal_agent import SignalAgent
from apps.agents.drone_agent import DroneAgent
from apps.agents.traffic_agent import TrafficAgent
from apps.agents.hospital_agent import HospitalAgent
from apps.routing.models import Hospital
from django.core.cache import cache
from apps.simulation.services.iot_simulator import IoTSimulator
from apps.simulation.services.rsu_node import RSUNetwork
from apps.perception.services.perception_engine import PerceptionEngine
from apps.perception.services.edge_node import EdgeNode
import dataclasses

logger = logging.getLogger(__name__)


@shared_task(bind=True, name="simulation.run_loop")
def run_simulation_task(self, simulation_id):
    """
    Executes the SUMO simulation loop for a given SimulationRun.
    Uses TraCI to step through the simulation and broadcasts state via Redis/Channels.
    """
    try:
        sim = SimulationRun.objects.get(id=simulation_id)
    except SimulationRun.DoesNotExist:
        logger.error(f"SimulationRun {simulation_id} not found.")
        return

    sim.status = SimulationRun.Status.RUNNING
    sim.started_at = timezone.now()
    sim.celery_task_id = getattr(self.request, "id", None) or f"thread_{simulation_id}"
    sim.save()

    channel_layer = get_channel_layer()
    group_name = "simulation_live"

    client = SumoClient(use_gui=sim.use_gui)

    try:
        # Start SUMO
        client.start(sim.sumo_config_path)

        # Initialize MAS Coordinator & Services
        # Load the graph once and pass it to Coordinator
        edge_graph = client.get_edge_graph(sim.sumo_config_path)
        coordinator = AgentCoordinator(road_graph=edge_graph)
        iot = IoTSimulator()
        rsu_network = RSUNetwork()
        perception = PerceptionEngine()
        edge = EdgeNode()

        # Populate initial signal agents
        signals = client.get_traffic_signals()
        for sig in signals:
            coordinator.register_signal(SignalAgent(sig["id"]))
            rsu_network.register_rsu(sig["id"])

        # Register Drone and Traffic Monitor
        coordinator.register_drone(DroneAgent("drone_alpha"))
        coordinator.register_traffic_agent(TrafficAgent())
        
        # Register Hospitals from DB
        for h in Hospital.objects.all():
            coordinator.register_hospital(HospitalAgent(f"hosp_{h.id}", h.id))

        # Broadcast status
        async_to_sync(channel_layer.group_send)(
            group_name,
            {"type": "simulation.status", "status": "running"}
        )

        # Track active emergency vehicles and their dispatch times
        ev_dispatch_times = {}

        # Simulation Loop
        for step in range(sim.max_steps):
            # Check if task was revoked or simulation was cancelled
            sim.refresh_from_db()
            if sim.status != SimulationRun.Status.RUNNING:
                logger.info(f"Simulation {simulation_id} stopped externally.")
                break

            # Advance simulation
            client.step()
            sim_time = client.get_time()

            # Extract state
            vehicles = client.get_vehicle_data()
            signals = client.get_traffic_signals()

            iot_events = iot.generate_events(vehicles, sim_time)
            iot_events_dict = [dataclasses.asdict(e) for e in iot_events]

            rsu_network.update_from_perception({
                "vehicles": vehicles,
                "signals": signals
            })
            rsu_data_dict = [dataclasses.asdict(rsu) for rsu in rsu_network.get_all_rsu_data().values()]

            raw_state = {
                "step": sim_time,
                "vehicles": vehicles,
                "signals": signals,
                "iot_events": iot_events_dict,
                "rsus": rsu_data_dict
            }
            
            # Gather Drone Observations
            drone_obs = []
            for drone in coordinator.drones.values():
                drone_obs.append({
                    "congestion": drone.beliefs.get("detected_congestion", []),
                    "hazards": drone.beliefs.get("detected_hazards", [])
                })
                
            env_state = perception.fuse(raw_state, drone_observations=drone_obs)
            cached_state = edge.process(env_state)
            perception_data = dataclasses.asdict(cached_state)

            # ──── Detect Emergency Vehicles (Ambulance + Fire Engine) ────
            routes = []
            emergencies = []
            active_ev_ids = set()

            for v in vehicles:
                vtype = v.get("type", "")
                vid = v["id"]
                is_ambulance = vtype == "ambulance" or vid.startswith("amb_") or vid.startswith("ev_")
                is_fire = vtype == "fire_engine" or vid.startswith("fire_")
                is_ev = is_ambulance or is_fire

                if not is_ev:
                    continue

                active_ev_ids.add(vid)

                # Track dispatch time
                if vid not in ev_dispatch_times:
                    ev_dispatch_times[vid] = sim_time

                # Register dynamically with coordinator
                if vid not in coordinator.ambulances:
                    coordinator.register_ambulance(
                        AmbulanceAgent(vid, emergency_request_id=1))

                # Get route coordinates for visualization
                route_coords = client.get_vehicle_route_coords(vid)
                elapsed = sim_time - ev_dispatch_times.get(vid, sim_time)

                # Compute route distance estimate
                route_distance = 0.0
                if route_coords and len(route_coords) > 1:
                    for i in range(len(route_coords) - 1):
                        dlat = route_coords[i + 1][0] - route_coords[i][0]
                        dlng = route_coords[i + 1][1] - route_coords[i][1]
                        route_distance += (dlat**2 + dlng**2) ** 0.5 * 111000

                # Estimate ETA based on current speed
                speed = v.get("speed", 1.0)
                eta = route_distance / max(speed, 0.5) if route_distance > 0 else 0

                vehicle_type = "fire_engine" if is_fire else "ambulance"

                if route_coords:
                    routes.append({
                        "id": f"route_{vid}",
                        "vehicle_id": vid,
                        "path": route_coords,
                        "vehicle_type": vehicle_type,
                        "distance": round(route_distance, 1),
                        "eta": round(eta, 1),
                        "speed": round(speed, 1),
                    })

                # Build emergency alert data
                severity = "critical" if is_fire else "high"
                emergencies.append({
                    "id": vid,
                    "vehicle_type": vehicle_type,
                    "severity": severity,
                    "status": "in_transit",
                    "speed": round(speed, 1),
                    "edge": v.get("edge_id", ""),
                    "position": [v["lat"], v["lng"]],
                    "elapsed": round(elapsed, 1),
                    "eta": round(eta, 1),
                    "distance": round(route_distance, 1),
                })

            # Clean up dispatch times for vehicles that left
            for vid in list(ev_dispatch_times.keys()):
                if vid not in active_ev_ids:
                    del ev_dispatch_times[vid]

            # ──── Collect Active Green Corridors ────
            corridors = []
            signals_overridden = 0
            for sig_agent in coordinator.signals.values():
                if hasattr(sig_agent, 'beliefs') and sig_agent.beliefs.get("green_corridor_active"):
                    signals_overridden += 1
                    corridors.append({
                        "signal_id": sig_agent.agent_id,
                        "vehicle_id": sig_agent.beliefs.get("corridor_for_vehicle", ""),
                        "remaining": sig_agent.beliefs.get("corridor_remaining_steps", 0),
                    })

            # ──── Traffic Control Room aggregate data ────
            traffic_control = {
                "active_evs": len(active_ev_ids),
                "signals_overridden": signals_overridden,
                "corridors_active": len(corridors),
                "total_signals": len(signals),
            }

            # Check for manually dispatched EVs
            pending_dispatches = cache.get("pending_dispatches", [])
            if pending_dispatches:
                for pd in pending_dispatches:
                    start_edge = pd["start"]
                    end_edge = pd["end"]
                    if start_edge == "RANDOM" or not start_edge:
                        import random
                        edges = traci.edge.getIDList()
                        # Avoid internal edges which start with ':'
                        valid_edges = [
                            e for e in edges if not e.startswith(":")]
                        if valid_edges:
                            start_edge = random.choice(valid_edges)
                            end_edge = random.choice(valid_edges)
                    client.spawn_vehicle(pd["id"], start_edge, end_edge)
                cache.set("pending_dispatches", [])

            # Run Agent Reasoning Loop
            coordinator.step(perception_data, client)

            # Save state to database occasionally (e.g., every 10 steps) to avoid DB lockup
            if step % 10 == 0:
                sim.current_step = int(sim_time)
                sim.save(update_fields=["current_step"])

            # Broadcast state to WebSocket clients via Redis
            async_to_sync(channel_layer.group_send)(
                group_name,
                {
                    "type": "simulation.update",
                    "step": sim_time,
                    "vehicles": vehicles,
                    "signals": signals,
                    "routes": routes,
                    "emergencies": emergencies,
                    "corridors": corridors,
                    "traffic_control": traffic_control,
                }
            )

            # Throttle the loop slightly so UI can keep up, and to respect step length
            # In a real setup, this might be dynamically adjusted based on processing time
            time.sleep(sim.step_length * 0.1)

        # End of loop
        sim.status = SimulationRun.Status.COMPLETED
        sim.completed_at = timezone.now()
        sim.save()

        async_to_sync(channel_layer.group_send)(
            group_name,
            {"type": "simulation.status", "status": "completed"}
        )

    except Exception as e:
        logger.exception("Error during simulation run")
        sim.status = SimulationRun.Status.FAILED
        sim.error_message = str(e)
        sim.save()

        async_to_sync(channel_layer.group_send)(
            group_name,
            {"type": "simulation.status",
                "status": "failed", "message": str(e)}
        )

    finally:
        # Ensure SUMO is closed
        if client.is_running:
            client.stop()
