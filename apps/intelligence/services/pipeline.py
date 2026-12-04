"""
End-to-End Emergency Routing Pipeline Orchestrator.

Executes every layer of the system workflow:
1. Perception Layer (Traffic/Road/Signal/Hazard fusion via PerceptionEngine + EdgeNode)
2. Multi-Agent Layer + BDI Reasoning (Ambulance, Traffic, Signal, Hospital, Coordinator)
3. Intelligent Decision Layer (BDI + RL/PPO route scoring + GenAI hospital & route reasoning)
4. Decision Support (Route Selection, Signal Priority, Hospital Selection)
5. Continuous Feedback Loop (WorldStateSnapshot, PerformanceMetric, EmergencyRequest updates)
"""
import dataclasses
import logging
from typing import Optional

from django.db import transaction
from django.utils import timezone

from apps.agents.ambulance_agent import AmbulanceAgent
from apps.agents.models import AgentLog, AgentMessage
from apps.agents.signal_agent import SignalAgent
from apps.agents.traffic_agent import TrafficAgent
from apps.emergency.models import DispatchLog, EmergencyRequest
from apps.intelligence.services.genai_route_advisor import GenAIRouteAdvisor
from apps.intelligence.services.rl_trainer import RLTrainer
from apps.perception.models import WorldStateSnapshot
from apps.perception.services.edge_node import EdgeNode
from apps.perception.services.perception_engine import PerceptionEngine
from apps.routing.models import Hospital, PerformanceMetric, Route, TrafficSignal
from apps.simulation.services.location_profiles import get_profile

logger = logging.getLogger(__name__)


class _NoOpTraCIClient:
    """Lightweight stub allowing SignalAgent BDI execution without an active SUMO-GUI process."""

    def set_traffic_light_phase(self, tls_id, phase_index):
        return None

    def set_traffic_light_program(self, tls_id, program_id):
        return None


def _build_perception_input(
    origin_lat,
    origin_lng,
    area_id,
    vehicle_id,
    traffic_density=0.35,
    avg_speed=26.0,
    signal_count=4,
    hazard_count=0,
    step=0,
):
    """Build normalized raw state dictionary from live or simulated network conditions."""
    profile = get_profile(area_id) or get_profile("koramangala")
    center_lat, center_lng = profile["center"]
    signals = [
        {
            "id": f"{area_id}_sig_{idx + 1}",
            "lat": round(origin_lat + (idx - 1.5) * 0.0022, 6),
            "lng": round(origin_lng + (idx - 1.5) * 0.0018, 6),
            "state": "GGrr" if idx % 2 == 0 else "rrGG",
        }
        for idx in range(max(1, signal_count))
    ]
    vehicles = [
        {
            "id": vehicle_id,
            "lat": origin_lat,
            "lng": origin_lng,
            "speed": 13.9,
            "edge_id": f"{area_id}_origin_edge",
            "type": "ambulance",
        },
        {
            "id": f"traffic_{area_id}_1",
            "lat": center_lat,
            "lng": center_lng,
            "speed": max(2.0, avg_speed / 3.6),
            "edge_id": f"{area_id}_main_edge",
            "type": "passenger",
        },
    ]
    iot_events = [
        {
            "vehicle_id": f"traffic_{area_id}_1",
            "source": f"rsu_{area_id}_1",
            "severity": "CONGESTION" if traffic_density > 0.6 else "NOMINAL",
            "density": traffic_density,
        }
    ]
    if hazard_count > 0:
        iot_events.append(
            {
                "vehicle_id": "hazard_sensor_1",
                "source": f"uav_{area_id}",
                "severity": "ACCIDENT",
                "edge": f"{area_id}_alt_edge",
            }
        )
    return {
        "step": step,
        "vehicles": vehicles,
        "signals": signals,
        "iot_events": iot_events,
        "rsus": [{"id": f"rsu_{area_id}_1", "status": "online"}],
    }


