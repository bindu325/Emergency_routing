import logging
import time
from dataclasses import dataclass
from typing import List, Optional

logger = logging.getLogger(__name__)

@dataclass
class V2VMessage:
    timestamp: float
    sender_id: str
    receiver_id: Optional[str]  # None means broadcast
    msg_type: str  # e.g., "HAZARD", "AMBULANCE_APPROACHING"
    payload: dict
    priority: int
    ttl: int
    delivery_time: float  # For simulated latency

class V2VNetwork:
    """
    Simulates Vehicle-to-Vehicle communication network.
    Handles message dispatch, broadcast, simulated latency, and packet loss.
    """
    def __init__(self, packet_loss_rate=0.01, base_latency=0.05):
        self.packet_loss_rate = packet_loss_rate
        self.base_latency = base_latency
        self.in_transit_messages: List[V2VMessage] = []
        
    def broadcast(self, sender_id: str, msg_type: str, payload: dict, priority: int = 1, ttl: int = 3):
        """Broadcasts a message to all nearby vehicles (simulated via coordinator or perception)."""
        import random
        if random.random() < self.packet_loss_rate:
            return  # Packet dropped
            
        latency = self.base_latency + random.uniform(0, 0.05)
        msg = V2VMessage(
            timestamp=time.time(),
            sender_id=sender_id,
            receiver_id=None,
            msg_type=msg_type,
            payload=payload,
            priority=priority,
            ttl=ttl,
            delivery_time=time.time() + latency
        )
        self.in_transit_messages.append(msg)
        
    def send_direct(self, sender_id: str, receiver_id: str, msg_type: str, payload: dict, priority: int = 1, ttl: int = 3):
        """Send a message directly to a specific vehicle."""
        import random
        if random.random() < self.packet_loss_rate:
            return
            
        latency = self.base_latency + random.uniform(0, 0.05)
        msg = V2VMessage(
            timestamp=time.time(),
            sender_id=sender_id,
            receiver_id=receiver_id,
            msg_type=msg_type,
            payload=payload,
            priority=priority,
            ttl=ttl,
            delivery_time=time.time() + latency
        )
        self.in_transit_messages.append(msg)
        
    def process_network(self) -> List[V2VMessage]:
        """
        Process in-transit messages, yielding those ready for delivery based on simulated latency.
        Called on every simulation tick.
        """
        now = time.time()
        delivered = []
        pending = []
        for msg in self.in_transit_messages:
            if now >= msg.delivery_time:
                delivered.append(msg)
            else:
                pending.append(msg)
        self.in_transit_messages = pending
        return delivered
