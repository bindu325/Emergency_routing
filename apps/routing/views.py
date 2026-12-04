"""
Routing app API views.
"""
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Hospital, PerformanceMetric, Route, TrafficSignal
from .serializers import (
    HospitalSerializer,
    PerformanceMetricSerializer,
    RouteSerializer,
    TrafficSignalSerializer,
)


class HospitalListView(generics.ListAPIView):
    """GET /api/routing/hospitals/ — list all hospitals with availability."""
    queryset = Hospital.objects.filter(is_active=True)
    serializer_class = HospitalSerializer


class HospitalDetailView(generics.RetrieveAPIView):
    """GET /api/routing/hospitals/<id>/ — single hospital detail."""
    queryset = Hospital.objects.all()
    serializer_class = HospitalSerializer


class RouteListView(generics.ListAPIView):
    """GET /api/routing/routes/?emergency=<id> — routes for an emergency."""
    serializer_class = RouteSerializer

    def get_queryset(self):
        queryset = Route.objects.all()
        emergency_id = self.request.query_params.get("emergency")
        if emergency_id:
            queryset = queryset.filter(emergency_id=emergency_id)
        return queryset


class TrafficSignalListView(generics.ListAPIView):
    """GET /api/routing/signals/ — all traffic signals."""
    queryset = TrafficSignal.objects.all()
    serializer_class = TrafficSignalSerializer


class MetricsListView(generics.ListAPIView):
    """GET /api/routing/metrics/?emergency=<id> — performance metrics."""
    serializer_class = PerformanceMetricSerializer

    def get_queryset(self):
        queryset = PerformanceMetric.objects.all()
        emergency_id = self.request.query_params.get("emergency")
        if emergency_id:
            queryset = queryset.filter(emergency_id=emergency_id)
        return queryset


@api_view(["GET"])
def routing_summary(request):
    """GET /api/routing/summary/ — overall routing statistics and KPI outcomes."""
    from django.db.models import Avg
    from apps.routing.services.outcome_metrics import get_system_outcome_metrics

    stats = {
        "total_hospitals": Hospital.objects.filter(is_active=True).count(),
        "available_hospitals": Hospital.objects.filter(
            is_active=True, accepting_emergencies=True, available_beds__gt=0
        ).count(),
        "total_routes_computed": Route.objects.count(),
        "active_corridors": TrafficSignal.objects.filter(is_green_corridor=True).count(),
    }

    route_stats = Route.objects.filter(is_active=True).aggregate(
        avg_time=Avg("estimated_time"),
        avg_distance=Avg("distance"),
        avg_congestion=Avg("congestion_score"),
    )
    stats.update(route_stats)
    sys_outcomes = get_system_outcome_metrics(limit=20)
    stats["outcomes"] = {
        "travel_time": sys_outcomes["travel_time"],
        "energy_efficiency": sys_outcomes["energy_efficiency"],
        "congestion": sys_outcomes["congestion"],
        "flow": sys_outcomes["flow"],
    }
    return Response(stats)


@api_view(["GET"])
def routing_outcomes(request):
    """
    GET /api/routing/outcomes/
    Returns final project outcome parameters:
    travel_time, energy_efficiency, congestion, flow + mission breakdown.
    """
    from rest_framework import status
    from apps.emergency.models import EmergencyRequest
    from apps.routing.services.outcome_metrics import compute_mission_outcomes, get_system_outcome_metrics

    em_id = request.query_params.get("emergency")
    if em_id:
        try:
            em = EmergencyRequest.objects.select_related("assigned_hospital").get(pk=int(em_id))
        except (EmergencyRequest.DoesNotExist, ValueError):
            return Response({"error": "Emergency request not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(compute_mission_outcomes(em))

    area_id = request.query_params.get("area") or None
    try:
        limit = max(1, min(100, int(request.query_params.get("limit", 25))))
    except (TypeError, ValueError):
        limit = 25
    return Response(get_system_outcome_metrics(area_id=area_id, limit=limit))