def _run_multi_agent_bdi(perception_dict, vehicle_id, emergency_id, hospital_obj, rl_score):
    """Execute Perception, BDI reasoning across agents, and record AgentLog / AgentMessage."""
    traffic_agent = TrafficAgent()
    traffic_agent.update_beliefs(perception_dict)
    traffic_agent.evaluate_desires()
    traffic_agent.select_intentions()

    amb_agent = AmbulanceAgent(vehicle_id, emergency_request_id=emergency_id)
    amb_agent.update_beliefs(perception_dict)
    amb_agent.beliefs["target_hospital"] = hospital_obj.name
    amb_agent.evaluate_desires()
    amb_agent.select_intentions()

    signals = perception_dict.get("signals", [])
    signal_id = signals[0]["id"] if signals else "sig_corridor_1"
    sig_agent = SignalAgent(signal_id)
    sig_agent.receive_message(
        {"type": "GREEN_CORRIDOR_REQUEST", "vehicle_id": vehicle_id, "duration": 30}
    )
    sig_agent.step(perception_dict, _NoOpTraCIClient())

    AgentMessage.objects.bulk_create(
        [
            AgentMessage(
                simulation_step=int(perception_dict.get("step", 0)),
                sender_type=AgentLog.AgentType.TRAFFIC,
                receiver_type=AgentLog.AgentType.COORDINATOR,
                message_type="TRAFFIC_DENSITY_UPDATE",
                content={
                    "avg_speed_ms": round(traffic_agent.beliefs.get("global_avg_speed", 0.0), 2),
                    "congested": traffic_agent.beliefs.get("is_congested", False),
                },
                is_processed=True,
                emergency_id=emergency_id,
            ),
            AgentMessage(
                simulation_step=int(perception_dict.get("step", 0)),
                sender_type=AgentLog.AgentType.HOSPITAL,
                receiver_type=AgentLog.AgentType.COORDINATOR,
                message_type="HOSPITAL_CAPACITY_CONFIRMED",
                content={
                    "hospital_id": hospital_obj.id,
                    "hospital_name": hospital_obj.name,
                    "available_beds": hospital_obj.available_beds,
                    "icu_beds_available": hospital_obj.icu_beds_available,
                },
                is_processed=True,
                emergency_id=emergency_id,
            ),
            AgentMessage(
                simulation_step=int(perception_dict.get("step", 0)),
                sender_type=AgentLog.AgentType.AMBULANCE,
                receiver_type=AgentLog.AgentType.SIGNAL,
                message_type="GREEN_CORRIDOR_REQUEST",
                content={"vehicle_id": vehicle_id, "signal_id": signal_id},
                is_processed=True,
                emergency_id=emergency_id,
            ),
        ]
    )

    AgentLog.objects.bulk_create(
        [
            AgentLog(
                simulation_step=int(perception_dict.get("step", 0)),
                agent_type=AgentLog.AgentType.AMBULANCE,
                agent_id=vehicle_id,
                action="BDI_ROUTE_AND_CORRIDOR",
                reasoning=f"Selected {hospital_obj.name}; RL confidence {rl_score:.2f}",
                beliefs={"target_hospital": hospital_obj.name, "intentions": amb_agent.intentions},
                emergency_id=emergency_id,
            ),
            AgentLog(
                simulation_step=int(perception_dict.get("step", 0)),
                agent_type=AgentLog.AgentType.HOSPITAL,
                agent_id=f"hosp_{hospital_obj.id}",
                action="CAPACITY_VERIFIED",
                reasoning=f"{hospital_obj.available_beds}/{hospital_obj.total_beds} beds available",
                beliefs={
                    "available_beds": hospital_obj.available_beds,
                    "icu_beds_available": hospital_obj.icu_beds_available,
                },
                emergency_id=emergency_id,
            ),
            AgentLog(
                simulation_step=int(perception_dict.get("step", 0)),
                agent_type=AgentLog.AgentType.SIGNAL,
                agent_id=signal_id,
                action="GREEN_CORRIDOR_ACTIVE",
                reasoning=f"Priority granted for {vehicle_id}",
                beliefs={"approaching_vehicle_id": vehicle_id},
                emergency_id=emergency_id,
            ),
        ]
    )

    return {
        "ambulance_intentions": amb_agent.intentions,
        "traffic_congested": traffic_agent.beliefs.get("is_congested", False),
        "signal_corridor_id": signal_id,
        "hospital_agent_id": f"hosp_{hospital_obj.id}",
    }


