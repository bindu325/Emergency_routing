"""
Emergency app API views.
"""
from datetime import timedelta
from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.intelligence.services.pipeline import execute_emergency_pipeline, record_continuous_feedback
from apps.routing.models import TrafficSignal
from apps.simulation.services.location_profiles import resolve_live_map_area
from .models import DispatchLog, EmergencyRequest
from .serializers import EmergencyCreateSerializer, EmergencyRequestSerializer


def _reconcile_stale_in_transit():
    """Mark abandoned in-transit requests as arrived once well past their travel ETA."""
    now = timezone.now()
    in_transit = EmergencyRequest.objects.filter(status=EmergencyRequest.Status.IN_TRANSIT)
    for em in in_transit:
        max_wait_s = max(180.0, (em.total_travel_time or 180.0) + 120.0)
        if now - em.created_at > timedelta(seconds=max_wait_s):
            record_continuous_feedback(
                emergency_id=em.id,
                elapsed_time=em.total_travel_time or max_wait_s,
                remaining_distance=0.0,
                status_value=EmergencyRequest.Status.ARRIVED,
            )


class EmergencyListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/emergency/         — list all emergency requests
    POST /api/emergency/         — create a new emergency request & execute routing pipeline
    """
    queryset = EmergencyRequest.objects.select_related("assigned_hospital").all()

    def get_queryset(self):
        qs = super().get_queryset()
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return qs

    def get_serializer_class(self):
        if self.request.method == "POST":
            return EmergencyCreateSerializer
        return EmergencyRequestSerializer

    def list(self, request, *args, **kwargs):
        _reconcile_stale_in_transit()
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        emergency = serializer.save()

        area_id = request.data.get("area_id") or resolve_live_map_area(
            emergency.origin_lat, emergency.origin_lng
        )[0]
        preferred_hospital_id = (
            request.data.get("preferred_hospital_id")
            or request.data.get("target_hospital_id")
            or request.data.get("assigned_hospital")
        )
        decision_mode = str(request.data.get("decision_mode") or "ai_balanced").strip().lower()
        required_resources = request.data.get("required_resources")
        execute_emergency_pipeline(
            origin_lat=emergency.origin_lat,
            origin_lng=emergency.origin_lng,
            area_id=area_id,
            emergency_type=emergency.emergency_type,
            priority=emergency.priority,
            description=emergency.description,
            required_resources=required_resources,
            preferred_hospital_id=preferred_hospital_id,
            decision_mode=decision_mode,
            existing_emergency=emergency,
        )
        emergency.refresh_from_db()
        out = EmergencyRequestSerializer(emergency)
        return Response(out.data, status=status.HTTP_201_CREATED)


class EmergencyDetailView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/emergency/<id>/   — get emergency details with dispatch logs
    PATCH /api/emergency/<id>/   — update emergency (e.g., cancel)
    """
    queryset = EmergencyRequest.objects.prefetch_related("dispatch_logs").all()
    serializer_class = EmergencyRequestSerializer

    def perform_update(self, serializer):
        prev_status = serializer.instance.status
        instance = serializer.save()
        if (
            instance.status == EmergencyRequest.Status.CANCELLED
            and prev_status != EmergencyRequest.Status.CANCELLED
        ):
            TrafficSignal.objects.filter(corridor_for_emergency=instance).update(
                is_green_corridor=False, corridor_for_emergency=None
            )
            DispatchLog.objects.create(
                emergency=instance,
                event_type=DispatchLog.EventType.ERROR,
                message=f"Emergency #{instance.id} cancelled by operator",
                metadata={"previous_status": prev_status},
            )


@api_view(["GET"])
def emergency_stats(request):
    """GET /api/emergency/stats/ — summary statistics."""
    _reconcile_stale_in_transit()
    stats = EmergencyRequest.objects.aggregate(
        total=Count("id"),
        pending=Count("id", filter=Q(status="pending")),
        in_transit=Count("id", filter=Q(status="in_transit")),
        arrived=Count("id", filter=Q(status="arrived")),
        avg_travel_time=Avg("total_travel_time"),
        avg_distance=Avg("total_distance"),
    )
    return Response(stats)
