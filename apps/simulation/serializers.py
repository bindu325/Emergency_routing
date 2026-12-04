"""
Simulation app serializers.
"""
from rest_framework import serializers

from .models import SimulationEvent, SimulationRun


class SimulationRunSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(
        source="get_status_display", read_only=True)

    class Meta:
        model = SimulationRun
        fields = [
            "id", "status", "status_display", "sumo_config_path", "use_gui",
            "max_steps", "step_length", "current_step",
            "started_at", "completed_at", "celery_task_id",
            "total_emergencies", "avg_travel_time", "avg_distance", "total_reroutes",
            "error_message", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "current_step", "started_at", "completed_at",
            "celery_task_id", "total_emergencies", "avg_travel_time",
            "avg_distance", "total_reroutes", "error_message",
            "created_at", "updated_at",
        ]


class SimulationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulationEvent
        fields = "__all__"
