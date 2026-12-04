import logging
from apps.agents.bdi_engine import BDIAgent
from apps.routing.models import Hospital

logger = logging.getLogger(__name__)

class HospitalAgent(BDIAgent):
    """
    Manages hospital capacity and diversion state.
    Evaluates incoming requests based on current DB state.
    """
    def __init__(self, hospital_id, db_id):
        super().__init__(agent_id=hospital_id, agent_type="hospital")
        self.db_id = db_id
        self.desires = ["maintain_capacity", "receive_patients"]
        self.coordinator = None
        
    def _handle_message(self, message):
        if message.get("type") == "INCOMING_PATIENT":
            # Decrement bed in belief
            beds = self.beliefs.get("available_beds", 1)
            self.beliefs["available_beds"] = max(0, beds - 1)
            logger.info(f"Hospital {self.agent_id} accepted incoming patient. Beds remaining: {self.beliefs['available_beds']}")

    def update_beliefs(self, perception_data):
        # Periodically sync beliefs with database
        step = perception_data.get("step", 0)
        if step % 20 == 0:
            try:
                h = Hospital.objects.get(id=self.db_id)
                self.beliefs["total_beds"] = h.total_beds
                self.beliefs["available_beds"] = h.available_beds
                self.beliefs["has_icu"] = h.has_icu
                self.beliefs["is_diversion"] = h.available_beds <= 0
            except Exception as e:
                logger.error(f"Failed to sync hospital {self.agent_id} with DB: {e}")

    def evaluate_desires(self):
        if self.beliefs.get("is_diversion"):
            self.intentions = "divert_incoming"
        else:
            self.intentions = "accept_incoming"

    def select_intentions(self):
        pass

    def execute_intentions(self, traci_client):
        if self.intentions == "divert_incoming":
            # If on diversion, inform coordinator to reroute any inbound ambulances
            if self.coordinator:
                self.coordinator.announce_diversion(self.agent_id)
