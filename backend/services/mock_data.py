"""
services/mock_data.py — Realistic fallback data for travel options.

When browser_fetch fails (timeout, block, selector mismatch, or unconfigured region),
each transport agent calls its corresponding function here to get realistic
placeholder data tagged with is_live_data=False.

Includes structured tier_options (General, Sleeper, 3rd AC for train; Normal Seater,
Non-AC Sleeper, AC Sleeper for bus; Auto-rickshaw, Taxi/Cab for local hops).
"""

from typing import Any


def _normalize(name: str) -> str:
    return name.lower().strip()


def _attach_tiers_and_scale(options: list[dict], mode: str, num_travelers: int) -> list[dict]:
    result = []
    for opt in options:
        o = dict(opt)
        ppp = float(o.get("price_per_person", 0))

        if mode == "train":
            base_3a = ppp
            sl_price = round(base_3a * 0.55)
            gen_price = round(base_3a * 0.25)
            tiers = [
                {"tier": "General", "price_per_person": gen_price, "total_cost": gen_price * num_travelers, "note": "No reserved seating"},
                {"tier": "Sleeper", "price_per_person": sl_price, "total_cost": sl_price * num_travelers, "note": "Non-AC, open berths"},
                {"tier": "3rd AC", "price_per_person": base_3a, "total_cost": base_3a * num_travelers, "note": "AC, curtained berths"},
            ]
            o["selected_tier"] = o.get("class") or "3rd AC"
            o["tier_options"] = tiers

        elif mode == "bus":
            base_ac = ppp
            non_ac_price = round(base_ac * 0.70)
            seater_price = round(base_ac * 0.40)
            tiers = [
                {"tier": "Normal Seater", "price_per_person": seater_price, "total_cost": seater_price * num_travelers, "note": "Standard push-back seats"},
                {"tier": "Non-AC Sleeper", "price_per_person": non_ac_price, "total_cost": non_ac_price * num_travelers, "note": "Non-AC sleeper berths"},
                {"tier": "AC Sleeper", "price_per_person": base_ac, "total_cost": base_ac * num_travelers, "note": "AC sleeper berths"},
            ]
            o["selected_tier"] = o.get("vehicle_type") or "AC Sleeper"
            o["tier_options"] = tiers

        elif mode in ("cab", "auto", "auto/cab", "local_hop"):
            base_cab = ppp
            auto_price = round(base_cab * 0.35)
            tiers = [
                {"tier": "Auto-rickshaw", "price_per_person": auto_price, "total_cost": auto_price * num_travelers, "note": "Auto — best for short distance (~15km max)"},
                {"tier": "Taxi/Cab", "price_per_person": base_cab, "total_cost": base_cab * num_travelers, "note": "Standard door-to-door cab"},
            ]
            o["selected_tier"] = "Taxi/Cab"
            o["tier_options"] = tiers

        o["price_per_person"] = ppp
        o["total_cost"] = ppp * num_travelers
        o["num_travelers"] = num_travelers
        if "is_live_data" not in o:
            o["is_live_data"] = False
        if "note" not in o or not o["note"]:
            o["note"] = "estimated, live fetch unavailable"
        result.append(o)
    return result


# ── Train mock data ────────────────────────────────────────────────────────────

TRAIN_ROUTES: dict[tuple[str, str], list[dict]] = {
    ("vijayawada", "varanasi"): [
        {
            "train_number": "12591",
            "train_name": "Gorakhpur SF Express",
            "class": "3A",
            "departure": "19:10",
            "arrival": "18:00",
            "duration_hours": 22.8,
            "price_per_person": 1345,
            "operator": "Indian Railways",
            "direct": True,
            "is_live_data": False,
        },
    ],
    ("delhi", "mumbai"): [
        {
            "train_number": "12951",
            "train_name": "Mumbai Rajdhani",
            "class": "3A",
            "departure": "16:25",
            "arrival": "07:55",
            "duration_hours": 15.5,
            "price_per_person": 2245,
            "operator": "Indian Railways",
            "direct": True,
            "is_live_data": False,
        },
    ],
}

_GENERIC_TRAIN: list[dict] = [
    {
        "train_number": "12345",
        "train_name": "Express Superfast",
        "class": "3A",
        "departure": "08:00",
        "arrival": "22:00",
        "duration_hours": 14.0,
        "price_per_person": 950,
        "operator": "Indian Railways",
        "direct": True,
        "is_live_data": False,
    },
]


