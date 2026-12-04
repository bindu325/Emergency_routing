"""
Simulation models — tracks simulation runs and configuration.
"""
from django.db import models

from apps.core.models import BaseModel


class SimulationRun(BaseModel):
    """Represents a single simulation execution."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    # Status
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    # Configuration
    sumo_config_path = models.CharField(
        max_length=500, default="sumo_config/city.sumocfg")
    use_gui = models.BooleanField(default=False, help_text="Run SUMO with GUI")
    max_steps = models.IntegerField(
        default=10000, help_text="Max simulation steps")
    step_length = models.FloatField(
        default=1.0, help_text="Simulation step length in seconds")

    # Execution tracking
    current_step = models.IntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    celery_task_id = models.CharField(max_length=255, blank=True, default="")

    # Summary metrics (populated on completion)
    total_emergencies = models.IntegerField(default=0)
    avg_travel_time = models.FloatField(null=True, blank=True)
    avg_distance = models.FloatField(null=True, blank=True)
    total_reroutes = models.IntegerField(default=0)

    # Error tracking
    error_message = models.TextField(blank=True, default="")

    class Meta(BaseModel.Meta):
        verbose_name = "Simulation Run"
        verbose_name_plural = "Simulation Runs"

    def __str__(self):
        return f"Simulation #{self.pk} [{self.get_status_display()}] - Step {self.current_step}"


class SimulationEvent(BaseModel):
    """Events injected during simulation (accidents, congestion, road closures)."""

    class EventType(models.TextChoices):
        ACCIDENT = "accident", "Accident"
        CONGESTION = "congestion", "Heavy Congestion"
        ROAD_CLOSURE = "road_closure", "Road Closure"
        WEATHER = "weather", "Weather Hazard"
        CONSTRUCTION = "construction", "Construction"

    simulation = models.ForeignKey(
        SimulationRun,
        on_delete=models.CASCADE,
        related_name="events",
    )
    event_type = models.CharField(max_length=20, choices=EventType.choices)

    # Location
    location_lat = models.FloatField()
    location_lng = models.FloatField()
    edge_id = models.CharField(
        max_length=100, blank=True, default="", help_text="SUMO edge ID")

    # Timing
    trigger_step = models.IntegerField(
        help_text="Simulation step to trigger this event")
    duration_steps = models.IntegerField(
        default=100, help_text="How long the event lasts")
    is_active = models.BooleanField(default=False)

    # Severity
    severity = models.FloatField(
        default=0.5, help_text="0.0 (minor) to 1.0 (severe)")
    description = models.TextField(blank=True, default="")

    class Meta(BaseModel.Meta):
        verbose_name = "Simulation Event"
        verbose_name_plural = "Simulation Events"

    def __str__(self):
        return f"[{self.get_event_type_display()}] at step {self.trigger_step} (severity: {self.severity})"
