"""
Hospital management REST API views.
"""
from django.db.models import Count, Q
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from apps.routing.models import Hospital
from .models import HospitalAdmission, HospitalResourceLog
from .serializers import (
    HospitalAdmissionSerializer,
    HospitalManageSerializer,
    HospitalResourceLogSerializer,
)
from .services import (
    HospitalManagementError,
    adjust_hospital_beds,
    admit_patient,
    discharge_patient,
    filter_hospitals_to_live_map,
    get_network_summary,
    recommend_hospitals,
    record_resource_log,
    toggle_hospital_diversion,
)


def _truthy(value):
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


class HospitalViewSet(viewsets.ModelViewSet):
    """
    Full CRUD and operational actions for Hospital management.
    GET    /api/hospitals/
    POST   /api/hospitals/
    GET    /api/hospitals/<id>/
    PATCH  /api/hospitals/<id>/
    DELETE /api/hospitals/<id>/
    """

    serializer_class = HospitalManageSerializer
    pagination_class = None

    def get_queryset(self):
        params = self.request.query_params
        area = params.get("area", "").strip() or None
        qs = filter_hospitals_to_live_map(
            Hospital.objects.annotate(
                active_admissions_annotated=Count(
                    "admissions",
                    filter=Q(
                        admissions__status__in=[
                            HospitalAdmission.Status.INCOMING,
                            HospitalAdmission.Status.ADMITTED,
                        ]
                    ),
                )
            ).order_by("-accepting_emergencies", "-available_beds", "name"),
            area_id=area,
        )

        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(address__icontains=search))

        status_filter = params.get("status", "").strip().lower()
        if status_filter == "available":
            qs = qs.filter(is_active=True, accepting_emergencies=True, available_beds__gt=0)
        elif status_filter == "diverting":
            qs = qs.filter(is_active=True, accepting_emergencies=False)
        elif status_filter == "full":
            qs = qs.filter(is_active=True, available_beds=0)
        elif status_filter == "inactive":
            qs = qs.filter(is_active=False)

        if _truthy(params.get("has_icu")):
            qs = qs.filter(has_icu=True, icu_beds_available__gt=0)
        if _truthy(params.get("has_trauma")):
            qs = qs.filter(has_trauma_center=True)
        if _truthy(params.get("has_burn")):
            qs = qs.filter(has_burn_unit=True)

        return qs

    def perform_create(self, serializer):
        hospital = serializer.save()
        record_resource_log(
            hospital,
            HospitalResourceLog.Action.CREATED,
            0,
            0,
            note=f"Registered {hospital.name} ({hospital.available_beds}/{hospital.total_beds} beds)",
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        prev_beds = instance.available_beds
        prev_icu = instance.icu_beds_available
        hospital = serializer.save()
        record_resource_log(
            hospital,
            HospitalResourceLog.Action.UPDATED,
            prev_beds,
            prev_icu,
            note=f"Updated profile/capacity for {hospital.name}",
        )

    @action(detail=True, methods=["post"], url_path="toggle-diversion")
    def toggle_diversion(self, request, pk=None):
        """POST /api/hospitals/<id>/toggle-diversion/ — toggle emergency diversion."""
        accepting = request.data.get("accepting_emergencies", None)
        note = request.data.get("note", "")
        try:
            hospital = toggle_hospital_diversion(pk, accepting=accepting, note=note)
        except Hospital.DoesNotExist:
            return Response({"error": "Hospital not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(hospital).data)

    @action(detail=True, methods=["post"], url_path="adjust-beds")
    def adjust_beds(self, request, pk=None):
        """POST /api/hospitals/<id>/adjust-beds/ — adjust beds, ICU beds, or staff."""
        data = request.data
        try:
            hospital = adjust_hospital_beds(
                pk,
                beds_delta=data.get("beds_delta", 0),
                icu_delta=data.get("icu_delta", 0),
                staff_delta=data.get("staff_delta", 0),
                available_beds=data.get("available_beds"),
                icu_beds_available=data.get("icu_beds_available"),
                emergency_staff_count=data.get("emergency_staff_count"),
                note=data.get("note", ""),
            )
        except Hospital.DoesNotExist:
            return Response({"error": "Hospital not found."}, status=status.HTTP_404_NOT_FOUND)
        except (HospitalManagementError, ValueError, TypeError) as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(hospital).data)


class HospitalAdmissionListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/hospitals/admissions/ — list patient admissions
    POST /api/hospitals/admissions/ — admit a patient and allocate a bed
    """

    serializer_class = HospitalAdmissionSerializer
    pagination_class = None

    def get_queryset(self):
        qs = HospitalAdmission.objects.select_related("hospital", "emergency").all()
        hospital_id = self.request.query_params.get("hospital")
        status_filter = self.request.query_params.get("status")
        if hospital_id:
            qs = qs.filter(hospital_id=hospital_id)
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs[:50]

    def create(self, request, *args, **kwargs):
        data = request.data
        hospital_id = data.get("hospital")
        patient_name = (data.get("patient_name") or "").strip()
        if not hospital_id or not patient_name:
            return Response(
                {"error": "Both 'hospital' and 'patient_name' are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            admission = admit_patient(
                int(hospital_id),
                patient_name=patient_name,
                bed_type=data.get("bed_type", HospitalAdmission.BedType.GENERAL),
                severity=data.get("severity", HospitalAdmission.Severity.HIGH),
                case_code=data.get("case_code", ""),
                vehicle_id=data.get("vehicle_id", ""),
                notes=data.get("notes", ""),
            )
        except Hospital.DoesNotExist:
            return Response({"error": "Hospital not found."}, status=status.HTTP_404_NOT_FOUND)
        except (HospitalManagementError, ValueError, TypeError) as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(self.get_serializer(admission).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def discharge_admission_view(request, pk):
    """POST /api/hospitals/admissions/<id>/discharge/ — discharge patient and free bed."""
    note = request.data.get("note", "")
    try:
        admission = discharge_patient(pk, note=note)
    except HospitalAdmission.DoesNotExist:
        return Response({"error": "Admission record not found."}, status=status.HTTP_404_NOT_FOUND)
    except HospitalManagementError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(HospitalAdmissionSerializer(admission).data)


class HospitalResourceLogListView(generics.ListAPIView):
    """GET /api/hospitals/logs/ — recent hospital capacity & diversion audit logs."""

    serializer_class = HospitalResourceLogSerializer
    pagination_class = None

    def get_queryset(self):
        qs = HospitalResourceLog.objects.select_related("hospital").all()
        hospital_id = self.request.query_params.get("hospital")
        if hospital_id:
            qs = qs.filter(hospital_id=hospital_id)
        return qs[:40]


@api_view(["GET"])
def hospital_network_summary(request):
    """GET /api/hospitals/summary/?area=... — Live Map hospital network metrics."""
    area = request.query_params.get("area", "").strip() or None
    return Response(get_network_summary(area_id=area))


@api_view(["GET"])
def hospital_recommendations(request):
    """GET /api/hospitals/recommend/?lat=...&lng=...&icu=true&trauma=true&burn=true"""
    try:
        lat = float(request.query_params.get("lat", 12.9300))
        lng = float(request.query_params.get("lng", 77.6250))
    except ValueError:
        return Response({"error": "Invalid lat/lng coordinates."}, status=status.HTTP_400_BAD_REQUEST)

    required = []
    if _truthy(request.query_params.get("icu")):
        required.append("icu")
    if _truthy(request.query_params.get("trauma")):
        required.append("trauma")
    if _truthy(request.query_params.get("burn")):
        required.append("burn")

    area = request.query_params.get("area", "").strip() or None
    results = recommend_hospitals(lat, lng, required_resources=required or None, area_id=area)
    return Response({"origin": {"lat": lat, "lng": lng}, "required": required, "hospitals": results})