def get_mock_trains(origin: str, destination: str, num_travelers: int = 1) -> list[dict]:
    key = (_normalize(origin), _normalize(destination))
    options = TRAIN_ROUTES.get(key, _GENERIC_TRAIN)
    return _attach_tiers_and_scale(options, "train", num_travelers)


# ── Bus mock data ─────────────────────────────────────────────────────────────

BUS_ROUTES: dict[tuple[str, str], list[dict]] = {
    # Hyderabad (MGBS) → Vijayawada (PNBS)
    ("mgbs (mahatma gandhi bus station)", "pandit nehru bus station (pnbs)"): [
        {"operator": "TSRTC Garuda Plus", "vehicle_type": "AC Sleeper", "departure": "22:00", "arrival": "04:30",
         "duration_hours": 6.5, "price_per_person": 850, "direct": True, "is_live_data": False},
        {"operator": "APSRTC Rajdhani", "vehicle_type": "Non-AC Sleeper", "departure": "20:00", "arrival": "03:00",
         "duration_hours": 7.0, "price_per_person": 550, "direct": True, "is_live_data": False},
        {"operator": "TSRTC Express", "vehicle_type": "Normal Seater", "departure": "06:30", "arrival": "13:00",
         "duration_hours": 6.5, "price_per_person": 380, "direct": True, "is_live_data": False},
    ],
    # Hyderabad (JBS) → Vijayawada (PNBS)
    ("jubilee bus station (jbs)", "pandit nehru bus station (pnbs)"): [
        {"operator": "TSRTC Garuda Plus", "vehicle_type": "AC Sleeper", "departure": "21:30", "arrival": "04:00",
         "duration_hours": 6.5, "price_per_person": 850, "direct": True, "is_live_data": False},
        {"operator": "APSRTC Rajdhani", "vehicle_type": "Non-AC Sleeper", "departure": "19:30", "arrival": "02:30",
         "duration_hours": 7.0, "price_per_person": 550, "direct": True, "is_live_data": False},
    ],
    # Chennai (CMBT) → Bangalore (Kempegowda Bus Station)
    ("cmbt (chennai mofussil bus terminus)", "kempegowda bus station (kbs)"): [
        {"operator": "KSRTC Airavat Club Class", "vehicle_type": "AC Sleeper", "departure": "22:00", "arrival": "06:30",
         "duration_hours": 8.5, "price_per_person": 1050, "direct": True, "is_live_data": False},
        {"operator": "TNSTC Express", "vehicle_type": "Non-AC Sleeper", "departure": "21:00", "arrival": "06:00",
         "duration_hours": 9.0, "price_per_person": 620, "direct": True, "is_live_data": False},
        {"operator": "SRS Travels", "vehicle_type": "AC Seater", "departure": "23:00", "arrival": "07:30",
         "duration_hours": 8.5, "price_per_person": 900, "direct": True, "is_live_data": False},
    ],
    # Vijayawada ↔ Guntur (legacy)
    ("vijayawada", "guntur"): [
        {"operator": "APSRTC", "vehicle_type": "AC Sleeper", "departure": "06:00", "arrival": "07:30",
         "duration_hours": 1.5, "price_per_person": 320, "direct": True, "is_live_data": False},
    ],
}

_GENERIC_BUS: list[dict] = [
    {
        "operator": "State Transport",
        "vehicle_type": "AC Sleeper",
        "departure": "09:00 AM",
        "arrival": "15:00 PM",
        "duration_hours": 6.0,
        "price_per_person": 650,
        "direct": True,
        "is_live_data": False,
        "note": "sparse rural route — 2 fixed daily departures only",
    },
]

_LOCAL_HOP: list[dict] = [
    {
        "operator": "Local Taxi / Cab",
        "vehicle_type": "Cab / Taxi",
        "departure": "On demand",
        "arrival": "~45 min",
        "duration_hours": 0.75,
        "price_per_person": 350,
        "direct": True,
        "is_live_data": False,
        "note": "on-demand local transport",
    },
]


def get_mock_buses(origin: str, destination: str, num_travelers: int = 1) -> list[dict]:
    key = (_normalize(origin), _normalize(destination))
    options = BUS_ROUTES.get(key, _GENERIC_BUS)
    return _attach_tiers_and_scale(options, "bus", num_travelers)


