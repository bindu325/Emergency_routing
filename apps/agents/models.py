"""
Agents app models — logs agent decisions and inter-agent messages.
"""
from django.db import models

from apps.core.models import BaseModel


class AgentLog(BaseModel):
    """Logs decisions made by individual agents."""

    class AgentType(models.TextChoices):
        AMBULANCE = "ambulance", "Ambulance Agent"
        TRAFFIC = "traffic", "Traffic Agent"
        SIGNAL = "signal", "Signal Agent"
        HOSPITAL = "hospital", "Hospital Agent"
        COORDINATOR = "coordinator", "Coordinator Agent"
        BDI = "bdi", "BDI Engine"

    simulation_step = models.IntegerField()
    agent_type = models.CharField(max_length=20, choices=AgentType.choices)
    agent_id = models.CharField(max_length=50, default="")

    # Decision details
    action = models.CharField(max_length=100)
    reasoning = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    # BDI state snapshot (for BDI agent type)
    beliefs = models.JSONField(null=True, blank=True)
    desires = models.JSONField(null=True, blank=True)
    intentions = models.JSONField(null=True, blank=True)

    # Reference
    emergency = models.ForeignKey(
        "emergency.EmergencyRequest",
        on_delete=models.CASCADE,
        related_name="agent_logs",
        null=True,
        blank=True,
    )

    class Meta(BaseModel.Meta):
        verbose_name = "Agent Log"
        verbose_name_plural = "Agent Logs"
        ordering = ["simulation_step", "agent_type"]

    def __str__(self):
        return f"[Step {self.simulation_step}] {self.get_agent_type_display()}: {self.action}"


class AgentMessage(BaseModel):
    """Messages exchanged between agents."""

    sender_type = models.CharField(max_length=20, choices=AgentLog.AgentType.choices)
    receiver_type = models.CharField(max_length=20, choices=AgentLog.AgentType.choices)
    simulation_step = models.IntegerField()
    message_type = models.CharField(max_length=50)
    content = models.JSONField(default=dict)
    is_processed = models.BooleanField(default=False)

    emergency = models.ForeignKey(
        "emergency.EmergencyRequest",
        on_delete=models.CASCADE,
        related_name="agent_messages",
        null=True,
        blank=True,
    )

    class Meta(BaseModel.Meta):
        verbose_name = "Agent Message"
        verbose_name_plural = "Agent Messages"

    def __str__(self):
        return f"[Step {self.simulation_step}] {self.sender_type} → {self.receiver_type}: {self.message_type}"
