"""
Traffic Signal Agent using the BDI architecture.
Controls intelligent traffic lights for Green Corridors.
"""
import logging
from .bdi_engine import BDIAgent

logger = logging.getLogger(__name__)

class SignalAgent(BDIAgent):
    """
    Intelligent agent controlling a traffic signal intersection.
    """
    
    def __init__(self, signal_id):
        super().__init__(agent_id=signal_id, agent_type="signal")
        self.desires = ["optimize_flow"]
        self.coordinator = None
        self.active_corridor_request = None

    def _handle_message(self, message):
        if message.get("type") == "GREEN_CORRIDOR_REQUEST":
            self.beliefs["emergency_approaching"] = True
            self.beliefs["approaching_vehicle_id"] = message.get("vehicle_id")
            self.beliefs["corridor_duration"] = message.get("duration", 30)
            logger.info(f"Signal {self.agent_id} received Green Corridor request from {message.get('vehicle_id')}.")
            
        elif message.get("type") == "GREEN_CORRIDOR_CANCEL":
            self.beliefs["emergency_approaching"] = False
            self.beliefs["approaching_vehicle_id"] = None
            logger.info(f"Signal {self.agent_id} canceled Green Corridor.")

    def update_beliefs(self, perception_data):
        # In a real system, the signal agent would check queue lengths on all incoming edges.
        # For this prototype, beliefs are mostly driven by messages from the coordinator.
        signals = perception_data.get("signals", [])
        my_data = next((s for s in signals if s["id"] == self.agent_id), None)
        
        if my_data:
            self.beliefs["current_phase"] = my_data["state"]

    def evaluate_desires(self):
        if self.beliefs.get("emergency_approaching"):
            self.desires = ["grant_green_corridor"]
        else:
            self.desires = ["optimize_flow"]

    def select_intentions(self):
        if "grant_green_corridor" in self.desires:
            self.intentions = "switch_to_green"
        else:
            self.intentions = "normal_operation"

    def execute_intentions(self, traci_client):
        if self.intentions == "switch_to_green":
            # Use TraCI to force the light to green for the approaching edge
            logger.info(f"Signal {self.agent_id} activating GREEN CORRIDOR.")
            
            # For this prototype, we'll assume phase 0 is the desired green phase
            traci_client.set_traffic_light_phase(self.agent_id, 0)
            self.active_corridor_request = self.beliefs.get("approaching_vehicle_id")
            
        elif self.intentions == "normal_operation" and self.active_corridor_request:
            # Revert to normal program
            logger.info(f"Signal {self.agent_id} returning to normal operation.")
            self.active_corridor_request = None
            traci_client.set_traffic_light_program(self.agent_id, "0")

    def _log_state(self, step):
        if self.intentions == "switch_to_green" and step % 5 == 0:
            from apps.agents.models import AgentLog
            AgentLog.objects.create(
                simulation_step=step,
                agent_type=AgentLog.AgentType.SIGNAL,
                agent_id=self.agent_id,
                action="Activated Green Corridor",
                reasoning="Emergency vehicle approaching",
                beliefs=self.beliefs,
            )
