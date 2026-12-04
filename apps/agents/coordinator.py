"""
Multi-Agent System Coordinator.
Manages agents and facilitates inter-agent communication.
"""
import logging
from apps.agents.models import AgentMessage
from apps.simulation.services.v2v_comm import V2VNetwork

logger = logging.getLogger(__name__)

class AgentCoordinator:
    """
    Central hub that holds references to all agents and routes messages between them.
    Also handles global logic like route optimization requests.
    """
    
    def __init__(self, road_graph=None):
        self.ambulances = {}
        self.signals = {}
        self.drones = {}
        self.hospitals = {}
        self.traffic_monitor = None
        self.step_counter = 0
        self.v2v_network = V2VNetwork()
        self.road_graph = road_graph

    def register_ambulance(self, agent):
        self.ambulances[agent.agent_id] = agent
        agent.coordinator = self

    def register_signal(self, agent):
        self.signals[agent.agent_id] = agent
        agent.coordinator = self

    def register_drone(self, agent):
        self.drones[agent.agent_id] = agent
        agent.coordinator = self

    def register_hospital(self, agent):
        self.hospitals[agent.agent_id] = agent
        agent.coordinator = self
        
    def register_traffic_agent(self, agent):
        self.traffic_monitor = agent
        agent.coordinator = self

    def step(self, perception_data, traci_client):
        """Step all agents."""
        self.step_counter = perception_data.get("step", 0)
        
        # Process V2V messages
        delivered_messages = self.v2v_network.process_network()
        for msg in delivered_messages:
            if msg.receiver_id is None: # Broadcast
                for amb in self.ambulances.values():
                    if amb.agent_id != msg.sender_id:
                        amb.receive_message({"type": msg.msg_type, "payload": msg.payload})
            else:
                if msg.receiver_id in self.ambulances:
                    self.ambulances[msg.receiver_id].receive_message({"type": msg.msg_type, "payload": msg.payload})
        
        for agent in self.ambulances.values():
            agent.step(perception_data, traci_client)
            
        for agent in self.signals.values():
            agent.step(perception_data, traci_client)

        for agent in self.drones.values():
            agent.step(perception_data, traci_client)

        for agent in self.hospitals.values():
            agent.step(perception_data, traci_client)
            
        if self.traffic_monitor:
            self.traffic_monitor.step(perception_data, traci_client)

    # ──── Communication Interfaces ────

    def request_reroute(self, vehicle_id, current_edge):
        """
        Called by an AmbulanceAgent when it encounters congestion.
        The coordinator acts as a proxy to the Routing/RL engine.
        """
        logger.info(f"Coordinator received reroute request from {vehicle_id} at edge {current_edge}")
        
        # Log message to DB
        AgentMessage.objects.create(
            simulation_step=self.step_counter,
            sender_type="ambulance",
            receiver_type="coordinator",
            message_type="REROUTE_REQUEST",
            content={"vehicle_id": vehicle_id, "current_edge": current_edge}
        )
        
        # Call RL/Routing optimizer
        from apps.routing.services.optimizer import RouteOptimizer
        
        # Use the actual loaded road graph
        if not self.road_graph:
            logger.error("No road graph available for routing!")
            return
            
        # Get actual target edge from the current vehicle's route
        import traci
        try:
            current_route = traci.vehicle.getRoute(vehicle_id)
            target_edge = current_route[-1] if current_route else None
        except traci.exceptions.TraCIException:
            logger.error(f"Failed to get route for {vehicle_id}")
            return
            
        if not target_edge:
            return
            
        optimizer = RouteOptimizer(self.road_graph)
        route = optimizer.find_optimal_route(current_edge, target_edge, use_rl=True)
        if not route:
            route = [current_edge, target_edge]
            
        if vehicle_id in self.ambulances:
            self.ambulances[vehicle_id].receive_message({
                "type": "REROUTE_SUGGESTION",
                "route": route
            })

    def request_green_corridor(self, vehicle_id, current_edge):
        """
        Called by an AmbulanceAgent to clear traffic lights ahead.
        """
        upcoming_signal_id = self._find_upcoming_signal(vehicle_id)
        
        if upcoming_signal_id and upcoming_signal_id in self.signals:
            logger.info(f"Coordinator routing Green Corridor request to signal {upcoming_signal_id}")
            
            # Log message to DB
            AgentMessage.objects.create(
                simulation_step=self.step_counter,
                sender_type="ambulance",
                receiver_type="signal",
                message_type="GREEN_CORRIDOR_REQUEST",
                content={"vehicle_id": vehicle_id, "signal_id": upcoming_signal_id}
            )
            
            self.signals[upcoming_signal_id].receive_message({
                "type": "GREEN_CORRIDOR_REQUEST",
                "vehicle_id": vehicle_id,
                "duration": 30
            })

    def _find_upcoming_signal(self, vehicle_id):
        """Helper to find the next traffic light on a vehicle's route."""
        import traci
        try:
            next_tls = traci.vehicle.getNextTLS(vehicle_id)
            if next_tls:
                # next_tls is a tuple: ((tlsID, tlsIndex, distance, state), ...)
                return next_tls[0][0]
        except traci.exceptions.TraCIException:
            pass
        return None

    def announce_diversion(self, hospital_agent_id):
        """Called by a HospitalAgent when it reaches capacity."""
        logger.warning(f"Coordinator received diversion notice from {hospital_agent_id}")
        # Find which ambulances were heading to this hospital and reroute them
        for amb in self.ambulances.values():
            if amb.beliefs.get("target_hospital") == hospital_agent_id:
                # Force a reroute
                self.request_reroute(amb.agent_id, amb.beliefs.get("current_edge"))
