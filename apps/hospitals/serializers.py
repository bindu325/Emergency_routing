"""
Hospital management serializers for DRF API.
"""
from rest_framework import serializers

from apps.routing.models import Hospital
from apps.simulation.services.location_profiles import (
    LIVE_MAP_BOUNDS,
    is_within_live_map_bounds,
    resolve_live_map_area,
)
from .models import HospitalAdmission, HospitalResourceLog
from .services import HospitalManagementError, validate_hospital_capacity


class HospitalManageSerializer(serializers.ModelSerializer):
    """Full hospital serializer with occupancy metrics, Live Map zone, and validation."""

    is_available = serializers.BooleanField(read_only=True)
    occupied_beds = serializers.SerializerMethodField()
    occupancy_rate = serializers.SerializerMethodField()
    status_label = serializers.SerializerMethodField()
    active_admissions_count = serializers.SerializerMethodField()
    incoming_en_route = serializers.SerializerMethodField()
    area_id = serializers.SerializerMethodField()
    area_name = serializers.SerializerMethodField()

    class Meta:
        model = Hospital
        fields = [
            "id",
            "name",
            "address",
            "location_lat",
            "location_lng",
            "area_id",
            "area_name",
            "total_beds",
            "available_beds",
            "occupied_beds",
            "occupancy_rate",
            "has_icu",
            "icu_beds_available",
            "has_trauma_center",
            "has_burn_unit",
            "emergency_staff_count",
            "is_active",
            "accepting_emergencies",
            "is_available",
            "status_label",
            "active_admissions_count",
            "incoming_en_route",
            "nearest_edge_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_incoming_en_route(self, obj):
        from apps.emergency.models import EmergencyRequest
        return obj.emergency_requests.filter(status=EmergencyRequest.Status.IN_TRANSIT).count()

    def get_occupied_beds(self, obj):
        return max(0, obj.total_beds - obj.available_beds)

    def get_occupancy_rate(self, obj):
        if obj.total_beds <= 0:
            return 0.0
        occupied = max(0, obj.total_beds - obj.available_beds)
        return round((occupied / obj.total_beds) * 100, 1)

    def get_status_label(self, obj):
        if not obj.is_active:
            return "Inactive"
        if not obj.accepting_emergencies:
            return "Diverting"
        if obj.available_beds <= 0:
            return "Full"
        if obj.total_beds > 0 and (obj.available_beds / obj.total_beds) <= 0.15:
            return "Limited"
        return "Accepting"

    def get_active_admissions_count(self, obj):
        if hasattr(obj, "active_admissions_annotated"):
            return obj.active_admissions_annotated
        return obj.admissions.filter(
            status__in=[HospitalAdmission.Status.INCOMING, HospitalAdmission.Status.ADMITTED]
        ).count()

    def get_area_id(self, obj):
        return resolve_live_map_area(obj.location_lat, obj.location_lng)[0]

    def get_area_name(self, obj):
        return resolve_live_map_area(obj.location_lat, obj.location_lng)[1]

    def validate(self, attrs):
        instance = self.instance
        total_beds = attrs.get("total_beds", instance.total_beds if instance else 100)
        available_beds = attrs.get("available_beds", instance.available_beds if instance else 50)
        has_icu = attrs.get("has_icu", instance.has_icu if instance else True)
        icu_beds = attrs.get("icu_beds_available", instance.icu_beds_available if instance else 5)
        staff_count = attrs.get("emergency_staff_count", instance.emergency_staff_count if instance else 10)
        lat = attrs.get("location_lat", instance.location_lat if instance else None)
        lng = attrs.get("location_lng", instance.location_lng if instance else None)

        if lat is not None and lng is not None and not is_within_live_map_bounds(lat, lng):
            raise serializers.ValidationError(
                {
                    "location_lat": (
                        f"Coordinates must fall within the Live Map coverage area "
                        f"(lat {LIVE_MAP_BOUNDS['min_lat']}–{LIVE_MAP_BOUNDS['max_lat']}, "
                        f"lng {LIVE_MAP_BOUNDS['min_lng']}–{LIVE_MAP_BOUNDS['max_lng']})."
                    )
                }
            )

        if not has_icu:
            attrs["icu_beds_available"] = 0
            icu_beds = 0

        try:
            validate_hospital_capacity(total_beds, available_beds, icu_beds, staff_count)
        except HospitalManagementError as exc:
            raise serializers.ValidationError(str(exc))

        return attrs


class HospitalAdmissionSerializer(serializers.ModelSerializer):
    """Serializer for hospital patient admissions."""

    hospital_name = serializers.CharField(source="hospital.name", read_only=True)
    bed_type_display = serializers.CharField(source="get_bed_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    severity_display = serializers.CharField(source="get_severity_display", read_only=True)

    class Meta:
        model = HospitalAdmission
        fields = [
            "id",
            "hospital",
            "hospital_name",
            "emergency",
            "patient_name",
            "case_code",
            "vehicle_id",
            "bed_type",
            "bed_type_display",
            "severity",
            "severity_display",
            "status",
            "status_display",
            "notes",
            "admitted_at",
            "discharged_at",
            "created_at",
        ]
        read_only_fields = ["id", "status", "admitted_at", "discharged_at", "created_at"]


class HospitalResourceLogSerializer(serializers.ModelSerializer):
    """Serializer for hospital resource audit trail entries."""

    hospital_name = serializers.CharField(source="hospital.name", read_only=True)
    action_display = serializers.CharField(source="get_action_display", read_only=True)

    class Meta:
        model = HospitalResourceLog
        fields = [
            "id",
            "hospital",
            "hospital_name",
            "action",
            "action_display",
            "previous_available_beds",
            "new_available_beds",
            "previous_icu_beds",
            "new_icu_beds",
            "note",
            "created_at",
        ]
