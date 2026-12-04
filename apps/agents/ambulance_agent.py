"""
Ambulance Agent using the BDI architecture.
"""
import logging
from .bdi_engine import BDIAgent

logger = logging.getLogger(__name__)

class AmbulanceAgent(BDIAgent):
    """
    Intelligent agent controlling an emergency vehicle.
    """
    
    def __init__(self, vehicle_id, emergency_request_id):
        super().__init__(agent_id=vehicle_id, agent_type="ambulance")
        self.emergency_request_id = emergency_request_id
        
        # Initial Desires
        self.desires = ["reach_hospital", "minimize_time"]
        
        # Coordinator reference (injected later)
        self.coordinator = None

    def _handle_message(self, message):
        if message.get("type") == "REROUTE_SUGGESTION":
            self.beliefs["suggested_route"] = message.get("route")
            logger.info(f"Ambulance {self.agent_id} received reroute suggestion.")
        elif message.get("type") == "V2V_HAZARD":
            payload = message.get("payload", {})
            logger.warning(f"Ambulance {self.agent_id} received V2V hazard: {payload}")
            hazards = self.beliefs.get("hazards", [])
            hazards.append(payload)
            self.beliefs["hazards"] = hazards
        elif message.get("type") == "V2V_AMBULANCE_APPROACHING":
            logger.info(f"Ambulance {self.agent_id} detected another ambulance via V2V.")

    def update_beliefs(self, perception_data):
        # Extract vehicle's specific data from the world state
        vehicles = perception_data.get("vehicles", [])
        my_data = next((v for v in vehicles if v["id"] == self.agent_id), None)
        
        if my_data:
            self.beliefs["current_edge"] = my_data["edge_id"]
            self.beliefs["speed"] = my_data["speed"]
            self.beliefs["position"] = (my_data["lat"], my_data["lng"])
            
        # Update beliefs about general traffic ahead (simplified)
        self.beliefs["congestion_ahead"] = perception_data.get("congestion_zones", [])

    def evaluate_desires(self):
        # Desires don't change much for an ambulance, but priorities might.
        # E.g., if patient condition worsens, "minimize_time" becomes absolute top priority,
        # perhaps allowing risky maneuvers.
        pass

    def select_intentions(self):
        current_edge = self.beliefs.get("current_edge")
        
        # Check if we are in a congested zone
        if current_edge in self.beliefs.get("congestion_ahead", []):
            self.intentions = "request_reroute"
        elif self.beliefs.get("suggested_route"):
            self.intentions = "apply_new_route"
        else:
            self.intentions = "follow_current_route"
            
        # Always intend to request green corridors for upcoming signals
        self.intentions = [self.intentions, "request_green_corridor"]

    def execute_intentions(self, traci_client):
        intentions = self.intentions if isinstance(self.intentions, list) else [self.intentions]
        
        for intent in intentions:
            if intent == "request_reroute":
                # Ask the coordinator/optimizer for a new route
                if self.coordinator:
                    self.coordinator.request_reroute(self.agent_id, self.beliefs.get("current_edge"))
                    
            elif intent == "apply_new_route":
                # Use TraCI to apply the new route
                new_route = self.beliefs.pop("suggested_route")
                try:
                    import traci
                    traci.vehicle.setRoute(self.agent_id, new_route)
                    logger.info(f"Ambulance {self.agent_id} changing route to {new_route}.")
                except Exception as e:
                    logger.error(f"Failed to change route: {e}")
                    
            elif intent == "request_green_corridor":
                # Find upcoming traffic lights and send messages to Signal Agents
                # For Phase 3, we delegate this to the coordinator
                if self.coordinator:
                    self.coordinator.request_green_corridor(self.agent_id, self.beliefs.get("current_edge"))
                    
        # Broadcast V2V presence continuously if moving
        if self.coordinator and hasattr(self.coordinator, 'v2v_network') and self.beliefs.get("speed", 0) > 0:
            self.coordinator.v2v_network.broadcast(
                sender_id=self.agent_id,
                msg_type="V2V_AMBULANCE_APPROACHING",
                payload={"position": self.beliefs.get("position"), "edge": self.beliefs.get("current_edge")}
            )

    def _log_state(self, step):
        if step % 10 == 0:
            from apps.agents.models import AgentLog
            AgentLog.objects.create(
                simulation_step=step,
                agent_type=AgentLog.AgentType.AMBULANCE,
                agent_id=self.agent_id,
                action=str(self.intentions),
                reasoning="BDI Evaluation",
                beliefs=self.beliefs,
                emergency_id=self.emergency_request_id
            )
