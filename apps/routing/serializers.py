"""
Routing app serializers for DRF API.
"""
from rest_framework import serializers

from .models import Hospital, PerformanceMetric, Route, TrafficSignal


class HospitalSerializer(serializers.ModelSerializer):
    is_available = serializers.BooleanField(read_only=True)

    class Meta:
        model = Hospital
        fields = [
            "id", "name", "address", "location_lat", "location_lng",
            "total_beds", "available_beds", "has_icu", "icu_beds_available",
            "has_trauma_center", "has_burn_unit", "emergency_staff_count",
            "is_active", "accepting_emergencies", "is_available",
            "created_at", "updated_at",
        ]


class TrafficSignalSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrafficSignal
        fields = [
            "id", "intersection_id", "location_lat", "location_lng",
            "current_phase", "is_green_corridor", "corridor_for_emergency",
            "corridor_expires_at",
        ]


class RouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Route
        fields = [
            "id", "emergency", "path_geojson", "edge_ids",
            "estimated_time", "distance", "congestion_score", "hazard_count",
            "rl_score", "genai_explanation", "is_active", "replaced_by",
            "created_at",
        ]


class PerformanceMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = PerformanceMetric
        fields = [
            "id", "emergency", "simulation_step",
            "vehicle_lat", "vehicle_lng", "vehicle_speed",
            "traffic_density", "congestion_level",
            "elapsed_time", "remaining_distance",
            "rl_reward", "signals_in_corridor",
        ]
