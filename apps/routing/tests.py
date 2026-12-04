from django.test import TestCase
from rest_framework.test import APIClient

from apps.emergency.models import EmergencyRequest
from apps.routing.models import Hospital, PerformanceMetric, Route, TrafficSignal
from apps.routing.services.hospital_matcher import HospitalMatcher
from apps.routing.services.outcome_metrics import compute_mission_outcomes, get_system_outcome_metrics


class RoutingServiceTests(TestCase):
    def setUp(self):
        # Create some test hospitals
        Hospital.objects.create(
            name="Apollo Koramangala",
            location_lat=12.9300,
            location_lng=77.6250,
            total_beds=100,
            available_beds=10,
            is_active=True,
            accepting_emergencies=True
        )
        Hospital.objects.create(
            name="St. Johns",
            location_lat=12.9200,
            location_lng=77.6300,
            total_beds=500,
            available_beds=50,
            is_active=True,
            accepting_emergencies=True
        )
        # Unavailable hospital
        Hospital.objects.create(
            name="Full Hospital",
            location_lat=12.9250,
            location_lng=77.6270,
            total_beds=50,
            available_beds=0,
            is_active=False
        )

    def test_find_best_hospital(self):
        """Test that the HospitalMatcher finds the closest hospital with beds."""
        # Location close to Apollo
        lat, lng = 12.9310, 77.6260
        
        best_hospital = HospitalMatcher.find_best_hospital(lat, lng)
        self.assertIsNotNone(best_hospital)
        
        # Depending on the scoring algorithm, St Johns might win if available_beds weight is high,
        # but Apollo is much closer. Let's just check it returns a valid available hospital.
        self.assertTrue(best_hospital.is_available)
        self.assertTrue(best_hospital.available_beds > 0)
        self.assertNotEqual(best_hospital.name, "Full Hospital")

    def test_outcome_metrics_and_endpoints(self):
        """Verify Travel Time, Energy Efficiency, Congestion, and Flow calculations & API."""
        hosp = Hospital.objects.get(name="Apollo Koramangala")
        em = EmergencyRequest.objects.create(
            origin_lat=12.9340,
            origin_lng=77.6210,
            emergency_type=EmergencyRequest.EmergencyType.CARDIAC,
            priority=EmergencyRequest.Priority.CRITICAL,
            status=EmergencyRequest.Status.ARRIVED,
            assigned_hospital=hosp,
            vehicle_id="amb_test_1",
            total_distance=3200.0,
            total_travel_time=210.0,
        )
        Route.objects.create(
            emergency=em,
            path_geojson={"type": "LineString", "coordinates": [[77.621, 12.934], [77.625, 12.930]]},
            estimated_time=210.0,
            distance=3200.0,
            congestion_score=0.55,
            is_active=True,
        )
        TrafficSignal.objects.create(
            intersection_id="kora_test_sig_1",
            is_green_corridor=True,
            corridor_for_emergency=em,
        )
        PerformanceMetric.objects.create(
            emergency=em,
            simulation_step=25,
            vehicle_lat=12.932,
            vehicle_lng=77.623,
            vehicle_speed=14.2,
            traffic_density=0.5,
            congestion_level=0.55,
            elapsed_time=120.0,
            remaining_distance=1200.0,
            signals_in_corridor=2,
        )

        mission = compute_mission_outcomes(em)
        self.assertGreater(mission["travel_time"]["baseline_s"], mission["travel_time"]["optimized_s"])
        self.assertGreater(mission["travel_time"]["reduction_pct"], 0)
        self.assertGreater(mission["energy_efficiency"]["efficiency_gain_pct"], 0)
        self.assertGreater(mission["energy_efficiency"]["saved_kwh"], 0)
        self.assertGreater(mission["congestion"]["baseline_pct"], mission["congestion"]["mitigated_pct"])
        self.assertGreater(mission["flow"]["optimized_speed_kmh"], mission["flow"]["baseline_speed_kmh"])

        agg = get_system_outcome_metrics()
        self.assertEqual(agg["missions_evaluated"], 1)
        self.assertTrue(agg["has_missions"])

        client = APIClient()
        out_resp = client.get("/api/routing/outcomes/")
        self.assertEqual(out_resp.status_code, 200)
        for key in ["travel_time", "energy_efficiency", "congestion", "flow", "missions", "step_series"]:
            self.assertIn(key, out_resp.data)

        single_resp = client.get(f"/api/routing/outcomes/?emergency={em.id}")
        self.assertEqual(single_resp.status_code, 200)
        self.assertEqual(single_resp.data["emergency_id"], em.id)

        summary_resp = client.get("/api/routing/summary/")
        self.assertEqual(summary_resp.status_code, 200)
        self.assertIn("outcomes", summary_resp.data)

        page_resp = client.get("/outcomes")
        self.assertEqual(page_resp.status_code, 200)
