import logging
from django.core.cache import cache
import dataclasses
import time

from apps.perception.services.perception_engine import EnvironmentState

logger = logging.getLogger(__name__)

class EdgeNode:
    """
    Edge Computing Node.
    Acts as a middleware between the raw Perception Layer and the Intelligence/Agents.
    Provides fast, low-latency Redis caching and priority event detection.
    """
    def __init__(self):
        self.latency_metrics = []

    def process(self, state: EnvironmentState) -> EnvironmentState:
        """
        Processes the environment state.
        Filters out noise, caches the latest state in Redis, and flags priority events.
        """
        start_time = time.time()
        
        # 1. Aggregation / Filtering
        # For this simulation, we consider the PerceptionEngine has already fused the data.
        # Edge Node could aggregate high-frequency data into lower-frequency windows.
        
        # 2. Priority Event Detection
        # E.g., if there's a new accident, log it as high priority.
        for hazard in state.hazards:
            if hazard.get("severity") == "ACCIDENT":
                # Push to a separate priority queue or pub/sub if needed
                cache.set(f"priority_event_{hazard['source']}", hazard, timeout=60)
                
        # 3. Caching
        # Cache the current state for other microservices (e.g., Routing API)
        state_dict = dataclasses.asdict(state)
        cache.set("current_world_state", state_dict, timeout=10) # 10 second TTL
        
        # 4. Latency measurement
        processing_time = (time.time() - start_time) * 1000 # ms
        self.latency_metrics.append(processing_time)
        
        # Keep metrics bounded
        if len(self.latency_metrics) > 1000:
            self.latency_metrics = self.latency_metrics[-500:]
            
        return state
