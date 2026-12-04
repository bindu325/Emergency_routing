import logging
from apps.agents.bdi_engine import BDIAgent

logger = logging.getLogger(__name__)

class TrafficAgent(BDIAgent):
    """
    Monitors overall traffic density and incidents.
    Can be queried by other agents for macro-level route conditions.
    """
    def __init__(self, agent_id="global_traffic_monitor"):
        super().__init__(agent_id=agent_id, agent_type="traffic")
        self.desires = ["monitor_congestion"]
        
    def _handle_message(self, message):
        pass

    def update_beliefs(self, perception_data):
        # The Edge Node / Perception engine provides pre-fused hazard data
        # Now we process it globally
        self.beliefs["incidents"] = perception_data.get("incidents", [])
        self.beliefs["hazards"] = perception_data.get("hazards", [])
        
        # Calculate a global congestion score based on average speed of traffic
        traffic = perception_data.get("traffic", [])
        if traffic:
            avg_speed = sum(v["speed"] for v in traffic) / len(traffic)
            self.beliefs["global_avg_speed"] = avg_speed
            self.beliefs["is_congested"] = avg_speed < 5.0
        else:
            self.beliefs["global_avg_speed"] = 0
            self.beliefs["is_congested"] = False

    def evaluate_desires(self):
        self.intentions = "broadcast_macro_state" if self.beliefs.get("is_congested") else "idle"

    def select_intentions(self):
        pass

    def execute_intentions(self, traci_client):
        if self.intentions == "broadcast_macro_state":
            logger.debug(f"TrafficAgent detected global congestion: avg speed {self.beliefs.get('global_avg_speed'):.2f}")
            # Could broadcast via V2V or coordinator, but for now just logs