def get_mock_local_hop(origin: str, destination: str, num_travelers: int = 1) -> list[dict]:
    return _attach_tiers_and_scale(_LOCAL_HOP, "local_hop", num_travelers)


# ── Flight mock data ──────────────────────────────────────────────────────────

FLIGHT_ROUTES: dict[tuple[str, str], list[dict]] = {
    ("delhi", "mumbai"): [
        {
            "airline": "IndiGo",
            "flight_number": "6E-101",
            "departure": "06:00",
            "arrival": "08:10",
            "duration_hours": 2.2,
            "stops": 0,
            "stop_city": None,
            "price_per_person": 3500,
            "is_live_data": False,
        },
    ],
    ("visakhapatnam", "chennai"): [
        {
            "airline": "IndiGo",
            "flight_number": "6E-712",
            "departure": "09:15",
            "arrival": "10:45",
            "duration_hours": 1.5,
            "stops": 0,
            "stop_city": None,
            "price_per_person": 3800,
            "is_live_data": False,
        },
        {
            "airline": "Air India",
            "flight_number": "AI-441",
            "departure": "14:30",
            "arrival": "16:05",
            "duration_hours": 1.58,
            "stops": 0,
            "stop_city": None,
            "price_per_person": 4200,
            "is_live_data": False,
        },
    ],
    ("visakhapatnam airport (vtz)", "chennai international airport (maa)"): [
        {
            "airline": "IndiGo",
            "flight_number": "6E-712",
            "departure": "09:15",
            "arrival": "10:45",
            "duration_hours": 1.5,
            "stops": 0,
            "stop_city": None,
            "price_per_person": 3800,
            "is_live_data": False,
        },
    ],
    ("hyderabad", "vijayawada"): [
        {
            "airline": "IndiGo",
            "flight_number": "6E-7204",
            "departure": "07:20",
            "arrival": "08:25",
            "duration_hours": 1.08,
            "stops": 0,
            "stop_city": None,
            "price_per_person": 2900,
            "is_live_data": False,
        },
    ],
    ("rajiv gandhi international airport (hyd)", "vijayawada airport (vga)"): [
        {
            "airline": "IndiGo",
            "flight_number": "6E-7204",
            "departure": "07:20",
            "arrival": "08:25",
            "duration_hours": 1.08,
            "stops": 0,
            "stop_city": None,
            "price_per_person": 2900,
            "is_live_data": False,
        },
    ],
}


_GENERIC_FLIGHT: list[dict] = [
    {
        "airline": "Standard Air",
        "flight_number": "SA-101",
        "departure": "08:00",
        "arrival": "11:30",
        "duration_hours": 3.5,
        "stops": 0,
        "stop_city": None,
        "price_per_person": 4500,
        "is_live_data": False,
    },
]


def get_mock_flights(origin: str, destination: str, num_travelers: int = 1) -> list[dict]:
    key = (_normalize(origin), _normalize(destination))
    options = FLIGHT_ROUTES.get(key, _GENERIC_FLIGHT)
    result = []
    for opt in options:
        o = dict(opt)
        ppp = float(o.get("price_per_person", 0))
        o["price_per_person"] = ppp
        o["total_cost"] = ppp * num_travelers
        o["num_travelers"] = num_travelers
        o["selected_tier"] = "Economy"
        o["tier_options"] = [
            {"tier": "Economy", "price_per_person": ppp, "total_cost": ppp * num_travelers, "note": "Standard Economy Class"}
        ]
        if "is_live_data" not in o:
            o["is_live_data"] = False
        result.append(o)
    return result


# ── Hotel mock data ────────────────────────────────────────────────────────────

HOTEL_OPTIONS: dict[str, list[dict]] = {
    "varanasi": [
        {"name": "Brijrama Palace", "stars": 5, "price_per_night": 8500,
         "rating": 4.7, "amenities": ["WiFi", "Pool", "Ganga view", "Restaurant"]},
        {"name": "Hotel Surya", "stars": 3, "price_per_night": 2200,
         "rating": 4.1, "amenities": ["WiFi", "AC", "Restaurant"]},
    ],
}

