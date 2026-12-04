import logging
import random
from apps.agents.bdi_engine import BDIAgent

logger = logging.getLogger(__name__)

class DroneAgent(BDIAgent):
    """
    Simulated UAV / Drone Agent.
    Provides aerial perception of traffic and incidents.
    Does not control a TraCI vehicle in the same way, but acts as a dynamic sensor node.
    """
    def __init__(self, agent_id):
        super().__init__(agent_id=agent_id, agent_type="drone")
        self.desires = ["patrol", "monitor_incident"]
        self.coordinator = None
        self.observations = []
        
    def _handle_message(self, message):
        # Drones could receive dispatch commands to investigate a specific area
        if message.get("type") == "DISPATCH_TO_SCENE":
            self.beliefs["target_area"] = message.get("location")
            logger.info(f"Drone {self.agent_id} dispatched to {self.beliefs['target_area']}")

    def update_beliefs(self, perception_data):
        # In a real setup, drones fly over specific areas.
        # Here we mock the drone observing the entire network or a sector.
        vehicles = perception_data.get("vehicles", [])
        
        # Analyze congestion aerially
        congestion_zones = []
        edge_density = {}
        
        for v in vehicles:
            edge = v["edge_id"]
            if edge not in edge_density:
                edge_density[edge] = {"count": 0, "total_speed": 0}
            edge_density[edge]["count"] += 1
            edge_density[edge]["total_speed"] += v["speed"]
            
        for edge, data in edge_density.items():
            avg_speed = data["total_speed"] / data["count"]
            if data["count"] > 3 and avg_speed < 2.0:
                if edge not in congestion_zones:
                    congestion_zones.append(edge)
                    
        self.beliefs["detected_congestion"] = congestion_zones
        
        # Detect accidents randomly
        accidents = []
        if random.random() < 0.005:  # 0.5% chance to detect an accident aerially per step
            accidents.append({"type": "ACCIDENT", "edge": random.choice(list(edge_density.keys()) if edge_density else ["UNKNOWN"])})
            
        self.beliefs["detected_hazards"] = accidents

    def evaluate_desires(self):
        if self.beliefs.get("target_area"):
            self.intentions = "monitor_incident"
        else:
            self.intentions = "patrol"

    def select_intentions(self):
        pass # Intentions directly map from desires for the drone

    def execute_intentions(self, traci_client):
        # Record and share UAV observations with coordinator
        observations = {
            "congestion": self.beliefs.get("detected_congestion", []),
            "hazards": self.beliefs.get("detected_hazards", []),
        }
        self.beliefs["last_observations"] = observations
        if self.coordinator and hasattr(self.coordinator, "v2v_network"):
            self.coordinator.v2v_network.send_message(
                self.agent_id, None, "UAV_SURVEILLANCE_REPORT", observations
            )

    def _log_state(self, step):
        pass # Minimal logging for drones to save DB writes unless critical
