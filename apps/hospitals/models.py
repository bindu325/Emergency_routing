"""
Hospital management models — patient admissions and resource audit logs.
Hospital core capacity records reside in apps.routing.models.Hospital.
"""
from django.db import models
from django.utils import timezone

from apps.core.models import BaseModel


class HospitalAdmission(BaseModel):
    """Tracks emergency patient admissions and bed occupancy at a hospital."""

    class BedType(models.TextChoices):
        GENERAL = "general", "General / ER Bed"
        ICU = "icu", "ICU Bed"

    class Status(models.TextChoices):
        INCOMING = "incoming", "Incoming (En Route)"
        ADMITTED = "admitted", "Admitted"
        DISCHARGED = "discharged", "Discharged"
        DIVERTED = "diverted", "Diverted"

    class Severity(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    hospital = models.ForeignKey(
        "routing.Hospital",
        on_delete=models.CASCADE,
        related_name="admissions",
    )
    emergency = models.ForeignKey(
        "emergency.EmergencyRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hospital_admissions",
    )
    patient_name = models.CharField(max_length=150)
    case_code = models.CharField(max_length=50, blank=True, default="")
    vehicle_id = models.CharField(max_length=50, blank=True, default="")
    bed_type = models.CharField(
        max_length=15,
        choices=BedType.choices,
        default=BedType.GENERAL,
    )
    severity = models.CharField(
        max_length=15,
        choices=Severity.choices,
        default=Severity.HIGH,
    )
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ADMITTED,
    )
    notes = models.TextField(blank=True, default="")
    admitted_at = models.DateTimeField(default=timezone.now)
    discharged_at = models.DateTimeField(null=True, blank=True)

    class Meta(BaseModel.Meta):
        verbose_name = "Hospital Admission"
        verbose_name_plural = "Hospital Admissions"

    def __str__(self):
        return f"{self.patient_name} @ {self.hospital.name} [{self.get_status_display()}]"


class HospitalResourceLog(BaseModel):
    """Audit trail for hospital capacity, bed adjustments, and diversion events."""

    class Action(models.TextChoices):
        CREATED = "created", "Hospital Registered"
        UPDATED = "updated", "Capacity Updated"
        BED_ADJUSTED = "bed_adjusted", "Beds Adjusted"
        DIVERSION_ON = "diversion_on", "Diversion Activated"
        DIVERSION_OFF = "diversion_off", "Diversion Cleared"
        ADMITTED = "admitted", "Patient Admitted"
        DISCHARGED = "discharged", "Patient Discharged"

    hospital = models.ForeignKey(
        "routing.Hospital",
        on_delete=models.CASCADE,
        related_name="resource_logs",
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    previous_available_beds = models.IntegerField(default=0)
    new_available_beds = models.IntegerField(default=0)
    previous_icu_beds = models.IntegerField(default=0)
    new_icu_beds = models.IntegerField(default=0)
    note = models.TextField(blank=True, default="")

    class Meta(BaseModel.Meta):
        verbose_name = "Hospital Resource Log"
        verbose_name_plural = "Hospital Resource Logs"

    def __str__(self):
        return f"[{self.get_action_display()}] {self.hospital.name}"
