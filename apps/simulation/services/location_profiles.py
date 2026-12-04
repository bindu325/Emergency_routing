"""
Location profiles for multi-area simulation support.
Defines the 6 Live Map areas across Bangalore with exact bounds, coordinates, and hospitals.
"""

LIVE_MAP_BOUNDS = {
    "min_lat": 12.830,
    "max_lat": 12.990,
    "min_lng": 77.575,
    "max_lng": 77.770,
}

LOCATION_PROFILES = {
    "koramangala": {
        "id": "koramangala",
        "name": "Koramangala",
        "center": [12.9300, 77.6250],
        "zoom": 14,
        "bounds": [[12.918, 77.608], [12.942, 77.642]],
        "description": "Major commercial and residential hub in South Bangalore",
        "landmarks": [
            {"name": "Forum Mall", "lat": 12.9340, "lng": 77.6107},
            {"name": "Sony World Signal", "lat": 12.9354, "lng": 77.6168},
            {"name": "Koramangala BDA Complex", "lat": 12.9308, "lng": 77.6228},
        ],
        "hospitals": [
            {
                "name": "Fortis Hospital",
                "address": "Koramangala 4th Block, Bangalore",
                "lat": 12.9264,
                "lng": 77.6100,
                "total_beds": 250,
                "available_beds": 60,
                "has_icu": True,
                "icu_beds_available": 12,
                "has_trauma_center": True,
                "has_burn_unit": True,
                "emergency_staff_count": 30,
                "accepting_emergencies": True,
            },
            {
                "name": "Sakra World Hospital",
                "address": "Outer Ring Road, Koramangala-Bellandur, Bangalore",
                "lat": 12.9249,
                "lng": 77.6480,
                "total_beds": 200,
                "available_beds": 35,
                "has_icu": True,
                "icu_beds_available": 6,
                "has_trauma_center": False,
                "has_burn_unit": False,
                "emergency_staff_count": 20,
                "accepting_emergencies": True,
            },
            {
                "name": "St. John's Hospital",
                "address": "Sarjapur Road, Koramangala, Bangalore",
                "lat": 12.9290,
                "lng": 77.6170,
                "total_beds": 220,
                "available_beds": 45,
                "has_icu": True,
                "icu_beds_available": 8,
                "has_trauma_center": True,
                "has_burn_unit": False,
                "emergency_staff_count": 25,
                "accepting_emergencies": True,
            },
        ],
        "hotspots": [
            {"name": "Koramangala 4th Block Junction", "lat": 12.9340, "lng": 77.6210},
            {"name": "Koramangala Ring Road", "lat": 12.9280, "lng": 77.6150},
        ],
        "sumo_config": "sumo_config/city.sumocfg",
    },
    "indiranagar": {
        "id": "indiranagar",
        "name": "Indiranagar",
        "center": [12.9784, 77.6408],
        "zoom": 14,
        "bounds": [[12.968, 77.628], [12.990, 77.655]],
        "description": "Upscale neighborhood with busy 100 Feet Road and nightlife",
        "landmarks": [
            {"name": "100 Feet Road", "lat": 12.9780, "lng": 77.6390},
            {"name": "Indiranagar Metro", "lat": 12.9784, "lng": 77.6402},
            {"name": "Defence Colony", "lat": 12.9714, "lng": 77.6462},
        ],
        "hospitals": [
            {
                "name": "Manipal Hospital",
                "address": "HAL Old Airport Road, Indiranagar, Bangalore",
                "lat": 12.9594,
                "lng": 77.6446,
                "total_beds": 350,
                "available_beds": 0,
                "has_icu": True,
                "icu_beds_available": 0,
                "has_trauma_center": True,
                "has_burn_unit": False,
                "emergency_staff_count": 40,
                "accepting_emergencies": False,
            },
            {
                "name": "Vikram Hospital",
                "address": "100 Feet Road, Indiranagar, Bangalore",
                "lat": 12.9810,
                "lng": 77.6320,
                "total_beds": 180,
                "available_beds": 42,
                "has_icu": True,
                "icu_beds_available": 9,
                "has_trauma_center": True,
                "has_burn_unit": False,
                "emergency_staff_count": 22,
                "accepting_emergencies": True,
            },
        ],
        "hotspots": [
            {"name": "CMH Road Junction", "lat": 12.9816, "lng": 77.6376},
            {"name": "Domlur Flyover", "lat": 12.9618, "lng": 77.6376},
        ],
        "sumo_config": "sumo_config/city.sumocfg",
    },
    "mg_road": {
        "id": "mg_road",
        "name": "MG Road / Brigade Road",
        "center": [12.9716, 77.6070],
        "zoom": 15,
        "bounds": [[12.964, 77.594], [12.980, 77.618]],
        "description": "Central business district and iconic commercial corridor",
        "landmarks": [
            {"name": "MG Road Metro", "lat": 12.9757, "lng": 77.6065},
            {"name": "Brigade Road", "lat": 12.9720, "lng": 77.6068},
            {"name": "UB City Mall", "lat": 12.9714, "lng": 77.5955},
        ],
        "hospitals": [
            {
                "name": "Mallya Hospital",
                "address": "Vittal Mallya Road, MG Road, Bangalore",
                "lat": 12.9730,
                "lng": 77.5968,
                "total_beds": 200,
                "available_beds": 38,
                "has_icu": True,
                "icu_beds_available": 7,
                "has_trauma_center": True,
                "has_burn_unit": False,
                "emergency_staff_count": 24,
                "accepting_emergencies": True,
            },
            {
                "name": "Hosmat Hospital",
                "address": "Magrath Road, Brigade Road, Bangalore",
                "lat": 12.9680,
                "lng": 77.6095,
                "total_beds": 180,
                "available_beds": 28,
                "has_icu": True,
                "icu_beds_available": 6,
                "has_trauma_center": True,
                "has_burn_unit": True,
                "emergency_staff_count": 20,
                "accepting_emergencies": True,
            },
        ],
        "hotspots": [
            {"name": "Trinity Circle", "lat": 12.9706, "lng": 77.6060},
            {"name": "Anil Kumble Circle", "lat": 12.9793, "lng": 77.6006},
        ],
        "sumo_config": "sumo_config/city.sumocfg",
    },
    "whitefield": {
        "id": "whitefield",
        "name": "Whitefield",
        "center": [12.9698, 77.7500],
        "zoom": 14,
        "bounds": [[12.955, 77.730], [12.990, 77.770]],
        "description": "Major IT hub with dense office traffic and tech parks",
        "landmarks": [
            {"name": "ITPL", "lat": 12.9858, "lng": 77.7280},
            {"name": "Phoenix Marketcity", "lat": 12.9973, "lng": 77.6961},
            {"name": "Whitefield Railway Station", "lat": 12.9768, "lng": 77.7518},
        ],
        "hospitals": [
            {
                "name": "Columbia Asia Hospital",
                "address": "Varthur Road, Whitefield, Bangalore",
                "lat": 12.9606,
                "lng": 77.7428,
                "total_beds": 180,
                "available_beds": 32,
                "has_icu": True,
                "icu_beds_available": 5,
                "has_trauma_center": False,
                "has_burn_unit": False,
                "emergency_staff_count": 18,
                "accepting_emergencies": True,
            },
            {
                "name": "Narayana Health",
                "address": "Whitefield Main Road, Bangalore",
                "lat": 12.9750,
                "lng": 77.7550,
                "total_beds": 260,
                "available_beds": 64,
                "has_icu": True,
                "icu_beds_available": 14,
                "has_trauma_center": True,
                "has_burn_unit": True,
                "emergency_staff_count": 32,
                "accepting_emergencies": True,
            },
        ],
        "hotspots": [
            {"name": "Whitefield Main Road", "lat": 12.9700, "lng": 77.7490},
            {"name": "Varthur Road Junction", "lat": 12.9564, "lng": 77.7400},
        ],
        "sumo_config": "sumo_config/city.sumocfg",
    },
    "jayanagar": {
        "id": "jayanagar",
        "name": "Jayanagar",
        "center": [12.9250, 77.5938],
        "zoom": 14,
        "bounds": [[12.912, 77.575], [12.940, 77.610]],
        "description": "One of the largest planned layouts with busy commercial streets",
        "landmarks": [
            {"name": "Jayanagar 4th Block", "lat": 12.9254, "lng": 77.5830},
            {"name": "Cool Joint Circle", "lat": 12.9232, "lng": 77.5837},
            {"name": "Jayanagar Shopping Complex", "lat": 12.9255, "lng": 77.5831},
        ],
        "hospitals": [
            {
                "name": "Jayadeva Hospital",
                "address": "Bannerghatta Main Road, Jayanagar, Bangalore",
                "lat": 12.9168,
                "lng": 77.5994,
                "total_beds": 300,
                "available_beds": 78,
                "has_icu": True,
                "icu_beds_available": 16,
                "has_trauma_center": True,
                "has_burn_unit": False,
                "emergency_staff_count": 35,
                "accepting_emergencies": True,
            },
            {
                "name": "Sagar Hospital",
                "address": "Tilak Nagar, Jayanagar, Bangalore",
                "lat": 12.9119,
                "lng": 77.5781,
                "total_beds": 220,
                "available_beds": 40,
                "has_icu": True,
                "icu_beds_available": 8,
                "has_trauma_center": True,
                "has_burn_unit": True,
                "emergency_staff_count": 25,
                "accepting_emergencies": True,
            },
        ],
        "hotspots": [
            {"name": "South End Circle", "lat": 12.9365, "lng": 77.5825},
            {"name": "Jayanagar 9th Block", "lat": 12.9186, "lng": 77.5826},
        ],
        "sumo_config": "sumo_config/city.sumocfg",
    },
    "electronic_city": {
        "id": "electronic_city",
        "name": "Electronic City",
        "center": [12.8450, 77.6630],
        "zoom": 14,
        "bounds": [[12.830, 77.648], [12.860, 77.680]],
        "description": "Major IT hub in South Bangalore with the elevated expressway",
        "landmarks": [
            {"name": "Infosys Campus", "lat": 12.8428, "lng": 77.6600},
            {"name": "Wipro Campus", "lat": 12.8344, "lng": 77.6631},
            {"name": "Electronic City Flyover", "lat": 12.8496, "lng": 77.6604},
        ],
        "hospitals": [
            {
                "name": "Narayana Multispeciality",
                "address": "Hosur Road, Electronic City, Bangalore",
                "lat": 12.8600,
                "lng": 77.6500,
                "total_beds": 400,
                "available_beds": 95,
                "has_icu": True,
                "icu_beds_available": 18,
                "has_trauma_center": True,
                "has_burn_unit": True,
                "emergency_staff_count": 42,
                "accepting_emergencies": True,
            },
            {
                "name": "Sparsh Hospital",
                "address": "Phase 1, Electronic City, Bangalore",
                "lat": 12.8500,
                "lng": 77.6700,
                "total_beds": 210,
                "available_beds": 50,
                "has_icu": True,
                "icu_beds_available": 10,
                "has_trauma_center": True,
                "has_burn_unit": False,
                "emergency_staff_count": 26,
                "accepting_emergencies": True,
            },
        ],
        "hotspots": [
            {"name": "Silk Board Junction", "lat": 12.9172, "lng": 77.6224},
            {"name": "Hosur Road Signal", "lat": 12.8600, "lng": 77.6648},
        ],
        "sumo_config": "sumo_config/city.sumocfg",
    },
}


