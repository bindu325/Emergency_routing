"""
Belief-Desire-Intention (BDI) Base Engine.
Provides the foundation for intelligent agents in the EVRS system.
"""
import abc
import logging

logger = logging.getLogger(__name__)

class BDIAgent(abc.ABC):
    """
    Abstract Base Class for a BDI Agent.
    
    The BDI architecture represents the internal state of an agent:
    - Beliefs: What the agent knows about the world (e.g., current location, traffic).
    - Desires: The agent's goals (e.g., reach hospital quickly, minimize congestion).
    - Intentions: The specific action plan chosen to achieve the desires based on beliefs.
    """
    
    def __init__(self, agent_id, agent_type):
        self.agent_id = agent_id
        self.agent_type = agent_type
        
        self.beliefs = {}
        self.desires = []
        self.intentions = None
        
        # In-memory message inbox for inter-agent communication
        self.inbox = []

    def receive_message(self, message):
        """Receive a message from another agent."""
        self.inbox.append(message)

    def process_messages(self):
        """Process all messages in the inbox. Override in subclasses."""
        while self.inbox:
            msg = self.inbox.pop(0)
            self._handle_message(msg)

    def _handle_message(self, message):
        """Internal handler for individual messages."""
        pass

    @abc.abstractmethod
    def update_beliefs(self, perception_data):
        """Update beliefs based on new perception data from the environment."""
        pass

    @abc.abstractmethod
    def evaluate_desires(self):
        """Evaluate current beliefs to determine the most pressing desires."""
        pass

    @abc.abstractmethod
    def select_intentions(self):
        """Select a plan of action (intentions) based on current desires and beliefs."""
        pass

    @abc.abstractmethod
    def execute_intentions(self, traci_client):
        """Execute the chosen plan using the TraCI client."""
        pass

    def step(self, perception_data, traci_client):
        """
        The main BDI reasoning loop executed at each simulation step.
        """
        self.process_messages()
        self.update_beliefs(perception_data)
        self.evaluate_desires()
        self.select_intentions()
        self.execute_intentions(traci_client)
        
        # Log decision to DB periodically or on major changes
        self._log_state(perception_data.get("step", 0))

    def _log_state(self, step):
        """Log agent state to the database."""
        # This will be overridden or implemented to save to AgentLog model
        pass
