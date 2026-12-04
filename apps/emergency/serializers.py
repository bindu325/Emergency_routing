"""
Emergency app serializers for DRF API.
"""
from rest_framework import serializers

from .models import DispatchLog, EmergencyRequest


class DispatchLogSerializer(serializers.ModelSerializer):
    event_type_display = serializers.CharField(source="get_event_type_display", read_only=True)

    class Meta:
        model = DispatchLog
        fields = [
            "id", "emergency", "event_type", "event_type_display",
            "message", "metadata", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class EmergencyRequestSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)
    type_display = serializers.CharField(source="get_emergency_type_display", read_only=True)
    assigned_hospital_name = serializers.CharField(source="assigned_hospital.name", read_only=True, default=None)
    assigned_hospital_detail = serializers.SerializerMethodField()
    active_route = serializers.SerializerMethodField()
    dispatch_logs = DispatchLogSerializer(many=True, read_only=True)

    class Meta:
        model = EmergencyRequest
        fields = [
            "id", "origin_lat", "origin_lng", "emergency_type", "type_display",
            "priority", "priority_display", "description", "status", "status_display",
            "assigned_hospital", "assigned_hospital_name", "assigned_hospital_detail",
            "active_route", "vehicle_id", "simulation_run",
            "total_travel_time", "total_distance", "reroute_count",
            "dispatch_logs", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "vehicle_id", "simulation_run",
            "total_travel_time", "total_distance", "reroute_count",
            "created_at", "updated_at",
        ]

    def get_assigned_hospital_detail(self, obj):
        h = obj.assigned_hospital
        if not h:
            return None
        return {
            "id": h.id,
            "name": h.name,
            "lat": h.location_lat,
            "lng": h.location_lng,
            "available_beds": h.available_beds,
            "total_beds": h.total_beds,
            "icu_beds_available": h.icu_beds_available,
        }

    def get_active_route(self, obj):
        route = obj.routes.filter(is_active=True).first()
        if not route or not route.path_geojson:
            return None
        coords = route.path_geojson.get("coordinates") or []
        return {
            "path": [[c[1], c[0]] for c in coords],
            "distance_m": route.distance,
            "estimated_time_s": route.estimated_time,
            "rl_score": route.rl_score,
            "analysis": route.genai_explanation,
        }


class EmergencyCreateSerializer(serializers.ModelSerializer):
    """Simplified serializer for creating emergency requests."""

    class Meta:
        model = EmergencyRequest
        fields = ["origin_lat", "origin_lng", "emergency_type", "priority", "description"]