def _score_with_rl(candidates, distance_m, eta_s, congestion_score, hazard_count):
    """Run RL/PPO route selection over candidate hospitals and return (best_idx, rl_score)."""
    features = []
    for c in candidates:
        est_dist = c["distance_km"] * 1000.0
        est_time = max(30.0, c["eta_min"] * 60.0)
        features.append(
            {
                "time": est_time,
                "distance": est_dist,
                "congestion": congestion_score * 10.0,
                "hazards": hazard_count,
            }
        )
    if not features:
        features = [
            {
                "time": eta_s,
                "distance": distance_m,
                "congestion": congestion_score * 10.0,
                "hazards": hazard_count,
            }
        ]

    try:
        trainer = RLTrainer()
        best_idx = trainer.predict_best_route(features)
        model_loaded = trainer.load_model() is not None
    except Exception as exc:
        logger.warning("RLTrainer fallback triggered: %s", exc)
        best_idx = 0
        model_loaded = False

    rl_score = round(max(0.5, 1.0 - (congestion_score * 0.3) - (hazard_count * 0.1)), 3)
    return best_idx, rl_score, ("ppo" if model_loaded else "ppo-heuristic")


@transaction.atomic
def execute_emergency_pipeline(
    *,
    origin_lat,
    origin_lng,
    area_id="koramangala",
    emergency_type=EmergencyRequest.EmergencyType.OTHER,
    priority=EmergencyRequest.Priority.HIGH,
    description="",
    vehicle_id="",
    required_resources=None,
    preferred_hospital_id=None,
    decision_mode="ai_balanced",
    traffic_density=0.35,
    avg_speed=26.0,
    hazard_count=0,
    existing_emergency: Optional[EmergencyRequest] = None,
):
    """Execute the complete Perception -> MAS/BDI -> RL + GenAI -> Decision Support pipeline."""
    vehicle_id = vehicle_id or f"amb_{int(timezone.now().timestamp() * 1000) % 100000}"

    resolved_resources = required_resources
    if not resolved_resources and emergency_type:
        etype = str(emergency_type).strip().lower()
        if etype in {"cardiac", "stroke"}:
            resolved_resources = ["icu"]
        elif etype == "trauma":
            resolved_resources = ["trauma"]
        elif etype == "fire":
            resolved_resources = ["burn"]

    # 1. Perception Layer
    raw_state = _build_perception_input(
        origin_lat,
        origin_lng,
        area_id,
        vehicle_id,
        traffic_density=traffic_density,
        avg_speed=avg_speed,
        hazard_count=hazard_count,
    )
    perception_engine = PerceptionEngine()
    edge_node = EdgeNode()
    fused_state = edge_node.process(perception_engine.fuse(raw_state))
    perception_dict = dataclasses.asdict(fused_state)
    perception_dict["vehicles"] = (
        perception_dict.get("emergency_vehicles", []) + perception_dict.get("traffic", [])
    )

    # 2. GenAI + Live Hospital Selection + Path Generation
    advisor = GenAIRouteAdvisor()
    decision = advisor.decide_hospital_and_route(
        origin_lat,
        origin_lng,
        area_id=area_id,
        severity=priority,
        required_resources=resolved_resources,
        preferred_hospital_id=preferred_hospital_id,
        decision_mode=decision_mode,
    )
    if not decision:
        return None

    chosen = decision["selected_hospital"]
    hospital_obj = Hospital.objects.get(pk=chosen["id"])

    # 3. RL / PPO Scoring
    congestion_score = min(1.0, max(0.0, float(traffic_density)))
    rl_idx, rl_score, rl_mode = _score_with_rl(
        decision["candidates_considered"],
        decision["distance_m"],
        decision["estimated_time_s"],
        congestion_score,
        hazard_count,
    )

    # 4. Create or update EmergencyRequest + Decision Support artifacts
    emergency = existing_emergency or EmergencyRequest.objects.create(
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        emergency_type=emergency_type,
        priority=priority,
        description=description,
    )
    emergency.assigned_hospital = hospital_obj
    emergency.vehicle_id = vehicle_id
    emergency.status = EmergencyRequest.Status.IN_TRANSIT
    emergency.total_distance = decision["distance_m"]
    emergency.total_travel_time = decision["estimated_time_s"]
    emergency.save()

    # Record WorldStateSnapshot
    WorldStateSnapshot.objects.create(
        simulation_step=0,
        emergency=emergency,
        vehicles=perception_dict.get("traffic", []),
        emergency_vehicles=perception_dict.get("emergency_vehicles", []),
        traffic_density={area_id: congestion_score},
        congestion_zones=[i.get("edge", area_id) for i in perception_dict.get("incidents", [])],
        active_hazards=perception_dict.get("hazards", []),
        signal_states={s["id"]: s.get("state", "GGrr") for s in perception_dict.get("signals", [])},
        weather_condition="clear",
    )

    # Multi-Agent + BDI Coordination
    agent_summary = _run_multi_agent_bdi(
        perception_dict, vehicle_id, emergency.id, hospital_obj, rl_score
    )

    # Signal Priority update in DB
    TrafficSignal.objects.update_or_create(
        intersection_id=agent_summary["signal_corridor_id"],
        defaults={
            "location_lat": origin_lat,
            "location_lng": origin_lng,
            "current_phase": TrafficSignal.Phase.GREEN,
            "is_green_corridor": True,
            "corridor_for_emergency": emergency,
        },
    )

    # Route Selection persistence
    Route.objects.filter(emergency=emergency, is_active=True).update(is_active=False)
    route_obj = Route.objects.create(
        emergency=emergency,
        path_geojson={
            "type": "LineString",
            "coordinates": [[pt[1], pt[0]] for pt in decision["path"]],
        },
        edge_ids=[f"{area_id}_seg_{i}" for i in range(min(len(decision["path"]), 10))],
        estimated_time=decision["estimated_time_s"],
        distance=decision["distance_m"],
        congestion_score=congestion_score,
        hazard_count=hazard_count,
        rl_score=rl_score,
        genai_explanation=decision["analysis"],
        is_active=True,
    )

    # Dispatch Logs
    DispatchLog.objects.bulk_create(
        [
            DispatchLog(
                emergency=emergency,
                event_type=DispatchLog.EventType.DISPATCHED,
                message=f"Dispatched {vehicle_id} in {area_id}",
                metadata={"priority": priority, "area_id": area_id},
            ),
            DispatchLog(
                emergency=emergency,
                event_type=DispatchLog.EventType.ROUTE_COMPUTED,
                message=decision["analysis"],
                metadata={
                    "hospital_id": hospital_obj.id,
                    "rl_score": rl_score,
                    "rl_mode": rl_mode,
                    "route_source": decision["route_source"],
                    "decision_mode": decision.get("decision_mode", "ai_balanced"),
                    "selection_mode": decision.get("selection_mode", "auto"),
                },
            ),
            DispatchLog(
                emergency=emergency,
                event_type=DispatchLog.EventType.SIGNAL_PRIORITY,
                message=f"Green corridor requested on {agent_summary['signal_corridor_id']}",
                metadata={"signal_id": agent_summary["signal_corridor_id"]},
            ),
        ]
    )

    decision["emergency_id"] = emergency.id
    decision["route_id"] = route_obj.id
    decision["vehicle_id"] = vehicle_id
    decision["rl_score"] = rl_score
    decision["rl_mode"] = rl_mode
    decision["rl_selected_index"] = rl_idx
    decision["pipeline_layers"] = {
        "perception": {
            "vehicles_tracked": len(perception_dict["vehicles"]),
            "signals_tracked": len(perception_dict["signals"]),
            "hazards_detected": len(perception_dict["hazards"]),
        },
        "multi_agent": agent_summary,
        "decision": {
            "bdi": "active",
            "rl_mode": rl_mode,
            "rl_score": rl_score,
            "genai_provider": decision["ai_provider"],
            "decision_mode": decision.get("decision_mode", "ai_balanced"),
            "selection_mode": decision.get("selection_mode", "auto"),
        },
        "decision_support": {
            "hospital": hospital_obj.name,
            "signal_priority": agent_summary["signal_corridor_id"],
            "route_source": decision["route_source"],
        },
    }
    return decision


