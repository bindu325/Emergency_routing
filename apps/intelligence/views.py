"""
Intelligence app API views.
"""
import threading

from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.emergency.models import EmergencyRequest
from .models import RLModelVersion, TrainingRun
from .serializers import RLModelVersionSerializer, TrainingRunSerializer
from .services.genai_route_advisor import GenAIRouteAdvisor
from .services.pipeline import (
    execute_emergency_pipeline,
    get_emergency_pipeline_trace,
    get_pipeline_telemetry,
    record_continuous_feedback,
    reroute_active_emergency,
)
from .services.rl_trainer import RLTrainer


class RLModelListView(generics.ListAPIView):
    """GET /api/intelligence/models/ — list all RL models."""
    queryset = RLModelVersion.objects.all()
    serializer_class = RLModelVersionSerializer


def _execute_rl_training_job(training_run_id):
    """Execute PPO training for a TrainingRun and update model activation state."""
    try:
        run = TrainingRun.objects.select_related("model_version").get(pk=training_run_id)
    except TrainingRun.DoesNotExist:
        return

    run.status = TrainingRun.Status.TRAINING
    run.save(update_fields=["status", "updated_at"])
    try:
        timesteps = max(128, min(int(run.total_timesteps or 1024), 10000))
        trainer = RLTrainer()
        trainer.train(total_timesteps=timesteps)
        run.status = TrainingRun.Status.COMPLETED
        run.current_timestep = timesteps
        run.training_log = f"Completed PPO training ({timesteps} timesteps) at {trainer.model_path}"
        run.save(update_fields=["status", "current_timestep", "training_log", "updated_at"])

        RLModelVersion.objects.exclude(pk=run.model_version_id).update(is_active=False)
        model_v = run.model_version
        model_v.model_path = trainer.active_model_path
        model_v.total_timesteps = timesteps
        model_v.is_active = True
        model_v.save(update_fields=["model_path", "total_timesteps", "is_active", "updated_at"])
    except Exception as exc:
        run.status = TrainingRun.Status.FAILED
        run.error_message = str(exc)
        run.save(update_fields=["status", "error_message", "updated_at"])


class TrainingRunListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/intelligence/training/ — list training runs
    POST /api/intelligence/training/ — trigger new RL training run
    """
    queryset = TrainingRun.objects.select_related("model_version").all()
    serializer_class = TrainingRunSerializer

    def perform_create(self, serializer):
        training_run = serializer.save()
        training_run.celery_task_id = f"thread_{training_run.id}"
        training_run.save(update_fields=["celery_task_id", "updated_at"])
        worker = threading.Thread(target=_execute_rl_training_job, args=(training_run.id,), daemon=True)
        worker.start()


@api_view(["POST"])
def genai_analyze(request):
    """POST /api/intelligence/genai/ — get GenAI scenario or hospital-route analysis."""
    if "origin_lat" in request.data and "origin_lng" in request.data:
        return _run_decide_route(request)

    advisor = GenAIRouteAdvisor()
    context = request.data.get("context", "")
    route_options = request.data.get("route_options", [])
    return Response(advisor.analyze_context(context=context, route_options=route_options))


def _run_decide_route(request):
    try:
        origin_lat = float(request.data.get("origin_lat"))
        origin_lng = float(request.data.get("origin_lng"))
    except (TypeError, ValueError):
        return Response(
            {"error": "Valid 'origin_lat' and 'origin_lng' coordinates are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    area_id = str(request.data.get("area_id") or "koramangala").strip()
    severity = str(request.data.get("severity") or "high").strip().lower()
    required_resources = request.data.get("required_resources")
    emergency_type = str(request.data.get("emergency_type") or "other").strip().lower()
    vehicle_id = str(request.data.get("vehicle_id") or "").strip()
    preferred_hospital_id = request.data.get("preferred_hospital_id") or request.data.get("target_hospital_id")
    decision_mode = str(request.data.get("decision_mode") or "ai_balanced").strip().lower()

    try:
        traffic_density = float(request.data.get("traffic_density", 0.35))
        avg_speed = float(request.data.get("avg_speed", 26.0))
        hazard_count = int(request.data.get("hazard_count", 0))
    except (TypeError, ValueError):
        traffic_density, avg_speed, hazard_count = 0.35, 26.0, 0

    result = execute_emergency_pipeline(
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        area_id=area_id,
        emergency_type=emergency_type,
        priority=severity if severity in {"critical", "high", "medium", "low"} else "high",
        vehicle_id=vehicle_id,
        required_resources=required_resources,
        preferred_hospital_id=preferred_hospital_id,
        decision_mode=decision_mode,
        traffic_density=traffic_density,
        avg_speed=avg_speed,
        hazard_count=hazard_count,
    )
    if not result:
        return Response(
            {"error": "No accepting hospitals with available beds found in the Live Map network."},
            status=status.HTTP_404_NOT_FOUND,
        )
    return Response(result)


@api_view(["POST"])
def genai_decide_route(request):
    """
    POST /api/intelligence/genai/decide-route/
    Runs Perception -> MAS/BDI -> RL + GenAI -> Decision Support and returns selected hospital + path.
    """
    return _run_decide_route(request)


@api_view(["POST"])
def pipeline_feedback(request):
    """POST /api/intelligence/pipeline/feedback/ — continuous simulation telemetry feedback."""
    emergency_id = request.data.get("emergency_id")
    if not emergency_id:
        return Response({"error": "emergency_id is required."}, status=status.HTTP_400_BAD_REQUEST)
    try:
        res = record_continuous_feedback(
            emergency_id=int(emergency_id),
            simulation_step=request.data.get("simulation_step", 0),
            vehicle_lat=request.data.get("vehicle_lat", 0.0),
            vehicle_lng=request.data.get("vehicle_lng", 0.0),
            vehicle_speed=request.data.get("vehicle_speed", 0.0),
            traffic_density=request.data.get("traffic_density", 0.0),
            congestion_level=request.data.get("congestion_level", 0.0),
            elapsed_time=request.data.get("elapsed_time", 0.0),
            remaining_distance=request.data.get("remaining_distance", 0.0),
            signals_in_corridor=request.data.get("signals_in_corridor", 0),
            status_value=request.data.get("status"),
        )
        return Response(res)
    except Exception as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
def pipeline_telemetry(request):
    """GET /api/intelligence/pipeline/telemetry/ — cross-layer system architecture telemetry."""
    return Response(get_pipeline_telemetry())


@api_view(["GET"])
def emergency_pipeline_trace(request, emergency_id):
    """GET /api/intelligence/pipeline/trace/<id>/ — per-emergency 6-layer decision trace."""
    try:
        return Response(get_emergency_pipeline_trace(emergency_id))
    except EmergencyRequest.DoesNotExist:
        return Response({"error": "Emergency request not found."}, status=status.HTTP_404_NOT_FOUND)


@api_view(["POST"])
def pipeline_reroute(request):
    """POST /api/intelligence/pipeline/reroute/ — trigger dynamic hazard detour / hospital switch."""
    emergency_id = request.data.get("emergency_id")
    if not emergency_id:
        return Response({"error": "emergency_id is required."}, status=status.HTTP_400_BAD_REQUEST)
    try:
        res = reroute_active_emergency(
            int(emergency_id),
            current_lat=request.data.get("current_lat"),
            current_lng=request.data.get("current_lng"),
            hazard_lat=request.data.get("hazard_lat"),
            hazard_lng=request.data.get("hazard_lng"),
            avoid_current_hospital=bool(request.data.get("avoid_current_hospital", False)),
            decision_mode=str(request.data.get("decision_mode") or "ai_balanced").strip().lower(),
            reason=str(request.data.get("reason") or "Traffic hazard detected along corridor"),
        )
    except EmergencyRequest.DoesNotExist:
        return Response({"error": "Emergency request not found."}, status=status.HTTP_404_NOT_FOUND)
    except (TypeError, ValueError) as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    if not res:
        return Response(
            {"error": "No alternate hospital/route available inside Live Map limits."},
            status=status.HTTP_404_NOT_FOUND,
        )
    return Response(res)


@api_view(["POST"])
def pipeline_train_rl(request):
    """POST /api/intelligence/pipeline/train-rl/ — train & activate PPO route selection policy."""
    from .services.rl_routing_env import RouteSelectionEnv

    try:
        timesteps = max(256, min(int(request.data.get("timesteps", 1024)), 10000))
    except (TypeError, ValueError):
        timesteps = 1024

    model_v, _ = RLModelVersion.objects.get_or_create(
        name="EVRS PPO Route Policy v1",
        defaults={
            "algorithm": RLModelVersion.Algorithm.PPO,
            "model_path": "ml_models/routing_ppo_model.zip",
            "total_timesteps": timesteps,
        },
    )
    run = TrainingRun.objects.create(
        model_version=model_v,
        status=TrainingRun.Status.TRAINING,
        total_timesteps=timesteps,
        learning_rate=3e-4,
        batch_size=64,
    )

    try:
        trainer = RLTrainer()
        trainer.train(total_timesteps=timesteps)
        model = trainer.load_model()

        # Evaluate trained PPO policy vs baseline index-0 heuristic over 12 episodes
        env = RouteSelectionEnv(max_candidates=5)
        ppo_rewards = []
        base_rewards = []
        for ep in range(12):
            obs, _ = env.reset(seed=42 + ep)
            action, _ = model.predict(obs, deterministic=True)
            _, r_ppo, _, _, _ = env.step(int(action))
            _, r_base, _, _, _ = env.step(0)
            ppo_rewards.append(r_ppo)
            base_rewards.append(r_base)

        avg_ppo = round(sum(ppo_rewards) / len(ppo_rewards), 2)
        avg_base = sum(base_rewards) / len(base_rewards)
        improvement = round(((abs(avg_base) - abs(avg_ppo)) / max(abs(avg_base), 1.0)) * 100.0, 1)

        run.status = TrainingRun.Status.COMPLETED
        run.current_timestep = timesteps
        run.final_reward = avg_ppo
        run.training_log = f"Trained {trainer.backend} policy ({timesteps} steps); avg reward={avg_ppo}"
        run.save(update_fields=["status", "current_timestep", "final_reward", "training_log", "updated_at"])

        RLModelVersion.objects.exclude(pk=model_v.id).update(is_active=False)
        model_v.model_path = trainer.active_model_path
        model_v.total_timesteps = timesteps
        model_v.training_episodes = 12
        model_v.avg_reward = avg_ppo
        model_v.improvement_over_baseline = improvement
        model_v.is_active = True
        model_v.save()

        return Response(
            {
                "status": "completed",
                "backend": trainer.backend,
                "model_name": model_v.name,
                "timesteps": timesteps,
                "avg_reward": avg_ppo,
                "improvement_over_baseline": improvement,
                "model_path": trainer.active_model_path,
            }
        )
    except Exception as exc:
        run.status = TrainingRun.Status.FAILED
        run.error_message = str(exc)
        run.save(update_fields=["status", "error_message", "updated_at"])
        return Response({"error": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
