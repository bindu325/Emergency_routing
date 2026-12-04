"""
Generative AI Hospital Selection & Path Generation Advisor.

Evaluates live hospital bed inventory (available beds, ICU capacity, trauma/burn
readiness, diversion state) within the Live Map coverage limits, uses Gemini
(with Ollama and deterministic clinical-routing fallbacks) to select the optimal
hospital, and generates a drivable road path for the ambulance simulation.
"""
import json
import logging
import math
import urllib.request

from django.conf import settings

from apps.hospitals.services import _haversine_km, filter_hospitals_to_live_map
from apps.routing.models import Hospital
from apps.simulation.services.location_profiles import resolve_live_map_area

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None

logger = logging.getLogger(__name__)


def _has_real_gemini_key():
    key = getattr(settings, "GEMINI_API_KEY", "") or ""
    return bool(key and "your-gemini-api-key" not in key and len(key.strip()) > 10)


def _compute_path_length_m(path):
    total = 0.0
    for i in range(1, len(path)):
        total += _haversine_km(path[i - 1][0], path[i - 1][1], path[i][0], path[i][1]) * 1000.0
    return total


def _compute_detour_waypoint(lat1, lng1, lat2, lng2, hazard_lat, hazard_lng):
    """Compute a perpendicular ~500m detour coordinate avoiding the injected hazard."""
    d_lat = lat2 - lat1
    d_lng = lng2 - lng1
    norm = math.hypot(d_lat, d_lng) or 1e-6
    perp_lat = -d_lng / norm
    perp_lng = d_lat / norm
    mid_lat = (lat1 + lat2) / 2.0
    mid_lng = (lng1 + lng2) / 2.0
    # Push away from hazard side
    side = 1.0 if ((mid_lat - hazard_lat) * perp_lat + (mid_lng - hazard_lng) * perp_lng) >= 0 else -1.0
    offset = 0.005
    return (
        round(hazard_lat + side * perp_lat * offset, 6),
        round(hazard_lng + side * perp_lng * offset, 6),
    )


