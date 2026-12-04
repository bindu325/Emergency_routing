"""
Intelligence app models — RL model versioning and training run tracking.
"""
from django.db import models

from apps.core.models import BaseModel


class RLModelVersion(BaseModel):
    """Tracks versions of trained RL models."""

    class Algorithm(models.TextChoices):
        PPO = "ppo", "PPO"
        DQN = "dqn", "DQN"
        A2C = "a2c", "A2C"

    name = models.CharField(max_length=100)
    algorithm = models.CharField(max_length=10, choices=Algorithm.choices, default=Algorithm.PPO)
    model_path = models.CharField(max_length=500, help_text="Path to saved model file")

    # Training info
    total_timesteps = models.IntegerField(default=0)
    training_episodes = models.IntegerField(default=0)

    # Performance
    avg_reward = models.FloatField(null=True, blank=True)
    avg_travel_time = models.FloatField(null=True, blank=True)
    improvement_over_baseline = models.FloatField(
        null=True,
        blank=True,
        help_text="Percentage improvement over shortest-path baseline",
    )

    # Status
    is_active = models.BooleanField(
        default=False,
        help_text="Currently deployed model for inference",
    )

    class Meta(BaseModel.Meta):
        verbose_name = "RL Model Version"
        verbose_name_plural = "RL Model Versions"

    def __str__(self):
        active = "🟢" if self.is_active else "⚪"
        return f"{active} {self.name} ({self.get_algorithm_display()}) - {self.total_timesteps} steps"


class TrainingRun(BaseModel):
    """Tracks individual RL training runs."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        TRAINING = "training", "Training"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    model_version = models.ForeignKey(
        RLModelVersion,
        on_delete=models.CASCADE,
        related_name="training_runs",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)

    # Configuration
    learning_rate = models.FloatField(default=3e-4)
    batch_size = models.IntegerField(default=64)
    total_timesteps = models.IntegerField(default=100000)
    reward_config = models.JSONField(default=dict, blank=True)

    # Progress
    current_timestep = models.IntegerField(default=0)
    celery_task_id = models.CharField(max_length=255, blank=True, default="")

    # Results
    final_reward = models.FloatField(null=True, blank=True)
    training_log = models.TextField(blank=True, default="")
    error_message = models.TextField(blank=True, default="")

    class Meta(BaseModel.Meta):
        verbose_name = "Training Run"
        verbose_name_plural = "Training Runs"

    def __str__(self):
        return f"Training #{self.pk} [{self.get_status_display()}] - {self.current_timestep}/{self.total_timesteps}"
