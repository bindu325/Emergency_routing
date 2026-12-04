import logging
from dataclasses import dataclass
from typing import List, Dict

logger = logging.getLogger(__name__)

@dataclass
class RSUData:
    rsu_id: str
    intersection_id: str
    traffic_density: float  # vehicles per unit distance
    signal_state: str
    connected_vehicles: List[str]
    has_emergency_vehicle: bool
    hazards_detected: List[dict]

class RSUNetwork:
    """
    Manages all Roadside Units (RSUs) in the network.
    RSUs are placed at key intersections and gather local traffic state.
    """
    def __init__(self):
        self.rsus = {}  # intersection_id -> RSUData
        
    def register_rsu(self, intersection_id: str):
        self.rsus[intersection_id] = RSUData(
            rsu_id=f"rsu_{intersection_id}",
            intersection_id=intersection_id,
            traffic_density=0.0,
            signal_state="",
            connected_vehicles=[],
            has_emergency_vehicle=False,
            hazards_detected=[]
        )
        
    def update_from_perception(self, perception_data: dict, v2v_network=None):
        """
        Update RSU state based on global perception and V2V network (if RSUs act as nodes).
        In a real scenario, RSUs use radar/cameras at the intersection.
        """
        vehicles = perception_data.get("vehicles", [])
        signals = perception_data.get("signals", [])
        
        # Reset RSU transient data
        for rsu in self.rsus.values():
            rsu.connected_vehicles = []
            rsu.has_emergency_vehicle = False
            rsu.traffic_density = 0.0
            
        # Update signal states
        for sig in signals:
            if sig["id"] in self.rsus:
                self.rsus[sig["id"]].signal_state = sig["state"]
                
        # Approximate connected vehicles based on edge proximity to intersection
        # (For this mock, we just associate vehicles with their current edge if it ends at the RSU)
        # Note: True TraCI mapping would check if the edge leads to the TLS junction.
        # For simplicity in simulation, we'll map vehicles to ALL RSUs if they broadcast (or we can randomly distribute)
        
        # We can calculate an overall density metric
        for v in vehicles:
            if v.get("type") == "ambulance" or v["id"].startswith(("ev_", "amb_")):
                # Emergency vehicles broadcast to nearest RSU
                # Just mock triggering the first available RSU for now
                if self.rsus:
                    first_rsu = list(self.rsus.values())[0]
                    first_rsu.has_emergency_vehicle = True
                    first_rsu.connected_vehicles.append(v["id"])

    def get_rsu_data(self, intersection_id: str) -> RSUData:
        return self.rsus.get(intersection_id)
        
    def get_all_rsu_data(self) -> Dict[str, RSUData]:
        return self.rsus