_GENERIC_HOTELS: list[dict] = [
    {"name": "Grand Central Hotel", "stars": 4, "price_per_night": 3500,
     "rating": 4.2, "amenities": ["WiFi", "AC", "Restaurant"]},
    {"name": "City Express Hotel", "stars": 3, "price_per_night": 1800,
     "rating": 3.9, "amenities": ["WiFi", "AC"]},
    {"name": "Budget Inn & Residency", "stars": 2, "price_per_night": 950,
     "rating": 3.6, "amenities": ["WiFi", "Clean Bed"]},
]


def get_mock_hotels(destination: str, num_nights: int = 1, num_guests: int = 1) -> list[dict]:
    options = HOTEL_OPTIONS.get(_normalize(destination), _GENERIC_HOTELS)
    return [{**h, "total_cost": h["price_per_night"] * num_nights} for h in options]


# ── International Flight & Layover mock data (Phase 2B) ─────────────────────────

def get_mock_international_flights(origin: str, destination: str, num_travelers: int = 1) -> list[dict]:
    """
    Returns 2-4 realistic international flight ROUTE options with layover breakdowns.
    Identifies the nearest major international landing hub if destination city doesn't have one.
    """
    orig_clean = origin.title()
    dest_clean = destination.title()

    # Determine landing airport & city
    landing_city = "Chicago" if "michigan" in destination.lower() or "chicago" in destination.lower() else dest_clean
    landing_airport = f"{landing_city} O'Hare (ORD)" if landing_city == "Chicago" else f"{landing_city} Intl (INTL)"

    routes = [
        {
            "route_id": "opt_a",
            "summary": f"{orig_clean} → Abu Dhabi → {landing_city}",
            "airline": "Etihad Airways",
            "stops": 1,
            "layovers": [
                {"airport": "Abu Dhabi (AUH)", "duration": "3h 15m"}
            ],
            "legs_breakdown": [
                {"from_loc": f"{orig_clean} (HYD)", "to_loc": "Abu Dhabi (AUH)", "airline": "Etihad Airways", "flight_no": "EY 275", "duration": "4h 10m"},
                {"from_loc": "Abu Dhabi (AUH)", "to_loc": landing_airport, "airline": "Etihad Airways", "flight_no": "EY 151", "duration": "14h 35m"},
            ],
            "duration_hours": 22.0,
            "price_per_person": 65000.0,
            "total_cost": 65000.0 * num_travelers,
            "num_travelers": num_travelers,
            "landing_airport": landing_airport,
            "landing_city": landing_city,
            "selected_tier": "Economy",
            "is_live_data": False,
            "note": "Via Abu Dhabi — balanced duration & budget choice",
        },
        {
            "route_id": "opt_b",
            "summary": f"{orig_clean} → Frankfurt → {landing_city}",
            "airline": "Lufthansa",
            "stops": 1,
            "layovers": [
                {"airport": "Frankfurt (FRA)", "duration": "2h 30m"}
            ],
            "legs_breakdown": [
                {"from_loc": f"{orig_clean} (HYD)", "to_loc": "Frankfurt (FRA)", "airline": "Lufthansa", "flight_no": "LH 753", "duration": "8h 45m"},
                {"from_loc": "Frankfurt (FRA)", "to_loc": landing_airport, "airline": "Lufthansa", "flight_no": "LH 430", "duration": "8h 45m"},
            ],
            "duration_hours": 19.5,
            "price_per_person": 78000.0,
            "total_cost": 78000.0 * num_travelers,
            "num_travelers": num_travelers,
            "landing_airport": landing_airport,
            "landing_city": landing_city,
            "selected_tier": "Economy",
            "is_live_data": False,
            "note": "Via Frankfurt — fastest duration",
        },
        {
            "route_id": "opt_c",
            "summary": f"{orig_clean} → Dubai → {landing_city}",
            "airline": "Emirates",
            "stops": 1,
            "layovers": [
                {"airport": "Dubai (DXB)", "duration": "2h 45m"}
            ],
            "legs_breakdown": [
                {"from_loc": f"{orig_clean} (HYD)", "to_loc": "Dubai (DXB)", "airline": "Emirates", "flight_no": "EK 527", "duration": "4h 00m"},
                {"from_loc": "Dubai (DXB)", "to_loc": landing_airport, "airline": "Emirates", "flight_no": "EK 235", "duration": "14h 45m"},
            ],
            "duration_hours": 20.5,
            "price_per_person": 72000.0,
            "total_cost": 72000.0 * num_travelers,
            "num_travelers": num_travelers,
            "landing_airport": landing_airport,
            "landing_city": landing_city,
            "selected_tier": "Economy",
            "is_live_data": False,
            "note": "Via Dubai — premium carrier option",
        },
    ]
    return routes