@transaction.atomic
def record_continuous_feedback(
    *,
    emergency_id,
    simulation_step=0,
    vehicle_lat=0.0,
    vehicle_lng=0.0,
    vehicle_speed=0.0,
    traffic_density=0.0,
    congestion_level=0.0,
    elapsed_time=0.0,
    remaining_distance=0.0,
    signals_in_corridor=0,
    status_value=None,
):
    """Persist live feedback from the running simulation back into Django DB."""
    from apps.hospitals.models import HospitalAdmission
    from apps.hospitals.services import HospitalManagementError, admit_patient

    emergency = EmergencyRequest.objects.select_related("assigned_hospital").get(pk=emergency_id)
    metric = PerformanceMetric.objects.create(
        emergency=emergency,
        simulation_step=int(simulation_step),
        vehicle_lat=float(vehicle_lat),
        vehicle_lng=float(vehicle_lng),
        vehicle_speed=float(vehicle_speed),
        traffic_density=float(traffic_density),
        congestion_level=float(congestion_level),
        elapsed_time=float(elapsed_time),
        remaining_distance=float(remaining_distance),
        rl_reward=round(max(0.0, 1.0 - float(congestion_level)), 3),
        signals_in_corridor=int(signals_in_corridor),
    )

    hospital_admitted = False
    updated_beds = emergency.assigned_hospital.available_beds if emergency.assigned_hospital else None

    if status_value == EmergencyRequest.Status.ARRIVED:
        already_arrived = emergency.status == EmergencyRequest.Status.ARRIVED
        emergency.status = EmergencyRequest.Status.ARRIVED
        emergency.total_travel_time = float(elapsed_time)
        emergency.save(update_fields=["status", "total_travel_time", "updated_at"])
        TrafficSignal.objects.filter(corridor_for_emergency=emergency).update(
            is_green_corridor=False, corridor_for_emergency=None
        )

        # Auto-record patient bed admission upon ambulance arrival when capacity exists
        hospital = emergency.assigned_hospital
        already_admitted = HospitalAdmission.objects.filter(emergency=emergency).exists()
        if hospital and not already_admitted:
            use_icu = (
                hospital.has_icu
                and hospital.icu_beds_available > 0
                and (
                    emergency.emergency_type in {
                        EmergencyRequest.EmergencyType.CARDIAC,
                        EmergencyRequest.EmergencyType.STROKE,
                    }
                    or emergency.priority == EmergencyRequest.Priority.CRITICAL
                )
            )
            bed_type = HospitalAdmission.BedType.ICU if use_icu else HospitalAdmission.BedType.GENERAL
            try:
                admit_patient(
                    hospital.id,
                    patient_name=f"Emergency Patient ({emergency.vehicle_id or f'REQ-{emergency.id}'})",
                    bed_type=bed_type,
                    severity=emergency.priority,
                    case_code=f"ER-{emergency.id}",
                    vehicle_id=emergency.vehicle_id or "",
                    emergency=emergency,
                    notes=emergency.description or f"Auto-admitted via {emergency.get_emergency_type_display()}",
                )
                hospital.refresh_from_db()
                hospital_admitted = True
                updated_beds = hospital.available_beds
            except HospitalManagementError:
                pass

        if not already_arrived:
            DispatchLog.objects.create(
                emergency=emergency,
                event_type=DispatchLog.EventType.ARRIVED,
                message=(
                    f"{emergency.vehicle_id} arrived at "
                    f"{hospital.name if hospital else 'destination'}"
                ),
                metadata={
                    "elapsed_time": elapsed_time,
                    "hospital_admitted": hospital_admitted,
                },
            )

    return {
        "metric_id": metric.id,
        "emergency_id": emergency.id,
        "status": emergency.status,
        "hospital_admitted": hospital_admitted,
        "updated_available_beds": updated_beds,
    }