def get_all_profiles():
    """Returns a list of all location profiles."""
    return list(LOCATION_PROFILES.values())


def get_profile(profile_id):
    """Returns a single location profile by ID."""
    return LOCATION_PROFILES.get(profile_id)


def get_live_map_hospitals():
    """Flatten all hospitals defined inside the Live Map areas."""
    hospitals = []
    for area_id, profile in LOCATION_PROFILES.items():
        for h in profile.get("hospitals", []):
            item = dict(h)
            item["area_id"] = area_id
            item["area_name"] = profile["name"]
            hospitals.append(item)
    return hospitals


def is_within_live_map_bounds(lat, lng):
    """Return True if coordinates fall within the Live Map coverage bounds."""
    return (
        LIVE_MAP_BOUNDS["min_lat"] <= lat <= LIVE_MAP_BOUNDS["max_lat"]
        and LIVE_MAP_BOUNDS["min_lng"] <= lng <= LIVE_MAP_BOUNDS["max_lng"]
    )


def resolve_live_map_area(lat, lng):
    """Find the Live Map area matching (or closest to) a coordinate pair."""
    for area_id, profile in LOCATION_PROFILES.items():
        (min_lat, min_lng), (max_lat, max_lng) = profile["bounds"]
        if min_lat <= lat <= max_lat and min_lng <= lng <= max_lng:
            return area_id, profile["name"]

    best_id, best_name, best_dist = "koramangala", "Koramangala", float("inf")
    for area_id, profile in LOCATION_PROFILES.items():
        c_lat, c_lng = profile["center"]
        dist = (lat - c_lat) ** 2 + (lng - c_lng) ** 2
        if dist < best_dist:
            best_id, best_name, best_dist = area_id, profile["name"], dist
    return best_id, best_name
