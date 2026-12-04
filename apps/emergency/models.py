"""
Emergency dispatch models — manages emergency requests and dispatch logging.
"""
from django.db import models

from apps.core.models import BaseModel


class EmergencyRequest(BaseModel):
    """Represents an emergency request from dispatch."""

    class Priority(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        DISPATCHED = "dispatched", "Dispatched"
        IN_TRANSIT = "in_transit", "In Transit"
        REROUTING = "rerouting", "Rerouting"
        ARRIVED = "arrived", "Arrived"
        CANCELLED = "cancelled", "Cancelled"

    class EmergencyType(models.TextChoices):
        CARDIAC = "cardiac", "Cardiac Emergency"
        TRAUMA = "trauma", "Trauma / Accident"
        FIRE = "fire", "Fire Emergency"
        RESPIRATORY = "respiratory", "Respiratory Emergency"
        STROKE = "stroke", "Stroke"
        OTHER = "other", "Other"

    # Location of the emergency
    origin_lat = models.FloatField(help_text="Latitude of emergency origin")
    origin_lng = models.FloatField(help_text="Longitude of emergency origin")

    # Emergency details
    emergency_type = models.CharField(
        max_length=20,
        choices=EmergencyType.choices,
        default=EmergencyType.OTHER,
    )
    priority = models.CharField(
        max_length=10,
        choices=Priority.choices,
        default=Priority.HIGH,
    )
    description = models.TextField(blank=True, default="")

    # Status tracking
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    # Assigned resources
    assigned_hospital = models.ForeignKey(
        "routing.Hospital",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="emergency_requests",
    )
    vehicle_id = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="SUMO vehicle ID assigned to this emergency",
    )

    # Simulation reference
    simulation_run = models.ForeignKey(
        "simulation.SimulationRun",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="emergencies",
    )

    # Performance metrics
    total_travel_time = models.FloatField(null=True, blank=True, help_text="Seconds")
    total_distance = models.FloatField(null=True, blank=True, help_text="Meters")
    reroute_count = models.IntegerField(default=0)

    class Meta(BaseModel.Meta):
        verbose_name = "Emergency Request"
        verbose_name_plural = "Emergency Requests"

    def __str__(self):
        return f"Emergency #{self.pk} [{self.get_priority_display()}] - {self.get_status_display()}"


class DispatchLog(BaseModel):
    """Logs individual events during emergency dispatch."""

    class EventType(models.TextChoices):
        DISPATCHED = "dispatched", "Vehicle Dispatched"
        ROUTE_COMPUTED = "route_computed", "Route Computed"
        REROUTED = "rerouted", "Vehicle Rerouted"
        SIGNAL_PRIORITY = "signal_priority", "Signal Priority Requested"
        HOSPITAL_CHANGED = "hospital_changed", "Hospital Changed"
        ARRIVED = "arrived", "Vehicle Arrived"
        ERROR = "error", "Error Occurred"

    emergency = models.ForeignKey(
        EmergencyRequest,
        on_delete=models.CASCADE,
        related_name="dispatch_logs",
    )
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    message = models.TextField(default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta(BaseModel.Meta):
        verbose_name = "Dispatch Log"
        verbose_name_plural = "Dispatch Logs"

    def __str__(self):
        return f"[{self.get_event_type_display()}] Emergency #{self.emergency_id}"