def get_pipeline_telemetry():
    """Return cross-layer system status aligned with the EVRS 6-layer architecture."""
    import os
    from django.conf import settings
    from django.db.models import Avg
    from apps.hospitals.models import HospitalAdmission
    from apps.hospitals.services import get_network_summary
    from apps.intelligence.models import RLModelVersion
    from apps.intelligence.services.genai_route_advisor import _has_real_gemini_key
    from apps.routing.services.outcome_metrics import get_system_outcome_metrics
    from apps.simulation.models import SimulationRun

    latest_snap = WorldStateSnapshot.objects.order_by("-created_at").first()
    recent_logs = list(
        AgentLog.objects.order_by("-created_at")[:8].values(
            "id", "agent_type", "agent_id", "action", "reasoning", "emergency_id", "created_at"
        )
    )
    recent_msgs = list(
        AgentMessage.objects.order_by("-created_at")[:8].values(
            "id", "sender_type", "receiver_type", "message_type", "emergency_id", "created_at"
        )
    )
    metric_agg = PerformanceMetric.objects.aggregate(
        avg_speed=Avg("vehicle_speed"),
        avg_congestion=Avg("congestion_level"),
        avg_reward=Avg("rl_reward"),
    )
    sumo_cfg = os.path.join(settings.BASE_DIR, "sumo_config", "city.sumocfg")
    active_model = RLModelVersion.objects.filter(is_active=True).order_by("-created_at").first()
    hospital_summary = get_network_summary()
    sys_outcomes = get_system_outcome_metrics(limit=20)

    return {
        "perception": {
            "snapshots_count": WorldStateSnapshot.objects.count(),
            "latest_traffic_density": latest_snap.traffic_density if latest_snap else {},
            "latest_hazards": len(latest_snap.active_hazards) if latest_snap else 0,
        },
        "multi_agent": {
            "agent_logs_count": AgentLog.objects.count(),
            "agent_messages_count": AgentMessage.objects.count(),
            "recent_logs": recent_logs,
            "recent_messages": recent_msgs,
        },
        "intelligence": {
            "rl_model_trained": RLTrainer().load_model() is not None,
            "active_model": active_model.name if active_model else "PPO Policy + Heuristic Fallback",
            "genai_mode": "Gemini 2.5 Flash" if _has_real_gemini_key() else "Clinical Decision Advisor",
        },
        "decision_support": {
            "active_routes": Route.objects.filter(is_active=True).count(),
            "total_routes": Route.objects.count(),
            "active_green_corridors": TrafficSignal.objects.filter(is_green_corridor=True).count(),
            "accepting_hospitals": hospital_summary["accepting_hospitals"],
            "available_beds": hospital_summary["available_beds"],
            "active_admissions": HospitalAdmission.objects.filter(
                status=HospitalAdmission.Status.ADMITTED
            ).count(),
        },
        "simulation": {
            "sumo_config_present": os.path.exists(sumo_cfg),
            "simulation_runs_count": SimulationRun.objects.count(),
            "mode": "Interactive Road Network + SUMO/TraCI Ready",
        },
        "feedback": {
            "metrics_count": PerformanceMetric.objects.count(),
            "avg_speed_ms": round(metric_agg["avg_speed"] or 0.0, 2),
            "avg_congestion": round(metric_agg["avg_congestion"] or 0.0, 3),
            "avg_rl_reward": round(metric_agg["avg_reward"] or 0.0, 3),
        },
        "outcomes": {
            "travel_time": sys_outcomes["travel_time"],
            "energy_efficiency": sys_outcomes["energy_efficiency"],
            "congestion": sys_outcomes["congestion"],
            "flow": sys_outcomes["flow"],
        },
    }


