"""
Hospital management domain services — capacity updates, diversion control,
patient admissions/discharges, network summary, and smart hospital ranking.
"""
import math
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.routing.models import Hospital
from apps.routing.services.hospital_matcher import filter_hospitals_by_resources
from apps.simulation.services.location_profiles import (
    LIVE_MAP_BOUNDS,
    get_profile,
    resolve_live_map_area,
)
from .models import HospitalAdmission, HospitalResourceLog


class HospitalManagementError(ValueError):
    """Raised when a hospital capacity or admission operation violates rules."""


def _haversine_km(lat1, lng1, lat2, lng2):
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lng / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def record_resource_log(hospital, action, prev_beds, prev_icu, note=""):
    """Create a HospitalResourceLog entry capturing capacity changes."""
    return HospitalResourceLog.objects.create(
        hospital=hospital,
        action=action,
        previous_available_beds=prev_beds,
        new_available_beds=hospital.available_beds,
        previous_icu_beds=prev_icu,
        new_icu_beds=hospital.icu_beds_available,
        note=note,
    )


def validate_hospital_capacity(total_beds, available_beds, icu_beds_available, emergency_staff_count):
    """Validate bed and staff bounds uniformly."""
    if total_beds < 0:
        raise HospitalManagementError("Total beds cannot be negative.")
    if available_beds < 0 or available_beds > total_beds:
        raise HospitalManagementError(
            f"Available beds ({available_beds}) must be between 0 and total beds ({total_beds})."
        )
    if icu_beds_available < 0 or icu_beds_available > total_beds:
        raise HospitalManagementError(
            f"ICU beds available ({icu_beds_available}) must be between 0 and total beds ({total_beds})."
        )
    if emergency_staff_count < 0:
        raise HospitalManagementError("Emergency staff count cannot be negative.")


@transaction.atomic
def adjust_hospital_beds(
    hospital_id,
    *,
    beds_delta=0,
    icu_delta=0,
    staff_delta=0,
    available_beds=None,
    icu_beds_available=None,
    emergency_staff_count=None,
    note="",
):
    """Adjust bed, ICU, or staff counts atomically with bounds validation."""
    hospital = Hospital.objects.select_for_update().get(pk=hospital_id)
    prev_beds = hospital.available_beds
    prev_icu = hospital.icu_beds_available

    new_beds = (
        int(available_beds)
        if available_beds is not None
        else hospital.available_beds + int(beds_delta)
    )
    new_icu = (
        int(icu_beds_available)
        if icu_beds_available is not None
        else hospital.icu_beds_available + int(icu_delta)
    )
    new_staff = (
        int(emergency_staff_count)
        if emergency_staff_count is not None
        else hospital.emergency_staff_count + int(staff_delta)
    )

    validate_hospital_capacity(hospital.total_beds, new_beds, new_icu, new_staff)

    if new_icu > 0 and not hospital.has_icu:
        raise HospitalManagementError("Cannot assign ICU beds when hospital has ICU disabled.")

    hospital.available_beds = new_beds
    hospital.icu_beds_available = new_icu
    hospital.emergency_staff_count = new_staff
    hospital.save(update_fields=["available_beds", "icu_beds_available", "emergency_staff_count", "updated_at"])

    record_resource_log(
        hospital,
        HospitalResourceLog.Action.BED_ADJUSTED,
        prev_beds,
        prev_icu,
        note=note or "Manual bed/staff capacity adjustment",
    )
    return hospital


@transaction.atomic
def toggle_hospital_diversion(hospital_id, *, accepting=None, note=""):
    """Toggle or set emergency acceptance (diversion status) for a hospital."""
    hospital = Hospital.objects.select_for_update().get(pk=hospital_id)
    prev_beds = hospital.available_beds
    prev_icu = hospital.icu_beds_available

    target = (not hospital.accepting_emergencies) if accepting is None else bool(accepting)
    hospital.accepting_emergencies = target
    hospital.save(update_fields=["accepting_emergencies", "updated_at"])

    action = (
        HospitalResourceLog.Action.DIVERSION_OFF
        if target
        else HospitalResourceLog.Action.DIVERSION_ON
    )
    default_note = "Hospital now accepting emergencies" if target else "Hospital placed on emergency diversion"
    record_resource_log(hospital, action, prev_beds, prev_icu, note=note or default_note)
    return hospital


