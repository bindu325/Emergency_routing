"""
Management command to seed the database with hospitals matching the Live Map areas.
Usage: python manage.py seed_data [--clear]
"""
from django.core.management.base import BaseCommand

from apps.routing.models import Hospital
from apps.simulation.services.location_profiles import get_live_map_hospitals


class Command(BaseCommand):
    help = "Seeds the database with hospitals inside the Live Map operational areas"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing hospital data before seeding",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            self.stdout.write("Clearing existing hospital data...")
            Hospital.objects.all().delete()

        self._seed_hospitals()
        self.stdout.write(self.style.SUCCESS("[OK] Database seeded successfully!"))

    def _seed_hospitals(self):
        """Seed hospitals matching the 6 Live Map zones in Bangalore."""
        live_hospitals = get_live_map_hospitals()
        created_count = 0
        updated_count = 0

        for h in live_hospitals:
            defaults = {
                "address": h["address"],
                "location_lat": h["lat"],
                "location_lng": h["lng"],
                "total_beds": h["total_beds"],
                "available_beds": h["available_beds"],
                "has_icu": h["has_icu"],
                "icu_beds_available": h["icu_beds_available"],
                "has_trauma_center": h["has_trauma_center"],
                "has_burn_unit": h["has_burn_unit"],
                "emergency_staff_count": h["emergency_staff_count"],
                "is_active": True,
                "accepting_emergencies": h["accepting_emergencies"],
            }
            _, created = Hospital.objects.update_or_create(
                name=h["name"],
                defaults=defaults,
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(
            f"  Hospitals: {created_count} created, {updated_count} synced to Live Map areas"
        )
