"""
Simulation app API views.
"""
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.core.cache import cache
import uuid

from .models import SimulationRun
from .serializers import SimulationRunSerializer
from .services.location_profiles import get_all_profiles, get_profile


class SimulationListView(generics.ListCreateAPIView):
    """
    GET  /api/simulation/         — list all simulation runs
    POST /api/simulation/         — create a new simulation run
    """
    queryset = SimulationRun.objects.all()
    serializer_class = SimulationRunSerializer


@api_view(["POST"])
def start_simulation(request, pk=None):
    """POST /api/simulation/start/ or /api/simulation/<id>/start/ — start a simulation run via Celery."""
    from .tasks import run_simulation_task

    if pk is None:
        # Generic start: grab the first pending or create a new one
        sim = SimulationRun.objects.filter(
            status=SimulationRun.Status.PENDING).first()
        if not sim:
            sim = SimulationRun.objects.create(
                sumo_config_path="sumo_config/city.sumocfg", use_gui=False)
    else:
        try:
            sim = SimulationRun.objects.get(pk=pk)
        except SimulationRun.DoesNotExist:
            return Response({"error": "Simulation not found"}, status=status.HTTP_404_NOT_FOUND)

    if sim.status == SimulationRun.Status.RUNNING:
        return Response({"error": "Simulation is already running"}, status=status.HTTP_400_BAD_REQUEST)

    # Trigger via threading instead of celery since Redis is not available
    import threading
    sim.celery_task_id = f"thread_{sim.id}"
    sim.status = SimulationRun.Status.PENDING
    sim.save()

    def run_in_thread():
        # Call the task function directly (Celery wrapper injects self)
        run_simulation_task(sim.id)

    thread = threading.Thread(target=run_in_thread)
    thread.daemon = True
    thread.start()

    return Response(SimulationRunSerializer(sim).data)


@api_view(["POST"])
def stop_simulation(request, pk=None):
    """POST /api/simulation/stop/ or /api/simulation/<id>/stop/ — stop a running simulation."""
    if pk is None:
        sim = SimulationRun.objects.filter(
            status=SimulationRun.Status.RUNNING).first()
        if not sim:
            return Response({"error": "No running simulation found"}, status=status.HTTP_404_NOT_FOUND)
    else:
        try:
            sim = SimulationRun.objects.get(pk=pk)
        except SimulationRun.DoesNotExist:
            return Response({"error": "Simulation not found"}, status=status.HTTP_404_NOT_FOUND)

    from config.celery import app as celery_app
    if sim.celery_task_id and not str(sim.celery_task_id).startswith("thread_"):
        try:
            celery_app.control.revoke(sim.celery_task_id, terminate=True)
        except Exception:
            pass  # Ignore celery errors in dev mode

    sim.status = SimulationRun.Status.CANCELLED
    sim.save()

    return Response(SimulationRunSerializer(sim).data)


@api_view(["GET"])
def simulation_status(request, pk):
    """GET /api/simulation/<id>/status/ — get current simulation status."""
    try:
        sim = SimulationRun.objects.get(pk=pk)
    except SimulationRun.DoesNotExist:
        return Response({"error": "Simulation not found"}, status=status.HTTP_404_NOT_FOUND)

    return Response(SimulationRunSerializer(sim).data)


@api_view(["POST"])
def dispatch_ambulance(request):
    """POST /api/simulation/dispatch/ — Manually dispatch an EV."""
    data = request.data
    start_edge = data.get("start_edge")
    end_edge = data.get("end_edge")
    ev_type = data.get("ev_type", "ambulance")

    if not start_edge or not end_edge:
        return Response({"error": "start_edge and end_edge are required"}, status=status.HTTP_400_BAD_REQUEST)

    prefix = "fire_" if ev_type == "fire_engine" else "amb_"
    veh_id = f"{prefix}{uuid.uuid4().hex[:8]}"

    pending = cache.get("pending_dispatches", [])
    pending.append({
        "id": veh_id,
        "start": start_edge,
        "end": end_edge
    })
    cache.set("pending_dispatches", pending)

    return Response({"status": "dispatched", "vehicle_id": veh_id})


@api_view(["GET"])
def location_profiles_list(request):
    """GET /api/simulation/locations/ — list all available simulation location profiles."""
    profiles = get_all_profiles()
    return Response(profiles)


@api_view(["GET"])
def location_profile_detail(request, profile_id):
    """GET /api/simulation/locations/<profile_id>/ — get a single location profile."""
    profile = get_profile(profile_id)
    if not profile:
        return Response({"error": "Location profile not found"}, status=status.HTTP_404_NOT_FOUND)
    return Response(profile)