# ── Last-Mile Ground / Domestic mock data (Phase 2B) ───────────────────────────

def get_mock_last_mile(landing_city: str, destination: str, num_travelers: int = 1, country: str = "United States") -> list[dict]:
    """
    Given international landing city and final destination, generates side-by-side
    domestic flight vs ground transport (rental car, Amtrak/train, intercity bus) with class tiers.
    """
    land_clean = landing_city.title()
    dest_clean = destination.title()

    if _normalize(landing_city) == _normalize(destination):
        # Same city — local airport transfer
        ppp = 450.0
        return [{
            "mode": "cab",
            "from_location": f"{land_clean} Airport",
            "to_location": f"{dest_clean} City Center",
            "operator": "Airport Taxi / RideShare",
            "departure": "On demand",
            "arrival": "~30 min",
            "duration_hours": 0.5,
            "price_per_person": ppp,
            "total_cost": ppp * num_travelers,
            "selected_tier": "Taxi/Cab",
            "tier_options": [
                {"tier": "Shared Shuttle", "price_per_person": round(ppp * 0.4), "total_cost": round(ppp * 0.4) * num_travelers, "note": "Shared airport shuttle"},
                {"tier": "Taxi/Cab", "price_per_person": ppp, "total_cost": ppp * num_travelers, "note": "Private cab door-to-door"},
            ],
            "is_live_data": False,
            "segment_type": "local_hop",
        }]

    # Distinct landing city & final destination (e.g. Chicago -> Michigan)
    dist_km = 380.0
    flight_price = 8500.0
    rental_price = 4500.0
    bus_price = 2800.0

    return [
        {
            "mode": "flight",
            "from_location": f"{land_clean} (ORD)",
            "to_location": f"{dest_clean} (DTW)",
            "operator": "United Express / Delta Connection",
            "departure": "14:30",
            "arrival": "16:10",
            "duration_hours": 1.6,
            "price_per_person": flight_price,
            "total_cost": flight_price * num_travelers,
            "selected_tier": "Economy",
            "tier_options": [
                {"tier": "Economy", "price_per_person": flight_price, "total_cost": flight_price * num_travelers, "note": "Standard connecting flight"}
            ],
            "is_live_data": False,
            "segment_type": "domestic_flight",
            "estimated_distance_km": dist_km,
        },
        {
            "mode": "cab",  # rental car / drive
            "from_location": land_clean,
            "to_location": dest_clean,
            "operator": "Hertz / Enterprise Rental Car",
            "departure": "Flexible (Pick up at airport)",
            "arrival": "~4 hours drive",
            "duration_hours": 4.0,
            "price_per_person": rental_price,
            "total_cost": rental_price * num_travelers,
            "selected_tier": "Standard Car",
            "tier_options": [
                {"tier": "Economy Car", "price_per_person": round(rental_price * 0.65), "total_cost": round(rental_price * 0.65) * num_travelers, "note": "Compact car rental"},
                {"tier": "Standard Car", "price_per_person": rental_price, "total_cost": rental_price * num_travelers, "note": "Midsize sedan / SUV"},
            ],
            "is_live_data": False,
            "segment_type": "ground_transport",
            "estimated_distance_km": dist_km,
        },
        {
            "mode": "bus",
            "from_location": land_clean,
            "to_location": dest_clean,
            "operator": "Amtrak / Greyhound Bus",
            "departure": "12:00",
            "arrival": "16:30",
            "duration_hours": 4.5,
            "price_per_person": bus_price,
            "total_cost": bus_price * num_travelers,
            "selected_tier": "Standard Seater",
            "tier_options": [
                {"tier": "Standard Seater", "price_per_person": bus_price, "total_cost": bus_price * num_travelers, "note": "Standard intercity bus / train seat"},
                {"tier": "AC / Business", "price_per_person": round(bus_price * 1.5), "total_cost": round(bus_price * 1.5) * num_travelers, "note": "Business class seat with WiFi & AC"},
            ],
            "is_live_data": False,
            "segment_type": "ground_transport",
            "estimated_distance_km": dist_km,
        },
    ]