@transaction.atomic
def admit_patient(
    hospital_id,
    *,
    patient_name,
    bed_type=HospitalAdmission.BedType.GENERAL,
    severity=HospitalAdmission.Severity.HIGH,
    case_code="",
    vehicle_id="",
    emergency=None,
    notes="",
):
    """Admit a patient to a hospital and decrement available bed capacity."""
    hospital = Hospital.objects.select_for_update().get(pk=hospital_id)
    if not hospital.is_active:
        raise HospitalManagementError(f"{hospital.name} is currently inactive.")
    if not hospital.accepting_emergencies:
        raise HospitalManagementError(f"{hospital.name} is on emergency diversion.")
    if hospital.available_beds <= 0:
        raise HospitalManagementError(f"{hospital.name} has no available beds.")
    if bed_type == HospitalAdmission.BedType.ICU:
        if not hospital.has_icu or hospital.icu_beds_available <= 0:
            raise HospitalManagementError(f"{hospital.name} has no available ICU beds.")

    prev_beds = hospital.available_beds
    prev_icu = hospital.icu_beds_available

    hospital.available_beds -= 1
    if bed_type == HospitalAdmission.BedType.ICU:
        hospital.icu_beds_available -= 1
    hospital.save(update_fields=["available_beds", "icu_beds_available", "updated_at"])

    admission = HospitalAdmission.objects.create(
        hospital=hospital,
        emergency=emergency,
        patient_name=patient_name.strip(),
        case_code=case_code.strip(),
        vehicle_id=vehicle_id.strip(),
        bed_type=bed_type,
        severity=severity,
        status=HospitalAdmission.Status.ADMITTED,
        notes=notes.strip(),
    )

    record_resource_log(
        hospital,
        HospitalResourceLog.Action.ADMITTED,
        prev_beds,
        prev_icu,
        note=f"Admitted {admission.patient_name} ({admission.get_bed_type_display()})",
    )
    return admission


@transaction.atomic
def discharge_patient(admission_id, *, note=""):
    """Discharge an admitted patient and release the occupied bed."""
    admission = HospitalAdmission.objects.select_related("hospital").select_for_update().get(pk=admission_id)
    if admission.status == HospitalAdmission.Status.DISCHARGED:
        raise HospitalManagementError("Patient has already been discharged.")

    hospital = Hospital.objects.select_for_update().get(pk=admission.hospital_id)
    prev_beds = hospital.available_beds
    prev_icu = hospital.icu_beds_available

    was_admitted = admission.status == HospitalAdmission.Status.ADMITTED
    admission.status = HospitalAdmission.Status.DISCHARGED
    admission.discharged_at = timezone.now()
    if note:
        admission.notes = f"{admission.notes}\nDischarge: {note}".strip()
    admission.save(update_fields=["status", "discharged_at", "notes", "updated_at"])

    if was_admitted:
        hospital.available_beds = min(hospital.total_beds, hospital.available_beds + 1)
        if admission.bed_type == HospitalAdmission.BedType.ICU and hospital.has_icu:
            hospital.icu_beds_available = min(hospital.total_beds, hospital.icu_beds_available + 1)
        hospital.save(update_fields=["available_beds", "icu_beds_available", "updated_at"])

    record_resource_log(
        hospital,
        HospitalResourceLog.Action.DISCHARGED,
        prev_beds,
        prev_icu,
        note=note or f"Discharged {admission.patient_name}",
    )
    return admission