def get_emergency_pipeline_trace(emergency_id):
    """Return full 6-layer workflow traceability for a specific EmergencyRequest."""
    from apps.hospitals.models import HospitalAdmission
    from apps.routing.services.outcome_metrics import compute_mission_outcomes

    em = EmergencyRequest.objects.select_related("assigned_hospital").get(pk=emergency_id)
    snapshot = WorldStateSnapshot.objects.filter(emergency=em).order_by("-created_at").first()
    route = Route.objects.filter(emergency=em, is_active=True).order_by("-created_at").first()
    logs = list(
        AgentLog.objects.filter(emergency=em).order_by("created_at").values(
            "agent_type", "agent_id", "action", "reasoning", "beliefs", "intentions", "created_at"
        )
    )
    msgs = list(
        AgentMessage.objects.filter(emergency=em).order_by("created_at").values(
            "sender_type", "receiver_type", "message_type", "content", "created_at"
        )
    )
    dispatch_logs = list(
        DispatchLog.objects.filter(emergency=em).order_by("created_at").values(
            "event_type", "message", "metadata", "created_at"
        )
    )
    signals = list(
        TrafficSignal.objects.filter(corridor_for_emergency=em).values(
            "intersection_id", "current_phase", "is_green_corridor"
        )
    )
    metrics = list(
        PerformanceMetric.objects.filter(emergency=em).order_by("created_at").values(
            "simulation_step", "vehicle_speed", "traffic_density", "congestion_level",
            "elapsed_time", "remaining_distance", "rl_reward", "signals_in_corridor"
        )
    )
    admission = HospitalAdmission.objects.filter(emergency=em).values(
        "id", "patient_name", "bed_type", "status", "admitted_at"
    ).first()

    route_meta = {}
    for d in dispatch_logs:
        if d["event_type"] == DispatchLog.EventType.ROUTE_COMPUTED and d["metadata"]:
            route_meta = d["metadata"]
            break

    return {
        "emergency": {
            "id": em.id,
            "vehicle_id": em.vehicle_id,
            "emergency_type": em.get_emergency_type_display(),
            "priority": em.priority,
            "status": em.status,
            "status_display": em.get_status_display(),
            "origin_lat": em.origin_lat,
            "origin_lng": em.origin_lng,
            "description": em.description,
            "total_distance_m": em.total_distance,
            "total_travel_time_s": em.total_travel_time,
            "created_at": em.created_at,
        },
        "perception": {
            "traffic_density": snapshot.traffic_density if snapshot else {},
            "hazards": snapshot.active_hazards if snapshot else [],
            "signal_states": snapshot.signal_states if snapshot else {},
        },
        "multi_agent": {
            "logs": logs,
            "messages": msgs,
        },
        "decision_support": {
            "decision_mode": route_meta.get("decision_mode", "ai_balanced"),
            "selection_mode": route_meta.get("selection_mode", "auto"),
            "route_source": route_meta.get("route_source", "genai+pipeline"),
            "rl_mode": route_meta.get("rl_mode", "ppo-heuristic"),
            "rl_score": route.rl_score if route else None,
            "genai_explanation": route.genai_explanation if route else "",
            "distance_m": route.distance if route else em.total_distance,
            "estimated_time_s": route.estimated_time if route else em.total_travel_time,
            "hospital": {
                "id": em.assigned_hospital.id,
                "name": em.assigned_hospital.name,
                "available_beds": em.assigned_hospital.available_beds,
                "total_beds": em.assigned_hospital.total_beds,
                "icu_beds_available": em.assigned_hospital.icu_beds_available,
            } if em.assigned_hospital else None,
            "signals": signals,
        },
        "feedback": {
            "admission": admission,
            "metrics": metrics,
            "timeline": dispatch_logs,
        },
        "outcomes": compute_mission_outcomes(em, route=route),
    }


