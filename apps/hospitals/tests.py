from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.hospitals.models import HospitalAdmission, HospitalResourceLog
from apps.routing.models import Hospital
from apps.routing.services.hospital_matcher import HospitalMatcher
from apps.simulation.services.location_profiles import is_within_live_map_bounds


class HospitalManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.h1 = Hospital.objects.create(
            name="St. John's Hospital",
            address="Koramangala, Bangalore",
            location_lat=12.9279,
            location_lng=77.6271,
            total_beds=100,
            available_beds=10,
            has_icu=True,
            icu_beds_available=3,
            has_trauma_center=True,
            has_burn_unit=False,
            emergency_staff_count=20,
            is_active=True,
            accepting_emergencies=True,
        )
        self.h2 = Hospital.objects.create(
            name="Manipal Diverting",
            address="HAL Airport Road, Bangalore",
            location_lat=12.9592,
            location_lng=77.6482,
            total_beds=200,
            available_beds=25,
            has_icu=True,
            icu_beds_available=5,
            has_trauma_center=True,
            has_burn_unit=True,
            emergency_staff_count=30,
            is_active=True,
            accepting_emergencies=False,
        )

    def test_dashboard_page_renders(self):
        resp = self.client.get("/hospitals")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Hospital Management")

    def test_list_and_filter_hospitals(self):
        resp = self.client.get("/api/hospitals/?status=available")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        names = [h["name"] for h in resp.data]
        self.assertEqual(names, ["St. John's Hospital"])

        resp_divert = self.client.get("/api/hospitals/?status=diverting")
        self.assertEqual(resp_divert.status_code, status.HTTP_200_OK)
        self.assertEqual([h["name"] for h in resp_divert.data], ["Manipal Diverting"])

    def test_create_hospital_and_capacity_validation(self):
        bad_resp = self.client.post(
            "/api/hospitals/",
            {
                "name": "Invalid Hospital",
                "location_lat": 12.95,
                "location_lng": 77.60,
                "total_beds": 50,
                "available_beds": 60,
            },
            format="json",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

        ok_resp = self.client.post(
            "/api/hospitals/",
            {
                "name": "Sakra World Hospital",
                "address": "Bellandur, Bangalore",
                "location_lat": 12.9267,
                "location_lng": 77.6762,
                "total_beds": 120,
                "available_beds": 45,
                "has_icu": True,
                "icu_beds_available": 8,
                "has_trauma_center": False,
                "has_burn_unit": False,
                "emergency_staff_count": 18,
            },
            format="json",
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ok_resp.data["status_label"], "Accepting")
        self.assertTrue(
            HospitalResourceLog.objects.filter(
                hospital_id=ok_resp.data["id"],
                action=HospitalResourceLog.Action.CREATED,
            ).exists()
        )

    def test_adjust_beds_and_toggle_diversion(self):
        adj = self.client.post(
            f"/api/hospitals/{self.h1.id}/adjust-beds/",
            {"beds_delta": -2, "icu_delta": -1},
            format="json",
        )
        self.assertEqual(adj.status_code, status.HTTP_200_OK)
        self.assertEqual(adj.data["available_beds"], 8)
        self.assertEqual(adj.data["icu_beds_available"], 2)

        bad_adj = self.client.post(
            f"/api/hospitals/{self.h1.id}/adjust-beds/",
            {"beds_delta": -20},
            format="json",
        )
        self.assertEqual(bad_adj.status_code, status.HTTP_400_BAD_REQUEST)

        div = self.client.post(
            f"/api/hospitals/{self.h1.id}/toggle-diversion/",
            {},
            format="json",
        )
        self.assertEqual(div.status_code, status.HTTP_200_OK)
        self.assertFalse(div.data["accepting_emergencies"])
        self.assertEqual(div.data["status_label"], "Diverting")

    def test_admit_and_discharge_patient_flow(self):
        # Cannot admit to diverting hospital
        blocked = self.client.post(
            "/api/hospitals/admissions/",
            {"hospital": self.h2.id, "patient_name": "Test Patient", "bed_type": "general"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)

        # Admit ICU patient to h1
        admit = self.client.post(
            "/api/hospitals/admissions/",
            {
                "hospital": self.h1.id,
                "patient_name": "Asha Rao",
                "case_code": "ER-101",
                "bed_type": "icu",
                "severity": "critical",
            },
            format="json",
        )
        self.assertEqual(admit.status_code, status.HTTP_201_CREATED)
        self.h1.refresh_from_db()
        self.assertEqual(self.h1.available_beds, 9)
        self.assertEqual(self.h1.icu_beds_available, 2)

        # Discharge restores beds
        discharge = self.client.post(
            f"/api/hospitals/admissions/{admit.data['id']}/discharge/",
            {},
            format="json",
        )
        self.assertEqual(discharge.status_code, status.HTTP_200_OK)
        self.assertEqual(discharge.data["status"], HospitalAdmission.Status.DISCHARGED)
        self.h1.refresh_from_db()
        self.assertEqual(self.h1.available_beds, 10)
        self.assertEqual(self.h1.icu_beds_available, 3)

    def test_summary_recommend_and_matcher(self):
        summary = self.client.get("/api/hospitals/summary/")
        self.assertEqual(summary.status_code, status.HTTP_200_OK)
        self.assertEqual(summary.data["active_hospitals"], 2)
        self.assertEqual(summary.data["accepting_hospitals"], 1)
        self.assertEqual(summary.data["diverting_hospitals"], 1)
        self.assertEqual(summary.data["available_beds"], 35)

        rec_icu = self.client.get("/api/hospitals/recommend/?lat=12.93&lng=77.62&icu=true&trauma=true")
        self.assertEqual(rec_icu.status_code, status.HTTP_200_OK)
        self.assertEqual(len(rec_icu.data["hospitals"]), 1)
        self.assertEqual(rec_icu.data["hospitals"][0]["id"], self.h1.id)

        rec_burn = self.client.get("/api/hospitals/recommend/?lat=12.93&lng=77.62&burn=true")
        self.assertEqual(rec_burn.status_code, status.HTTP_200_OK)
        self.assertEqual(rec_burn.data["hospitals"], [])

        best = HospitalMatcher.find_best_hospital(12.93, 77.62, required_resources=["ICU", "Trauma"])
        self.assertEqual(best.id, self.h1.id)
        none_burn = HospitalMatcher.find_best_hospital(12.93, 77.62, required_resources=["Burn"])
        self.assertIsNone(none_burn)

    def test_live_map_bounds_and_area_scoping(self):
        # Reject hospital outside Live Map coverage bounds (e.g. Hebbal 13.0358, 77.5970)
        outside = self.client.post(
            "/api/hospitals/",
            {
                "name": "Outside Live Map Hospital",
                "location_lat": 13.0358,
                "location_lng": 77.5970,
                "total_beds": 100,
                "available_beds": 50,
            },
            format="json",
        )
        self.assertEqual(outside.status_code, status.HTTP_400_BAD_REQUEST)

        # Area filter scopes hospitals and summary to the chosen Live Map zone
        koramangala_list = self.client.get("/api/hospitals/?area=koramangala")
        self.assertEqual(koramangala_list.status_code, status.HTTP_200_OK)
        self.assertEqual([h["name"] for h in koramangala_list.data], ["St. John's Hospital"])
        self.assertEqual(koramangala_list.data[0]["area_id"], "koramangala")

        indiranagar_summary = self.client.get("/api/hospitals/summary/?area=indiranagar")
        self.assertEqual(indiranagar_summary.status_code, status.HTTP_200_OK)
        self.assertEqual(indiranagar_summary.data["active_hospitals"], 1)
        self.assertEqual(indiranagar_summary.data["diverting_hospitals"], 1)

    def test_seed_data_stays_within_live_map_bounds(self):
        call_command("seed_data", clear=True)
        seeded = Hospital.objects.all()
        self.assertEqual(seeded.count(), 13)
        for hospital in seeded:
            self.assertTrue(
                is_within_live_map_bounds(hospital.location_lat, hospital.location_lng),
                f"{hospital.name} is outside Live Map bounds",
            )