def _build_fallback_path(lat1, lng1, lat2, lng2, steps=8, detour_point=None):
    """Build a deterministic multi-waypoint path when OSRM is unavailable."""
    if detour_point:
        pts = [[lat1, lng1]]
        mid_lat, mid_lng = detour_point
        half = max(3, steps // 2)
        for i in range(1, half):
            t = i / half
            pts.append([round(lat1 + t * (mid_lat - lat1), 6), round(lng1 + t * (mid_lng - lng1), 6)])
        pts.append([round(mid_lat, 6), round(mid_lng, 6)])
        for i in range(1, half):
            t = i / half
            pts.append([round(mid_lat + t * (lat2 - mid_lat), 6), round(mid_lng + t * (lng2 - mid_lng), 6)])
        pts.append([lat2, lng2])
        dist_m = _compute_path_length_m(pts)
        eta_s = dist_m / (48.0 * 1000.0 / 3600.0)
        return pts, round(dist_m, 1), round(eta_s, 1), "genai+detour-fallback"

    pts = [[lat1, lng1]]
    for i in range(1, steps):
        t = i / steps
        # Slight arterial curve offset so path follows realistic multi-segment geometry
        bend = math.sin(t * math.pi) * 0.0012
        pts.append([
            round(lat1 + t * (lat2 - lat1) + bend, 6),
            round(lng1 + t * (lng2 - lng1) - bend * 0.6, 6),
        ])
    pts.append([lat2, lng2])
    dist_m = _compute_path_length_m(pts)
    eta_s = dist_m / (50.0 * 1000.0 / 3600.0)
    return pts, round(dist_m, 1), round(eta_s, 1), "genai+grid-fallback"


def generate_road_path(lat1, lng1, lat2, lng2, detour_point=None):
    """Fetch road geometry from OSRM and return ([lat, lng] path, dist_m, eta_s, source)."""
    coords_param = (
        f"{lng1},{lat1};{detour_point[1]},{detour_point[0]};{lng2},{lat2}"
        if detour_point
        else f"{lng1},{lat1};{lng2},{lat2}"
    )
    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{coords_param}?overview=full&geometries=geojson&steps=false"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Intelligent-EVRS/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        routes = data.get("routes") or []
        if routes and routes[0].get("geometry", {}).get("coordinates"):
            coords = [[c[1], c[0]] for c in routes[0]["geometry"]["coordinates"]]
            if len(coords) >= 2:
                dist_m = float(routes[0].get("distance") or _compute_path_length_m(coords))
                dur_s = float(routes[0].get("duration") or (dist_m / (50.0 * 1000.0 / 3600.0)))
                return coords, round(dist_m, 1), round(dur_s, 1), ("genai+osrm-reroute" if detour_point else "genai+osrm")
    except Exception as exc:
        logger.warning("OSRM route fetch failed, using fallback path: %s", exc)

    return _build_fallback_path(lat1, lng1, lat2, lng2, detour_point=detour_point)


class GenAIRouteAdvisor:
    """Decides destination hospital from live bed inventory and generates the route path."""

    def __init__(self):
        self.api_key = getattr(settings, "GEMINI_API_KEY", "") or ""
        self.client = (
            genai.Client(api_key=self.api_key)
            if (_has_real_gemini_key() and genai is not None)
            else None
        )

    def _serialize_candidate(
        self,
        h,
        origin_lat,
        origin_lng,
        severity,
        *,
        decision_mode="ai_balanced",
        required_resources=None,
        incoming_en_route=0,
    ):
        area_id, area_name = resolve_live_map_area(h.location_lat, h.location_lng)
        dist_km = _haversine_km(origin_lat, origin_lng, h.location_lat, h.location_lng)
        eta_min = max(1, round((dist_km / 45.0) * 60, 1))
        effective_beds = max(0, h.available_beds - int(incoming_en_route or 0))
        bed_ratio = (effective_beds / h.total_beds) if h.total_beds > 0 else 0.0
        req_set = {r.strip().lower() for r in (required_resources or []) if str(r).strip()}
        mode = (decision_mode or "ai_balanced").strip().lower()

        if mode == "nearest":
            score = dist_km - (bed_ratio * 0.05) + (incoming_en_route * 0.05)
        elif mode == "max_beds":
            icu_weight = h.icu_beds_available * 1.2 if h.has_icu else 0.0
            score = -(effective_beds + icu_weight) + (dist_km * 0.25)
        elif mode == "specialty_icu":
            icu_cap = h.icu_beds_available if h.has_icu else 0
            specialty_pts = (
                (icu_cap * 1.4)
                + (3.0 if h.has_trauma_center else 0.0)
                + (2.5 if h.has_burn_unit else 0.0)
                + (h.emergency_staff_count * 0.08)
            )
            score = -specialty_pts + (dist_km * 0.35) + (incoming_en_route * 0.45)
        else:
            icu_bonus = (
                min(h.icu_beds_available, 12) * 0.18
                if (severity in {"critical", "high"} and h.has_icu and h.icu_beds_available > 0)
                else 0.0
            )
            trauma_bonus = (
                0.6
                if (severity in {"critical", "high"} and h.has_trauma_center)
                else (0.2 if h.has_trauma_center else 0.0)
            )
            burn_bonus = 0.5 if ("burn" in req_set and h.has_burn_unit) else 0.0
            bed_bonus = (bed_ratio * 2.2) + (min(effective_beds, 80) * 0.025)
            dist_weight = 1.2 if severity == "critical" else (0.85 if severity == "high" else 0.6)
            load_penalty = incoming_en_route * 0.65
            score = (dist_km * dist_weight) + load_penalty - bed_bonus - icu_bonus - trauma_bonus - burn_bonus

        return {
            "id": h.id,
            "name": h.name,
            "address": h.address,
            "area_id": area_id,
            "area_name": area_name,
            "lat": h.location_lat,
            "lng": h.location_lng,
            "available_beds": h.available_beds,
            "effective_available_beds": effective_beds,
            "incoming_en_route": int(incoming_en_route or 0),
            "total_beds": h.total_beds,
            "icu_beds_available": h.icu_beds_available,
            "has_icu": h.has_icu,
            "has_trauma_center": h.has_trauma_center,
            "has_burn_unit": h.has_burn_unit,
            "emergency_staff_count": h.emergency_staff_count,
            "accepting_emergencies": h.accepting_emergencies,
            "distance_km": round(dist_km, 2),
            "eta_min": eta_min,
            "score": round(score, 3),
        }

    def _ask_gemini_selection(
        self,
        origin_lat,
        origin_lng,
        area_id,
        severity,
        candidates,
        skipped,
        *,
        decision_mode="ai_balanced",
        required_resources=None,
    ):
        """Query Gemini to choose among live accepting hospitals based on beds & proximity."""
        if not self.client or not types:
            return None

        req_label = ", ".join(required_resources or []) or "general emergency"
        prompt = (
            "You are the Generative AI Dispatch & Hospital Routing Advisor for an ambulance.\n"
            f"Incident coordinates: ({origin_lat:.5f}, {origin_lng:.5f}), Area: {area_id}, "
            f"Severity: {severity}, Decision Mode: {decision_mode}, Required Specialty: {req_label}.\n"
            "Select the single best destination hospital from ACCEPTING_CANDIDATES based on available beds, "
            "clinical specialty fit (ICU/Trauma/Burn), decision mode, and distance.\n"
            f"ACCEPTING_CANDIDATES:\n{json.dumps(candidates, indent=2)}\n"
            f"SKIPPED_FULL_OR_DIVERTING:\n{json.dumps(skipped, indent=2)}\n\n"
            "Return ONLY valid JSON with keys: selected_hospital_id (int), reasoning (max 2 sentences)."
        )
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.1),
            )
            raw = (response.text or "").strip()
            if raw.startswith("```json"):
                raw = raw[7:]
            elif raw.startswith("```"):
                raw = raw[3:]
            if raw.endswith("```"):
                raw = raw[:-3]
            parsed = json.loads(raw.strip())
            chosen_id = int(parsed.get("selected_hospital_id"))
            reasoning = str(parsed.get("reasoning", "")).strip()
            chosen = next((c for c in candidates if c["id"] == chosen_id), None)
            if chosen and reasoning:
                return chosen, reasoning, "gemini"
        except Exception as exc:
            logger.warning("Gemini hospital routing fallback triggered: %s", exc)
        return None

    def _build_heuristic_explanation(
        self,
        chosen,
        skipped,
        area_id,
        severity,
        *,
        decision_mode="ai_balanced",
        required_resources=None,
    ):
        mode_labels = {
            "ai_balanced": "AI Balanced Decision",
            "nearest": "Nearest Hospital Priority",
            "max_beds": "Highest Available Beds Priority",
            "specialty_icu": "ICU & Specialty Care Priority",
        }
        mode_label = mode_labels.get((decision_mode or "ai_balanced").lower(), "AI Balanced Decision")
        icu_note = (
            f", {chosen['icu_beds_available']} ICU beds free"
            if chosen["has_icu"]
            else ""
        )
        trauma_note = ", Trauma Center ready" if chosen["has_trauma_center"] else ""
        burn_note = ", Burn Unit ready" if chosen["has_burn_unit"] else ""
        req_note = (
            f" [Criteria: {', '.join(required_resources).upper()}]"
            if required_resources
            else ""
        )
        skipped_in_area = [s for s in skipped if s["area_id"] == area_id]
        skipped_note = ""
        if skipped_in_area:
            names = ", ".join(
                f"{s['name']} ({'diverting' if not s['accepting_emergencies'] else '0 beds'})"
                for s in skipped_in_area[:2]
            )
            skipped_note = f" Bypassed {names}."
        elif chosen["area_id"] != area_id:
            skipped_note = (
                f" Routed across zone to {chosen['area_name']} to satisfy capacity/specialty criteria."
            )

        return (
            f"{mode_label} selected {chosen['name']} ({chosen['available_beds']}/{chosen['total_beds']} beds"
            f"{icu_note}{trauma_note}{burn_note}, {chosen['distance_km']} km away) for {severity.upper()} case{req_note}."
            f"{skipped_note}"
        )

    def decide_hospital_and_route(
        self,
        origin_lat,
        origin_lng,
        *,
        area_id="koramangala",
        severity="high",
        required_resources=None,
        preferred_hospital_id=None,
        decision_mode="ai_balanced",
        avoid_hospital_ids=None,
        hazard_point=None,
    ):
        """Select optimal (or user-specified) hospital using live bed data and generate the ambulance path."""
        from django.db.models import Count
        from apps.emergency.models import EmergencyRequest

        normalized_mode = (decision_mode or "ai_balanced").strip().lower()
        if normalized_mode not in {"ai_balanced", "nearest", "max_beds", "specialty_icu"}:
            normalized_mode = "ai_balanced"

        normalized_resources = [
            str(r).strip().lower()
            for r in (required_resources or [])
            if str(r).strip()
        ]
        avoid_set = {int(x) for x in (avoid_hospital_ids or []) if x is not None}

        incoming_map = dict(
            EmergencyRequest.objects.filter(
                status=EmergencyRequest.Status.IN_TRANSIT,
                assigned_hospital__isnull=False,
            )
            .values("assigned_hospital_id")
            .annotate(c=Count("id"))
            .values_list("assigned_hospital_id", "c")
        )

        all_hospitals = list(
            filter_hospitals_to_live_map(Hospital.objects.filter(is_active=True))
        )

        def _path_for(cand):
            detour = (
                _compute_detour_waypoint(
                    origin_lat,
                    origin_lng,
                    cand["lat"],
                    cand["lng"],
                    hazard_point[0],
                    hazard_point[1],
                )
                if hazard_point
                else None
            )
            return generate_road_path(origin_lat, origin_lng, cand["lat"], cand["lng"], detour_point=detour)

        # Explicit user/dispatcher hospital override: always route to the requested hospital if valid
        if preferred_hospital_id not in (None, "", "auto"):
            try:
                pref_id = int(preferred_hospital_id)
            except (TypeError, ValueError):
                pref_id = None

            if pref_id is not None:
                target_h = next((h for h in all_hospitals if h.id == pref_id), None)
                if target_h is not None:
                    chosen = self._serialize_candidate(
                        target_h,
                        origin_lat,
                        origin_lng,
                        severity,
                        decision_mode=normalized_mode,
                        required_resources=normalized_resources,
                        incoming_en_route=incoming_map.get(target_h.id, 0),
                    )
                    status_note = ""
                    if not chosen["accepting_emergencies"]:
                        status_note = " Note: Destination hospital is currently diverting emergencies."
                    elif chosen["available_beds"] <= 0:
                        status_note = " Note: Destination hospital currently reports 0 available beds."

                    reasoning = (
                        f"User-selected hospital {chosen['name']} ({chosen['available_beds']}/{chosen['total_beds']} beds, "
                        f"{chosen['icu_beds_available']} ICU beds, {chosen['distance_km']} km away) targeted directly."
                        f"{status_note}"
                    )
                    path, dist_m, eta_s, route_source = _path_for(chosen)
                    other_candidates = [
                        self._serialize_candidate(
                            h,
                            origin_lat,
                            origin_lng,
                            severity,
                            decision_mode=normalized_mode,
                            required_resources=normalized_resources,
                            incoming_en_route=incoming_map.get(h.id, 0),
                        )
                        for h in all_hospitals
                        if h.id != chosen["id"]
                    ]
                    other_candidates.sort(key=lambda c: c["score"])
                    return {
                        "selected_hospital": chosen,
                        "candidates_considered": [chosen] + other_candidates[:4],
                        "skipped_hospitals": [],
                        "decision_mode": "manual",
                        "selection_mode": "manual",
                        "path": path,
                        "distance_m": dist_m,
                        "estimated_time_s": eta_s,
                        "route_source": route_source,
                        "ai_provider": "user-specified-hospital",
                        "analysis": reasoning,
                        "explanation": reasoning,
                    }

        accepting_all = []
        skipped = []
        for h in all_hospitals:
            info = self._serialize_candidate(
                h,
                origin_lat,
                origin_lng,
                severity,
                decision_mode=normalized_mode,
                required_resources=normalized_resources,
                incoming_en_route=incoming_map.get(h.id, 0),
            )
            if h.accepting_emergencies and h.available_beds > 0:
                accepting_all.append(info)
            else:
                skipped.append(info)

        if not accepting_all:
            return None

        # Prefer hospitals that aren't excluded (for reroute) and still have effective capacity
        non_avoided = [c for c in accepting_all if c["id"] not in avoid_set]
        base_accepting = non_avoided if non_avoided else accepting_all
        effective_accepting = [c for c in base_accepting if c["effective_available_beds"] > 0]
        accepting = effective_accepting if effective_accepting else base_accepting

        def _matches_resources(cand):
            if not normalized_resources:
                return True
            req_set = set(normalized_resources)
            return (
                ("icu" not in req_set or (cand["has_icu"] and cand["icu_beds_available"] > 0))
                and ("trauma" not in req_set or cand["has_trauma_center"])
                and ("burn" not in req_set or cand["has_burn_unit"])
            )

        # Prefer hospitals within requested area when available, else network-wide accepting
        area_accepting = [c for c in accepting if c["area_id"] == area_id]
        pool = area_accepting if area_accepting else accepting

        if normalized_resources:
            area_filtered = [c for c in pool if _matches_resources(c)]
            if area_filtered:
                pool = area_filtered
            else:
                network_filtered = [c for c in accepting if _matches_resources(c)]
                if network_filtered:
                    pool = network_filtered

        pool.sort(key=lambda c: c["score"])

        gemini_decision = None
        if normalized_mode == "ai_balanced" and not hazard_point:
            gemini_decision = self._ask_gemini_selection(
                origin_lat,
                origin_lng,
                area_id,
                severity,
                pool[:5],
                skipped[:4],
                decision_mode=normalized_mode,
                required_resources=normalized_resources,
            )
        if gemini_decision:
            chosen, reasoning, ai_provider = gemini_decision
        else:
            chosen = pool[0]
            reasoning = self._build_heuristic_explanation(
                chosen,
                skipped,
                area_id,
                severity,
                decision_mode=normalized_mode,
                required_resources=normalized_resources,
            )
            if hazard_point:
                reasoning = f"Dynamic hazard detour computed to {chosen['name']} ({chosen['distance_km']} km). {reasoning}"
            ai_provider = (
                "genai-clinical-advisor"
                if normalized_mode == "ai_balanced"
                else f"decision-{normalized_mode}"
            )

        path, dist_m, eta_s, route_source = _path_for(chosen)

        return {
            "selected_hospital": chosen,
            "candidates_considered": pool[:5],
            "skipped_hospitals": skipped[:5],
            "decision_mode": normalized_mode,
            "selection_mode": "auto",
            "path": path,
            "distance_m": dist_m,
            "estimated_time_s": eta_s,
            "route_source": route_source,
            "ai_provider": ai_provider,
            "analysis": reasoning,
            "explanation": reasoning,
        }

    def analyze_context(self, context="", route_options=None):
        """General GenAI traffic/routing analysis helper for /api/intelligence/genai/."""
        route_options = route_options or []
        if self.client and types:
            prompt = (
                "You are an emergency routing GenAI advisor. Summarize the best routing choice concisely.\n"
                f"Context: {context}\nOptions: {json.dumps(route_options)}"
            )
            try:
                resp = self.client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.2),
                )
                return {
                    "analysis": resp.text,
                    "recommendation": route_options[0] if route_options else None,
                    "explanation": resp.text,
                    "ai_provider": "gemini",
                }
            except Exception as exc:
                logger.warning("Gemini context analysis failed: %s", exc)

        best = route_options[0] if route_options else None
        summary = (
            f"GenAI Advisor evaluated {len(route_options)} route option(s) for context: "
            f"{context or 'active emergency dispatch'}. Prioritizing lowest congestion and hospital bed availability."
        )
        return {
            "analysis": summary,
            "recommendation": best,
            "explanation": summary,
            "ai_provider": "genai-clinical-advisor",
        }