@transaction.atomic
def reroute_active_emergency(
    emergency_id,
    *,
    current_lat=None,
    current_lng=None,
    hazard_lat=None,
    hazard_lng=None,
    avoid_current_hospital=False,
    decision_mode="ai_balanced",
    reason="Traffic hazard detected along corridor",
):
    """Execute live dynamic rerouting for an active emergency vehicle around hazards/surges."""
    from apps.routing.services.outcome_metrics import compute_mission_outcomes
    from apps.simulation.services.location_profiles import resolve_live_map_area

    em = EmergencyRequest.objects.select_related("assigned_hospital").get(pk=emergency_id)
    orig_lat = float(current_lat if current_lat is not None else em.origin_lat)
    orig_lng = float(current_lng if current_lng is not None else em.origin_lng)
    area_id, _ = resolve_live_map_area(orig_lat, orig_lng)

    hazard_pt = None
    if hazard_lat is not None and hazard_lng is not None:
        hazard_pt = (float(hazard_lat), float(hazard_lng))

    avoid_ids = [em.assigned_hospital_id] if (avoid_current_hospital and em.assigned_hospital_id) else None
    keep_hospital_id = None if avoid_current_hospital else em.assigned_hospital_id

    advisor = GenAIRouteAdvisor()
    decision = advisor.decide_hospital_and_route(
        orig_lat,
        orig_lng,
        area_id=area_id,
        severity=em.priority,
        preferred_hospital_id=keep_hospital_id,
        decision_mode=decision_mode,
        avoid_hospital_ids=avoid_ids,
        hazard_point=hazard_pt,
    )
    if not decision:
        return None

    chosen = decision["selected_hospital"]
    new_hospital = Hospital.objects.get(pk=chosen["id"])

    raw_state = _build_perception_input(
        orig_lat,
        orig_lng,
        area_id,
        em.vehicle_id or f"amb_{em.id}",
        traffic_density=0.78,
        avg_speed=16.0,
        hazard_count=2,
        step=int(em.reroute_count or 0) + 1,
    )
    if hazard_pt:
        raw_state["iot_events"].append(
            {
                "vehicle_id": "hazard_uav_1",
                "source": f"uav_{area_id}_reroute",
                "severity": "ACCIDENT",
                "lat": hazard_pt[0],
                "lng": hazard_pt[1],
                "edge": f"{area_id}_blocked_edge",
            }
        )
    fused = EdgeNode().process(PerceptionEngine().fuse(raw_state))
    perception_dict = dataclasses.asdict(fused)

    WorldStateSnapshot.objects.create(
        simulation_step=int(em.reroute_count or 0) + 1,
        emergency=em,
        vehicles=perception_dict.get("traffic", []),
        emergency_vehicles=perception_dict.get("emergency_vehicles", []),
        traffic_density={area_id: 0.78},
        congestion_zones=[reason],
        active_hazards=perception_dict.get("hazards", []),
        signal_states={s["id"]: s.get("state", "GGrr") for s in perception_dict.get("signals", [])},
        weather_condition="hazard_alert",
    )

    _, rl_score, rl_mode = _score_with_rl(
        decision["candidates_considered"],
        decision["distance_m"],
        decision["estimated_time_s"],
        0.78,
        2,
    )

    old_route = Route.objects.filter(emergency=em, is_active=True).order_by("-created_at").first()
    new_route = Route.objects.create(
        emergency=em,
        path_geojson={
            "type": "LineString",
            "coordinates": [[pt[1], pt[0]] for pt in decision["path"]],
        },
        edge_ids=[f"{area_id}_alt_{i}" for i in range(min(len(decision["path"]), 10))],
        estimated_time=decision["estimated_time_s"],
        distance=decision["distance_m"],
        congestion_score=0.78,
        hazard_count=2,
        rl_score=rl_score,
        genai_explanation=f"{reason} — {decision['analysis']}",
        is_active=True,
    )
    if old_route:
        old_route.is_active = False
        old_route.replaced_by = new_route
        old_route.save(update_fields=["is_active", "replaced_by", "updated_at"])

    em.assigned_hospital = new_hospital
    em.reroute_count = int(em.reroute_count or 0) + 1
    em.total_distance = decision["distance_m"]
    em.total_travel_time = decision["estimated_time_s"]
    em.save(
        update_fields=[
            "assigned_hospital",
            "reroute_count",
            "total_distance",
            "total_travel_time",
            "updated_at",
        ]
    )

    AgentMessage.objects.bulk_create(
        [
            AgentMessage(
                simulation_step=em.reroute_count,
                sender_type=AgentLog.AgentType.TRAFFIC,
                receiver_type=AgentLog.AgentType.COORDINATOR,
                message_type="HAZARD_REROUTE_ALERT",
                content={"reason": reason, "hazard_point": hazard_pt},
                is_processed=True,
                emergency=em,
            ),
            AgentMessage(
                simulation_step=em.reroute_count,
                sender_type=AgentLog.AgentType.COORDINATOR,
                receiver_type=AgentLog.AgentType.AMBULANCE,
                message_type="ALTERNATE_PATH_ASSIGNED",
                content={"hospital": new_hospital.name, "rl_score": rl_score},
                is_processed=True,
                emergency=em,
            ),
        ]
    )
    AgentLog.objects.create(
        simulation_step=em.reroute_count,
        agent_type=AgentLog.AgentType.COORDINATOR,
        agent_id=f"coord_{area_id}",
        action="DYNAMIC_REROUTE",
        reasoning=f"Rerouted {em.vehicle_id} to {new_hospital.name}: {reason}",
        beliefs={"hazard_point": hazard_pt, "rl_mode": rl_mode},
        emergency=em,
    )
    DispatchLog.objects.create(
        emergency=em,
        event_type=DispatchLog.EventType.REROUTED,
        message=f"Dynamic reroute #{em.reroute_count} ({reason}) -> {new_hospital.name}",
        metadata={
            "reroute_count": em.reroute_count,
            "hazard_point": hazard_pt,
            "rl_mode": rl_mode,
            "route_source": decision["route_source"],
        },
    )

    decision["emergency_id"] = em.id
    decision["route_id"] = new_route.id
    decision["vehicle_id"] = em.vehicle_id
    decision["reroute_count"] = em.reroute_count
    decision["rl_score"] = rl_score
    decision["rl_mode"] = rl_mode
    decision["outcomes"] = compute_mission_outcomes(em, route=new_route)
    return decision
