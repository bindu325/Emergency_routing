"""
Perception app models — stores world state snapshots.
"""
from django.db import models

from apps.core.models import BaseModel


class WorldStateSnapshot(BaseModel):
    """A snapshot of the world state at a given simulation step."""

    simulation_step = models.IntegerField()

    # Vehicle data
    vehicles = models.JSONField(
        default=list,
        help_text="List of vehicle dicts: {id, lat, lng, speed, edge_id}",
    )
    emergency_vehicles = models.JSONField(
        default=list,
        help_text="Emergency vehicle positions and states",
    )

    # Traffic data
    traffic_density = models.JSONField(
        default=dict,
        help_text="Edge ID → density (0-1) mapping",
    )
    congestion_zones = models.JSONField(
        default=list,
        help_text="List of congested edge IDs",
    )

    # Hazards
    active_hazards = models.JSONField(
        default=list,
        help_text="List of hazard dicts: {type, edge_id, severity}",
    )

    # Signal states
    signal_states = models.JSONField(
        default=dict,
        help_text="Signal ID → phase mapping",
    )

    # Weather
    weather_condition = models.CharField(max_length=50, default="clear")
    visibility = models.FloatField(default=1.0, help_text="0-1 scale")

    # Reference
    emergency = models.ForeignKey(
        "emergency.EmergencyRequest",
        on_delete=models.CASCADE,
        related_name="world_snapshots",
        null=True,
        blank=True,
    )

    class Meta(BaseModel.Meta):
        verbose_name = "World State Snapshot"
        verbose_name_plural = "World State Snapshots"
        ordering = ["simulation_step"]

    def __str__(self):
        return f"WorldState @ Step {self.simulation_step}"
