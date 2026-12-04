"""
Django Admin registration for all project models.
"""
from django.contrib import admin

from apps.agents.models import AgentLog, AgentMessage
from apps.emergency.models import DispatchLog, EmergencyRequest
from apps.hospitals.models import HospitalAdmission, HospitalResourceLog
from apps.intelligence.models import RLModelVersion, TrainingRun
from apps.perception.models import WorldStateSnapshot
from apps.routing.models import Hospital, PerformanceMetric, Route, TrafficSignal
from apps.simulation.models import SimulationEvent, SimulationRun


# ──── Emergency ────


class DispatchLogInline(admin.TabularInline):
    model = DispatchLog
    extra = 0
    readonly_fields = ["event_type", "message", "created_at"]


@admin.register(EmergencyRequest)
class EmergencyRequestAdmin(admin.ModelAdmin):
    list_display = ["id", "emergency_type", "priority", "status", "assigned_hospital", "created_at"]
    list_filter = ["status", "priority", "emergency_type"]
    search_fields = ["description", "vehicle_id"]
    inlines = [DispatchLogInline]
    readonly_fields = ["created_at", "updated_at"]


# ──── Routing ────


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display = ["name", "available_beds", "total_beds", "has_icu", "is_active", "accepting_emergencies"]
    list_filter = ["is_active", "accepting_emergencies", "has_icu", "has_trauma_center"]
    search_fields = ["name", "address"]
    list_editable = ["available_beds", "is_active", "accepting_emergencies"]


# ──── Hospitals Management ────


@admin.register(HospitalAdmission)
class HospitalAdmissionAdmin(admin.ModelAdmin):
    list_display = ["id", "patient_name", "hospital", "bed_type", "severity", "status", "admitted_at"]
    list_filter = ["status", "bed_type", "severity", "hospital"]
    search_fields = ["patient_name", "case_code", "vehicle_id"]
    readonly_fields = ["admitted_at", "discharged_at", "created_at", "updated_at"]


@admin.register(HospitalResourceLog)
class HospitalResourceLogAdmin(admin.ModelAdmin):
    list_display = [
        "id", "hospital", "action", "previous_available_beds", "new_available_beds",
        "previous_icu_beds", "new_icu_beds", "created_at",
    ]
    list_filter = ["action", "hospital"]
    search_fields = ["note", "hospital__name"]
    readonly_fields = ["created_at"]


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ["id", "emergency", "distance", "estimated_time", "congestion_score", "is_active", "created_at"]
    list_filter = ["is_active"]
    readonly_fields = ["created_at"]


@admin.register(TrafficSignal)
class TrafficSignalAdmin(admin.ModelAdmin):
    list_display = ["intersection_id", "current_phase", "is_green_corridor", "corridor_for_emergency"]
    list_filter = ["current_phase", "is_green_corridor"]


@admin.register(PerformanceMetric)
class PerformanceMetricAdmin(admin.ModelAdmin):
    list_display = ["emergency", "simulation_step", "vehicle_speed", "congestion_level", "rl_reward"]
    list_filter = ["emergency"]


# ──── Simulation ────


class SimulationEventInline(admin.TabularInline):
    model = SimulationEvent
    extra = 0


@admin.register(SimulationRun)
class SimulationRunAdmin(admin.ModelAdmin):
    list_display = ["id", "status", "current_step", "max_steps", "total_emergencies", "created_at"]
    list_filter = ["status"]
    inlines = [SimulationEventInline]
    readonly_fields = ["created_at", "updated_at", "started_at", "completed_at"]


# ──── Agents ────


@admin.register(AgentLog)
class AgentLogAdmin(admin.ModelAdmin):
    list_display = ["simulation_step", "agent_type", "action", "emergency", "created_at"]
    list_filter = ["agent_type"]
    search_fields = ["action", "reasoning"]


@admin.register(AgentMessage)
class AgentMessageAdmin(admin.ModelAdmin):
    list_display = ["simulation_step", "sender_type", "receiver_type", "message_type", "is_processed"]
    list_filter = ["sender_type", "receiver_type", "is_processed"]


# ──── Intelligence ────


@admin.register(RLModelVersion)
class RLModelVersionAdmin(admin.ModelAdmin):
    list_display = ["name", "algorithm", "total_timesteps", "avg_reward", "is_active", "created_at"]
    list_filter = ["algorithm", "is_active"]


@admin.register(TrainingRun)
class TrainingRunAdmin(admin.ModelAdmin):
    list_display = ["id", "model_version", "status", "current_timestep", "total_timesteps", "final_reward"]
    list_filter = ["status"]


# ──── Perception ────


@admin.register(WorldStateSnapshot)
class WorldStateSnapshotAdmin(admin.ModelAdmin):
    list_display = ["simulation_step", "weather_condition", "emergency", "created_at"]
    list_filter = ["weather_condition"]


# ──── Admin site customization ────

admin.site.site_header = "🚑 Emergency Vehicle Routing System"
admin.site.site_title = "EVRS Admin"
admin.site.index_title = "System Management"
