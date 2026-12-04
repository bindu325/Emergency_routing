"""
Routing models — hospitals, routes, traffic signals, and route optimization data.
"""
from django.db import models

from apps.core.models import BaseModel


class Hospital(BaseModel):
    """Hospital with resource availability tracking."""

    name = models.CharField(max_length=200)
    address = models.TextField(blank=True, default="")

    # Location
    location_lat = models.FloatField()
    location_lng = models.FloatField()

    # Resource availability
    total_beds = models.IntegerField(default=100)
    available_beds = models.IntegerField(default=50)
    has_icu = models.BooleanField(default=True)
    icu_beds_available = models.IntegerField(default=5)
    has_trauma_center = models.BooleanField(default=False)
    has_burn_unit = models.BooleanField(default=False)
    emergency_staff_count = models.IntegerField(default=10)

    # Status
    is_active = models.BooleanField(default=True)
    accepting_emergencies = models.BooleanField(default=True)

    # SUMO network reference
    nearest_edge_id = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Nearest SUMO network edge ID",
    )

    class Meta(BaseModel.Meta):
        verbose_name = "Hospital"
        verbose_name_plural = "Hospitals"

    def __str__(self):
        return f"{self.name} (Beds: {self.available_beds}/{self.total_beds})"

    @property
    def is_available(self):
        """Check if hospital can accept emergency patients."""
        return self.is_active and self.accepting_emergencies and self.available_beds > 0


class TrafficSignal(BaseModel):
    """Traffic signal at an intersection."""

    class Phase(models.TextChoices):
        GREEN = "green", "Green"
        YELLOW = "yellow", "Yellow"
        RED = "red", "Red"

    intersection_id = models.CharField(
        max_length=100,
        unique=True,
        help_text="SUMO traffic light ID",
    )
    location_lat = models.FloatField(null=True, blank=True)
    location_lng = models.FloatField(null=True, blank=True)
    current_phase = models.CharField(
        max_length=10,
        choices=Phase.choices,
        default=Phase.RED,
    )

    # Green corridor status
    is_green_corridor = models.BooleanField(default=False)
    corridor_for_emergency = models.ForeignKey(
        "emergency.EmergencyRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="green_corridor_signals",
    )
    corridor_expires_at = models.DateTimeField(null=True, blank=True)

    class Meta(BaseModel.Meta):
        verbose_name = "Traffic Signal"
        verbose_name_plural = "Traffic Signals"

    def __str__(self):
        status = "🟢 CORRIDOR" if self.is_green_corridor else self.get_current_phase_display()
        return f"Signal {self.intersection_id} [{status}]"


class Route(BaseModel):
    """A computed route for an emergency vehicle."""

    emergency = models.ForeignKey(
        "emergency.EmergencyRequest",
        on_delete=models.CASCADE,
        related_name="routes",
    )

    # Route geometry
    path_geojson = models.JSONField(
        help_text="GeoJSON LineString of the route path",
    )
    edge_ids = models.JSONField(
        default=list,
        help_text="Ordered list of SUMO edge IDs",
    )

    # Metrics
    estimated_time = models.FloatField(help_text="Estimated travel time in seconds")
    distance = models.FloatField(help_text="Total distance in meters")
    congestion_score = models.FloatField(
        default=0.0,
        help_text="0.0 (clear) to 1.0 (fully congested)",
    )
    hazard_count = models.IntegerField(default=0)

    # Intelligence scores
    rl_score = models.FloatField(null=True, blank=True, help_text="RL agent confidence score")
    genai_explanation = models.TextField(blank=True, default="", help_text="GenAI reasoning")

    # Status
    is_active = models.BooleanField(default=True, help_text="Currently active route")
    replaced_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replaces",
        help_text="If rerouted, points to the new route",
    )

    class Meta(BaseModel.Meta):
        verbose_name = "Route"
        verbose_name_plural = "Routes"

    def __str__(self):
        active = "✅" if self.is_active else "❌"
        return f"{active} Route #{self.pk} for Emergency #{self.emergency_id} ({self.distance:.0f}m)"


class PerformanceMetric(BaseModel):
    """Captures performance metrics per simulation step."""

    emergency = models.ForeignKey(
        "emergency.EmergencyRequest",
        on_delete=models.CASCADE,
        related_name="metrics",
    )
    simulation_step = models.IntegerField()

    # Vehicle state
    vehicle_lat = models.FloatField()
    vehicle_lng = models.FloatField()
    vehicle_speed = models.FloatField(help_text="m/s")

    # Environment
    traffic_density = models.FloatField(default=0.0, help_text="0-1 scale")
    congestion_level = models.FloatField(default=0.0, help_text="0-1 scale")

    # Timing
    elapsed_time = models.FloatField(help_text="Seconds since dispatch")
    remaining_distance = models.FloatField(help_text="Meters to destination")

    # RL
    rl_reward = models.FloatField(null=True, blank=True)

    # Signal
    signals_in_corridor = models.IntegerField(default=0)

    class Meta(BaseModel.Meta):
        verbose_name = "Performance Metric"
        verbose_name_plural = "Performance Metrics"
        ordering = ["simulation_step"]

    def __str__(self):
        return f"Step {self.simulation_step} - Emergency #{self.emergency_id}"