def filter_hospitals_to_live_map(queryset, area_id=None):
    """Restrict a Hospital queryset to the Live Map coverage bounds and optional area."""
    qs = queryset.filter(
        location_lat__gte=LIVE_MAP_BOUNDS["min_lat"],
        location_lat__lte=LIVE_MAP_BOUNDS["max_lat"],
        location_lng__gte=LIVE_MAP_BOUNDS["min_lng"],
        location_lng__lte=LIVE_MAP_BOUNDS["max_lng"],
    )
    if area_id and get_profile(area_id):
        matching_ids = [
            h.id
            for h in qs
            if resolve_live_map_area(h.location_lat, h.location_lng)[0] == area_id
        ]
        qs = qs.filter(id__in=matching_ids)
    return qs


def get_network_summary(area_id=None):
    """Aggregate real-time hospital network capacity within the Live Map limits."""
    scoped = filter_hospitals_to_live_map(Hospital.objects.all(), area_id=area_id)
    agg = scoped.aggregate(
        total_hospitals=Count("id"),
        active_hospitals=Count("id", filter=Q(is_active=True)),
        accepting_hospitals=Count(
            "id", filter=Q(is_active=True, accepting_emergencies=True, available_beds__gt=0)
        ),
        diverting_hospitals=Count("id", filter=Q(is_active=True, accepting_emergencies=False)),
        full_hospitals=Count("id", filter=Q(is_active=True, available_beds=0)),
        total_beds=Sum("total_beds", filter=Q(is_active=True)),
        available_beds=Sum("available_beds", filter=Q(is_active=True)),
        total_icu_available=Sum("icu_beds_available", filter=Q(is_active=True, has_icu=True)),
        total_staff=Sum("emergency_staff_count", filter=Q(is_active=True)),
    )
    total_beds = agg["total_beds"] or 0
    available_beds = agg["available_beds"] or 0
    occupied_beds = max(0, total_beds - available_beds)
    occupancy_rate = round((occupied_beds / total_beds) * 100, 1) if total_beds > 0 else 0.0

    active_admissions = HospitalAdmission.objects.filter(
        hospital__in=scoped,
        status__in=[HospitalAdmission.Status.INCOMING, HospitalAdmission.Status.ADMITTED],
    ).count()

    return {
        "total_hospitals": agg["total_hospitals"] or 0,
        "active_hospitals": agg["active_hospitals"] or 0,
        "accepting_hospitals": agg["accepting_hospitals"] or 0,
        "diverting_hospitals": agg["diverting_hospitals"] or 0,
        "full_hospitals": agg["full_hospitals"] or 0,
        "total_beds": total_beds,
        "available_beds": available_beds,
        "occupied_beds": occupied_beds,
        "occupancy_rate": occupancy_rate,
        "total_icu_available": agg["total_icu_available"] or 0,
        "total_staff": agg["total_staff"] or 0,
        "active_admissions": active_admissions,
    }


def recommend_hospitals(lat, lng, *, required_resources=None, area_id=None, limit=5):
    """Rank available Live Map hospitals by proximity, bed capacity, and facilities."""
    qs = filter_hospitals_to_live_map(
        Hospital.objects.filter(is_active=True, accepting_emergencies=True, available_beds__gt=0),
        area_id=area_id,
    )
    qs = filter_hospitals_by_resources(qs, required_resources)

    ranked = []
    for h in qs:
        dist_km = _haversine_km(lat, lng, h.location_lat, h.location_lng)
        # Approximate urban emergency travel time at ~35 km/h
        eta_min = max(1, round((dist_km / 35.0) * 60))
        capacity_bonus = min(h.available_beds / max(h.total_beds, 1), 1.0) * 1.5
        score = dist_km - capacity_bonus
        ranked.append(
            {
                "id": h.id,
                "name": h.name,
                "address": h.address,
                "location_lat": h.location_lat,
                "location_lng": h.location_lng,
                "available_beds": h.available_beds,
                "total_beds": h.total_beds,
                "icu_beds_available": h.icu_beds_available,
                "has_icu": h.has_icu,
                "has_trauma_center": h.has_trauma_center,
                "has_burn_unit": h.has_burn_unit,
                "emergency_staff_count": h.emergency_staff_count,
                "distance_km": round(dist_km, 2),
                "eta_minutes": eta_min,
                "score": round(score, 3),
            }
        )

    ranked.sort(key=lambda item: item["score"])
    return ranked[:limit]
