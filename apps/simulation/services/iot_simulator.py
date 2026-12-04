import random
import logging
from dataclasses import dataclass
from typing import List, Optional

logger = logging.getLogger(__name__)

@dataclass
class SensorEvent:
    """Structured data from an IoT sensor."""
    timestamp: float
    source: str
    sensor_type: str
    vehicle_id: Optional[str]
    location: tuple  # (lat, lng)
    value: float
    confidence: float
    severity: str

class IoTSimulator:
    """
    Simulates IoT data coming from vehicles, road sensors, etc.
    Converts SUMO vehicle states into structured IoT events.
    """
    def __init__(self):
        self.events_history = []

    def generate_events(self, vehicles_data: List[dict], current_time: float) -> List[SensorEvent]:
        """
        Takes raw vehicle data from SUMO and simulates IoT sensor events.
        """
        events = []
        for v in vehicles_data:
            # 1. GPS / Position Event
            events.append(SensorEvent(
                timestamp=current_time,
                source=f"gps_{v['id']}",
                sensor_type="position",
                vehicle_id=v['id'],
                location=(v['lat'], v['lng']),
                value=v['speed'],
                confidence=random.uniform(0.9, 1.0),
                severity="NORMAL"
            ))

            # 2. Simulated Congestion Detection (if speed is very low but not an EV)
            if v['speed'] < 2.0 and not v['id'].startswith(("ev_", "amb_")):
                events.append(SensorEvent(
                    timestamp=current_time,
                    source=f"speed_sensor_{v['id']}",
                    sensor_type="congestion",
                    vehicle_id=v['id'],
                    location=(v['lat'], v['lng']),
                    value=v['speed'],
                    confidence=random.uniform(0.7, 0.95),
                    severity="CONGESTION"
                ))

            # 3. Rare random events (Accident/Hazard)
            if random.random() < 0.001:  # 0.1% chance per vehicle per step to report hazard
                events.append(SensorEvent(
                    timestamp=current_time,
                    source=f"cam_{v['id']}",
                    sensor_type="hazard",
                    vehicle_id=v['id'],
                    location=(v['lat'], v['lng']),
                    value=0.0,
                    confidence=random.uniform(0.6, 0.9),
                    severity=random.choice(["HAZARD", "ACCIDENT", "OBSTACLE"])
                ))

        self.events_history.extend(events)
        # Keep history bounded
        if len(self.events_history) > 10000:
            self.events_history = self.events_history[-5000:]

        return events
