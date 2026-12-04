import logging
from dataclasses import dataclass
from typing import List, Dict, Any
import time

logger = logging.getLogger(__name__)

@dataclass
class EnvironmentState:
    timestamp: float
    step: int
    emergency_vehicles: List[dict]
    traffic: List[dict]
    incidents: List[dict]
    hazards: List[dict]
    signals: List[dict]
    hospitals: List[dict]  # Simplified
    rsus: List[dict]
    communication_state: str
    
class PerceptionEngine:
    """
    Fuses multi-modal data streams (IoT, V2V, RSUs, UAVs, SUMO base state)
    into a single coherent, normalized Environment State.
    """
    def __init__(self):
        self.last_fusion_time = 0.0
        
    def fuse(self, raw_state: Dict[str, Any], drone_observations: List[dict] = None) -> EnvironmentState:
        """
        Takes raw data dict from the simulation loop and drone observations,
        filters noise, handles timestamps, and produces the unified EnvironmentState.
        """
        now = time.time()
        self.last_fusion_time = now
        
        step = raw_state.get("step", 0)
        vehicles = raw_state.get("vehicles", [])
        signals = raw_state.get("signals", [])
        iot_events = raw_state.get("iot_events", [])
        rsus = raw_state.get("rsus", [])
        
        emergency_vehicles = []
        traffic = []
        
        # Categorize vehicles
        for v in vehicles:
            if v["id"].startswith(("ev_", "amb_")):
                emergency_vehicles.append(v)
            else:
                traffic.append(v)
                
        # Deduplicate and validate incidents/hazards from IoT and Drones
        incidents_map = {}
        hazards_map = {}
        
        # 1. Process IoT events
        for event in iot_events:
            if event["severity"] == "CONGESTION":
                incidents_map[event["vehicle_id"]] = event
            elif event["severity"] in ["HAZARD", "ACCIDENT", "OBSTACLE"]:
                hazards_map[event["source"]] = event
                
        # 2. Process Drone Observations (Aerial fusion)
        if drone_observations:
            for obs in drone_observations:
                for c in obs.get("congestion", []):
                    # Edge-based congestion
                    incidents_map[f"drone_c_{c}"] = {"type": "CONGESTION", "edge": c, "confidence": 0.95}
                for h in obs.get("hazards", []):
                    hazards_map[f"drone_h_{h['edge']}"] = h
                    
        state = EnvironmentState(
            timestamp=now,
            step=step,
            emergency_vehicles=emergency_vehicles,
            traffic=traffic,
            incidents=list(incidents_map.values()),
            hazards=list(hazards_map.values()),
            signals=signals,
            rsus=rsus,
            hospitals=[], # Filled later by Hospital agent or Route optimizer
            communication_state="NOMINAL"
        )
        
        return state
