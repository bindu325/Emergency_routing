from unittest.mock import patch

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.agents.models import AgentLog, AgentMessage
from apps.emergency.models import DispatchLog, EmergencyRequest
from apps.perception.models import WorldStateSnapshot
from apps.routing.models import Hospital, PerformanceMetric, Route, TrafficSignal


class GenAIRouteAdvisorTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.diverting_near = Hospital.objects.create(
            name="Manipal Hospital",
            address="Indiranagar, Bangalore",
            location_lat=12.9780,
            location_lng=77.6400,
            total_beds=300,
            available_beds=0,
            has_icu=True,
            icu_beds_available=0,
            has_trauma_center=True,
            is_active=True,
            accepting_emergencies=False,
        )
        self.accepting_hospital = Hospital.objects.create(
            name="Vikram Hospital",
            address="Indiranagar, Bangalore",
            location_lat=12.9810,
            location_lng=77.6320,
            total_beds=180,
            available_beds=42,
            has_icu=True,
            icu_beds_available=9,
            has_trauma_center=True,
            is_active=True,
            accepting_emergencies=True,
        )
        self.koramangala_hospital = Hospital.objects.create(
            name="St. John's Hospital",
            address="Koramangala, Bangalore",
            location_lat=12.9290,
            location_lng=77.6170,
            total_beds=220,
            available_beds=45,
            has_icu=True,
            icu_beds_available=8,
            has_trauma_center=True,
            is_active=True,
            accepting_emergencies=True,
        )

    @patch(
        "apps.intelligence.services.genai_route_advisor.generate_road_path",
        return_value=(
            [[12.9784, 77.6408], [12.9795, 77.6365], [12.9810, 77.6320]],
            1250.0,
            90.0,
            "genai+osrm",
        ),
    )
    def test_genai_skips_diverting_hospital_and_generates_path(self, mock_path):
        resp = self.client.post(
            "/api/intelligence/genai/decide-route/",
            {
                "origin_lat": 12.9784,
                "origin_lng": 77.6408,
                "area_id": "indiranagar",
                "severity": "critical",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["selected_hospital"]["id"], self.accepting_hospital.id)
        self.assertEqual(resp.data["selected_hospital"]["name"], "Vikram Hospital")
        self.assertEqual(len(resp.data["path"]), 3)
        self.assertEqual(resp.data["route_source"], "genai+osrm")
        self.assertIn("Vikram Hospital", resp.data["analysis"])
        self.assertIn("Manipal Hospital", resp.data["analysis"])
        mock_path.assert_called_once()

    @patch(
        "apps.intelligence.services.genai_route_advisor.generate_road_path",
        return_value=(
            [[12.9784, 77.6408], [12.9500, 77.6280], [12.9290, 77.6170]],
            5800.0,
            420.0,
            "genai+osrm",
        ),
    )
    def test_genai_falls_back_to_other_area_when_local_hospitals_unavailable(self, _mock_path):
        self.accepting_hospital.accepting_emergencies = False
        self.accepting_hospital.save(update_fields=["accepting_emergencies"])

        resp = self.client.post(
            "/api/intelligence/genai/decide-route/",
            {
                "origin_lat": 12.9784,
                "origin_lng": 77.6408,
                "area_id": "indiranagar",
                "severity": "high",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["selected_hospital"]["id"], self.koramangala_hospital.id)
        self.assertIn("St. John's Hospital", resp.data["analysis"])

    def test_genai_returns_404_when_zero_beds_everywhere(self):
        Hospital.objects.update(available_beds=0, accepting_emergencies=False)
        resp = self.client.post(
            "/api/intelligence/genai/decide-route/",
            {
                "origin_lat": 12.9300,
                "origin_lng": 77.6250,
                "area_id": "koramangala",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_genai_legacy_context_endpoint(self):
        resp = self.client.post(
            "/api/intelligence/genai/",
            {"context": "Heavy congestion near Silk Board", "route_options": [{"id": 1}]},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("analysis", resp.data)
        self.assertNotIn("placeholder", resp.data["analysis"].lower())

    @patch(
        "apps.intelligence.services.genai_route_advisor.generate_road_path",
        return_value=(
            [[12.9784, 77.6408], [12.9795, 77.6365], [12.9810, 77.6320]],
            1250.0,
            90.0,
            "genai+osrm",
        ),
    )
    def test_full_architecture_workflow_and_feedback(self, _mock_path):
        # 1. Emergency Request via REST API triggers full Perception -> MAS/BDI -> RL/GenAI -> Decision Support
        create_resp = self.client.post(
            "/api/emergency/",
            {
                "origin_lat": 12.9784,
                "origin_lng": 77.6408,
                "area_id": "indiranagar",
                "emergency_type": "cardiac",
                "priority": "critical",
                "description": "Cardiac emergency dispatch",
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        em_id = create_resp.data["id"]
        self.assertEqual(create_resp.data["assigned_hospital"], self.accepting_hospital.id)
        self.assertEqual(create_resp.data["assigned_hospital_detail"]["name"], "Vikram Hospital")
        self.assertEqual(len(create_resp.data["active_route"]["path"]), 3)
        self.assertEqual(create_resp.data["status"], EmergencyRequest.Status.IN_TRANSIT)
        self.assertTrue(WorldStateSnapshot.objects.filter(emergency_id=em_id).exists())
        self.assertTrue(AgentLog.objects.filter(emergency_id=em_id).exists())
        self.assertTrue(AgentMessage.objects.exists())
        self.assertTrue(Route.objects.filter(emergency_id=em_id, is_active=True).exists())
        self.assertTrue(TrafficSignal.objects.filter(corridor_for_emergency_id=em_id, is_green_corridor=True).exists())
        self.assertTrue(DispatchLog.objects.filter(emergency_id=em_id).exists())

        # 2. Emergency stats endpoint works cleanly
        stats_resp = self.client.get("/api/emergency/stats/")
        self.assertEqual(stats_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(stats_resp.data["in_transit"], 1)

        # 3. Continuous feedback updates metrics and closes corridor upon arrival
        fb_resp = self.client.post(
            "/api/intelligence/pipeline/feedback/",
            {
                "emergency_id": em_id,
                "simulation_step": 45,
                "vehicle_lat": 12.9810,
                "vehicle_lng": 77.6320,
                "vehicle_speed": 13.9,
                "traffic_density": 0.3,
                "congestion_level": 0.2,
                "elapsed_time": 90.0,
                "remaining_distance": 0.0,
                "signals_in_corridor": 2,
                "status": "arrived",
            },
            format="json",
        )
        self.assertEqual(fb_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(fb_resp.data["status"], EmergencyRequest.Status.ARRIVED)
        self.assertTrue(PerformanceMetric.objects.filter(emergency_id=em_id).exists())
        self.assertFalse(TrafficSignal.objects.filter(corridor_for_emergency_id=em_id, is_green_corridor=True).exists())

    @patch(
        "apps.intelligence.services.genai_route_advisor.generate_road_path",
        return_value=(
            [[12.9300, 77.6250], [12.9400, 77.6300], [12.9780, 77.6400]],
            2400.0,
            190.0,
            "genai+osrm",
        ),
    )
    def test_preferred_hospital_override_routes_to_requested_hospital(self, _mock_path):
        # User explicitly requests diverting_near (Manipal) or distant hospital from Koramangala
        resp = self.client.post(
            "/api/intelligence/genai/decide-route/",
            {
                "origin_lat": 12.9300,
                "origin_lng": 77.6250,
                "area_id": "koramangala",
                "severity": "high",
                "preferred_hospital_id": self.accepting_hospital.id,
                "decision_mode": "nearest",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["selected_hospital"]["id"], self.accepting_hospital.id)
        self.assertEqual(resp.data["selection_mode"], "manual")
        self.assertEqual(resp.data["decision_mode"], "manual")
        self.assertIn("User-selected hospital", resp.data["analysis"])

        # Same override via /api/emergency/
        em_resp = self.client.post(
            "/api/emergency/",
            {
                "origin_lat": 12.9300,
                "origin_lng": 77.6250,
                "area_id": "koramangala",
                "emergency_type": "trauma",
                "priority": "high",
                "preferred_hospital_id": self.accepting_hospital.id,
            },
            format="json",
        )
        self.assertEqual(em_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(em_resp.data["assigned_hospital"], self.accepting_hospital.id)

    @patch(
        "apps.intelligence.services.genai_route_advisor.generate_road_path",
        return_value=(
            [[12.9300, 77.6250], [12.9150, 77.6050], [12.8980, 77.5990]],
            3500.0,
            260.0,
            "genai+osrm",
        ),
    )
    def test_decision_mode_and_specialty_change_selected_hospital(self, _mock_path):
        fortis = Hospital.objects.create(
            name="Fortis Hospital",
            address="Koramangala 4th Block, Bangalore",
            location_lat=12.9264,
            location_lng=77.6100,
            total_beds=250,
            available_beds=95,
            has_icu=True,
            icu_beds_available=18,
            has_trauma_center=True,
            has_burn_unit=True,
            emergency_staff_count=35,
            is_active=True,
            accepting_emergencies=True,
        )

        # Nearest picks close St. John's Hospital (45 beds)
        nearest_resp = self.client.post(
            "/api/intelligence/genai/decide-route/",
            {
                "origin_lat": 12.9295,
                "origin_lng": 77.6175,
                "area_id": "koramangala",
                "severity": "high",
                "decision_mode": "nearest",
            },
            format="json",
        )
        self.assertEqual(nearest_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(nearest_resp.data["selected_hospital"]["id"], self.koramangala_hospital.id)

        # Max Beds picks further Fortis Hospital (95 beds vs 45)
        max_beds_resp = self.client.post(
            "/api/intelligence/genai/decide-route/",
            {
                "origin_lat": 12.9295,
                "origin_lng": 77.6175,
                "area_id": "koramangala",
                "severity": "high",
                "decision_mode": "max_beds",
            },
            format="json",
        )
        self.assertEqual(max_beds_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(max_beds_resp.data["selected_hospital"]["id"], fortis.id)
        self.assertEqual(max_beds_resp.data["decision_mode"], "max_beds")

        # Burn specialty filter selects Fortis Hospital (has_burn_unit=True)
        burn_resp = self.client.post(
            "/api/intelligence/genai/decide-route/",
            {
                "origin_lat": 12.9295,
                "origin_lng": 77.6175,
                "area_id": "koramangala",
                "severity": "critical",
                "decision_mode": "ai_balanced",
                "required_resources": ["burn"],
            },
            format="json",
        )
        self.assertEqual(burn_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(burn_resp.data["selected_hospital"]["id"], fortis.id)

    @patch(
        "apps.intelligence.services.genai_route_advisor.generate_road_path",
        return_value=(
            [[12.9784, 77.6408], [12.9795, 77.6365], [12.9810, 77.6320]],
            1250.0,
            90.0,
            "genai+osrm",
        ),
    )
    def test_pipeline_telemetry_trace_admission_and_cancel(self, _mock_path):
        from apps.hospitals.models import HospitalAdmission

        initial_beds = self.accepting_hospital.available_beds
        initial_icu = self.accepting_hospital.icu_beds_available

        create_resp = self.client.post(
            "/api/emergency/",
            {
                "origin_lat": 12.9784,
                "origin_lng": 77.6408,
                "area_id": "indiranagar",
                "emergency_type": "cardiac",
                "priority": "critical",
                "description": "Chest pain case",
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        em_id = create_resp.data["id"]

        # Telemetry & 6-layer Trace API
        tel_resp = self.client.get("/api/intelligence/pipeline/telemetry/")
        self.assertEqual(tel_resp.status_code, status.HTTP_200_OK)
        for key in ["perception", "multi_agent", "intelligence", "decision_support", "simulation", "feedback"]:
            self.assertIn(key, tel_resp.data)

        trace_resp = self.client.get(f"/api/intelligence/pipeline/trace/{em_id}/")
        self.assertEqual(trace_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(trace_resp.data["emergency"]["description"], "Chest pain case")
        self.assertTrue(len(trace_resp.data["multi_agent"]["logs"]) >= 1)

        # Arrival feedback auto-admits patient once and decrements bed & ICU counts
        fb_payload = {
            "emergency_id": em_id,
            "simulation_step": 30,
            "vehicle_lat": 12.9810,
            "vehicle_lng": 77.6320,
            "vehicle_speed": 13.9,
            "elapsed_time": 90.0,
            "remaining_distance": 0.0,
            "status": "arrived",
        }
        fb_1 = self.client.post("/api/intelligence/pipeline/feedback/", fb_payload, format="json")
        self.assertEqual(fb_1.status_code, status.HTTP_200_OK)
        self.assertTrue(fb_1.data["hospital_admitted"])
        self.accepting_hospital.refresh_from_db()
        self.assertEqual(self.accepting_hospital.available_beds, initial_beds - 1)
        self.assertEqual(self.accepting_hospital.icu_beds_available, initial_icu - 1)
        self.assertEqual(HospitalAdmission.objects.filter(emergency_id=em_id).count(), 1)

        # Duplicate arrival feedback stays idempotent (no double decrement)
        fb_2 = self.client.post("/api/intelligence/pipeline/feedback/", fb_payload, format="json")
        self.assertEqual(fb_2.status_code, status.HTTP_200_OK)
        self.assertFalse(fb_2.data["hospital_admitted"])
        self.accepting_hospital.refresh_from_db()
        self.assertEqual(self.accepting_hospital.available_beds, initial_beds - 1)

        # Cancelling an active emergency closes its green corridor
        second_resp = self.client.post(
            "/api/emergency/",
            {
                "origin_lat": 12.9784,
                "origin_lng": 77.6408,
                "area_id": "indiranagar",
                "emergency_type": "trauma",
                "priority": "high",
            },
            format="json",
        )
        second_id = second_resp.data["id"]
        cancel_resp = self.client.patch(
            f"/api/emergency/{second_id}/", {"status": "cancelled"}, format="json"
        )
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(
            TrafficSignal.objects.filter(
                corridor_for_emergency_id=second_id, is_green_corridor=True
            ).exists()
        )

    @patch(
        "apps.intelligence.services.genai_route_advisor.generate_road_path",
        return_value=(
            [[12.9300, 77.6250], [12.9275, 77.6190], [12.9264, 77.6100]],
            2100.0,
            165.0,
            "genai+osrm-reroute",
        ),
    )
    def test_dynamic_hazard_rerouting_and_incoming_load_balancing(self, _mock_path):
        # Tighten St. John's to 1 bed and add Fortis with 60 beds in Koramangala
        self.koramangala_hospital.available_beds = 1
        self.koramangala_hospital.save(update_fields=["available_beds"])
        fortis = Hospital.objects.create(
            name="Fortis Hospital",
            address="Koramangala 4th Block, Bangalore",
            location_lat=12.9264,
            location_lng=77.6100,
            total_beds=250,
            available_beds=60,
            has_icu=True,
            icu_beds_available=12,
            has_trauma_center=True,
            has_burn_unit=True,
            emergency_staff_count=30,
            is_active=True,
            accepting_emergencies=True,
        )

        # First ambulance in Koramangala near St. John's takes St. John's (1 bed left, nearest)
        first = self.client.post(
            "/api/emergency/",
            {
                "origin_lat": 12.9295,
                "origin_lng": 77.6175,
                "area_id": "koramangala",
                "emergency_type": "other",
                "priority": "high",
                "decision_mode": "nearest",
            },
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first.data["assigned_hospital"], self.koramangala_hospital.id)

        # Second concurrent ambulance while first is still IN_TRANSIT avoids double-booking the last bed
        second = self.client.post(
            "/api/emergency/",
            {
                "origin_lat": 12.9295,
                "origin_lng": 77.6175,
                "area_id": "koramangala",
                "emergency_type": "other",
                "priority": "high",
                "decision_mode": "nearest",
            },
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.data["assigned_hospital"], fortis.id)

        # Trigger dynamic hazard rerouting on the second emergency
        reroute_resp = self.client.post(
            "/api/intelligence/pipeline/reroute/",
            {
                "emergency_id": second.data["id"],
                "current_lat": 12.9285,
                "current_lng": 77.6150,
                "hazard_lat": 12.9275,
                "hazard_lng": 77.6125,
                "reason": "Simulated collision blockage",
            },
            format="json",
        )
        self.assertEqual(reroute_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reroute_resp.data["reroute_count"], 1)
        self.assertTrue(
            DispatchLog.objects.filter(
                emergency_id=second.data["id"],
                event_type=DispatchLog.EventType.REROUTED,
            ).exists()
        )
        # Old route replaced_by linked cleanly
        replaced_exists = Route.objects.filter(
            emergency_id=second.data["id"], is_active=False, replaced_by__isnull=False
        ).exists()
        self.assertTrue(replaced_exists)

    def test_rl_trainer_numpy_fallback_when_sb3_unavailable(self):
        import tempfile
        from apps.intelligence.services.rl_trainer import RLTrainer

        with tempfile.TemporaryDirectory() as tmpdir, patch(
            "apps.intelligence.services.rl_trainer._get_ppo_cls", return_value=None
        ):
            trainer = RLTrainer(model_dir=tmpdir)
            trainer.train(total_timesteps=512)
            self.assertEqual(trainer.backend, "python-policy-gradient")
            model = trainer.load_model()
            self.assertIsNotNone(model)
            # Clear best choice is index 1 (fastest, no congestion, no hazards)
            idx = trainer.predict_best_route(
                [
                    {"time": 1150, "distance": 9000, "congestion": 9, "hazards": 3},
                    {"time": 180, "distance": 1500, "congestion": 1, "hazards": 0},
                    {"time": 900, "distance": 7500, "congestion": 7, "hazards": 2},
                ]
            )
            self.assertEqual(idx, 1)

    def test_all_dashboard_pages_render(self):
        for route in ["/", "/dispatch", "/traffic-control", "/hospitals", "/outcomes"]:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Failed rendering {route}")
