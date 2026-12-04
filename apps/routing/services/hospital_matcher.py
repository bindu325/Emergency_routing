"""
Hospital Matching Service.
Selects the best destination hospital based on resource availability and distance.
"""
import logging
from django.db.models import Q
from apps.routing.models import Hospital
from apps.simulation.services.location_profiles import LIVE_MAP_BOUNDS

logger = logging.getLogger(__name__)

RESOURCE_FILTERS = {
    "icu": Q(has_icu=True, icu_beds_available__gt=0),
    "trauma": Q(has_trauma_center=True),
    "burn": Q(has_burn_unit=True),
}


def filter_hospitals_by_resources(queryset, required_resources):
    """Filter a Hospital queryset by required capability tags."""
    if not required_resources:
        return queryset
    for res in required_resources:
        q_obj = RESOURCE_FILTERS.get(res.strip().lower())
        if q_obj is not None:
            queryset = queryset.filter(q_obj)
        else:
            logger.info(f"Unknown required resource filter ignored: {res}")
    return queryset


class HospitalMatcher:

    @staticmethod
    def find_best_hospital(current_lat, current_lng, required_resources=None):
        """
        Finds the optimal hospital by checking available beds, specialized resources,
        and geographic proximity (Euclidean for now, routing distance in prod).
        """
        hospitals = Hospital.objects.filter(
            is_active=True,
            accepting_emergencies=True,
            available_beds__gt=0,
            location_lat__gte=LIVE_MAP_BOUNDS["min_lat"],
            location_lat__lte=LIVE_MAP_BOUNDS["max_lat"],
            location_lng__gte=LIVE_MAP_BOUNDS["min_lng"],
            location_lng__lte=LIVE_MAP_BOUNDS["max_lng"],
        )
        hospitals = filter_hospitals_by_resources(hospitals, required_resources)
                
        best_hospital = None
        min_distance = float('inf')
        
        for hospital in hospitals:
            # Simple Euclidean distance for prototype
            # Production uses osmnx/networkx shortest path length
            dist = ((hospital.location_lat - current_lat)**2 + (hospital.location_lng - current_lng)**2)**0.5
            
            # Simple scoring: closer is better, but more beds is a tie-breaker
            score = dist - (hospital.available_beds * 0.0001)
            
            if score < min_distance:
                min_distance = score
                best_hospital = hospital
                
        return best_hospital
