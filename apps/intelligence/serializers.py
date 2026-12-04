"""
Intelligence app serializers.
"""
from rest_framework import serializers

from .models import RLModelVersion, TrainingRun


class RLModelVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = RLModelVersion
        fields = "__all__"


class TrainingRunSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = TrainingRun
        fields = [
            "id", "model_version", "status", "status_display",
            "learning_rate", "batch_size", "total_timesteps", "reward_config",
            "current_timestep", "celery_task_id",
            "final_reward", "error_message",
            "created_at", "updated_at",
        ]
