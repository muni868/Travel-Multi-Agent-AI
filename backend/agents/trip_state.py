"""
agents/trip_state.py — Shared LangGraph state TypedDict.

Every agent node reads from and writes to this state object.
TypedDict is used (not dataclass) because LangGraph requires dict-like state.
"""

from typing import Any, TypedDict


class JourneyLeg(TypedDict, total=False):
    """Represents a single leg of the multi-leg journey."""
    leg_number: int
    mode: str           # "train" | "bus" | "flight" | "auto" | "cab" | "taxi"
    from_location: str
    to_location: str
    operator: str | None        # train name/airline/bus operator
    train_number: str | None    # for trains
    departure: str | None       # "HH:MM" or fixed timings e.g. "9:00 AM or 6:00 PM"
    arrival: str | None
    duration_hours: float | None
    estimated_distance_km: float | None # approximate distance in km
    estimated_cost: float       # per traveler
    total_cost: float           # estimated_cost × num_travelers
    selected_tier: str | None   # e.g. "3rd AC", "Sleeper", "General", "AC Sleeper", "Cab"
    tier_options: list[dict] | None  # list of available tier objects [{tier, price_per_person, total_cost, note}]
    is_live_data: bool          # True if fetched live, False if mock/estimated
    is_fallback: bool           # True if this leg exists due to re-routing
    fallback_reason: str | None # e.g. "No direct train to Varanasi, routing via Kashi"
    options: list[dict]         # 2–3 alternative options shown to user
    segment_type: str | None    # "international_flight" | "domestic_flight" | "ground_transport" | "local_hop"
    layovers: list[dict] | None # e.g. [{"airport": "Abu Dhabi (AUH)", "duration": "3h 15m"}]
    stops_count: int | None     # number of layovers / stops
    route_summary: str | None   # e.g. "Hyderabad → Abu Dhabi → Chicago"
    alternative_routes: list[dict] | None  # alternative international flight routes


class TripState(TypedDict, total=False):
    """
    The shared state passed through every LangGraph node.
    """
    # ── Input ─────────────────────────────────────────────────────────────────
    trip_id: str
    request_text: str
    transport_preference: str | None   # "flight" | "train" | "bus" | "any"
    user_home_city: str | None

    # ── Parsed parameters (from Parser agent) ─────────────────────────────────
    origin: str | None
    destination: str | None
    start_date: str | None             # YYYY-MM-DD
    duration_days: int | None
    duration_was_inferred: bool | None  # True when LLM inferred duration (user didn't specify)
    num_travelers: int | None
    budget_total: float | None          # None when user didn't state a budget
    budget_was_specified: bool | None   # False when budget_total is None
    is_round_trip: bool | None          # True when user implies return to origin
    is_international: bool | None       # True when origin & destination are in different countries
    origin_country: str | None          # e.g. "India"
    destination_country: str | None     # e.g. "United States"
    interests: list[str] | None        # ["history", "food", "temples", ...]
    region: str | None                 # e.g. "IN", "EU", "US", "GLOBAL"
    country: str | None                # e.g. "India", "Japan", "France"

    # ── Route Planner outputs ──────────────────────────────────────────────────
    hub_origin: str | None             # nearest major transport hub to origin
    hub_destination: str | None        # nearest major transport hub to destination
    landing_city: str | None           # international landing city (e.g. "Chicago")
    landing_airport: str | None        # international landing airport (e.g. "Chicago O'Hare (ORD)")
    journey_legs: list[JourneyLeg] | None    # ordered list of all legs

    # ── Transport agent outputs ────────────────────────────────────────────────
    flight_options: list[dict] | None
    train_options: list[dict] | None
    bus_options: list[dict] | None
    international_flight_options: list[dict] | None
    last_mile_options: list[dict] | None
    recommended_transport: dict | None  # chosen combination from Comparison node

    # ── Hotel agent outputs ────────────────────────────────────────────────────
    hotel_options: list[dict] | None
    selected_hotel: dict | None

    # ── Local experience outputs ───────────────────────────────────────────────
    activities: list[dict] | None      # [{name, day, category, duration, cost}, ...]

    # ── Budget optimizer outputs ───────────────────────────────────────────────
    total_estimated_cost: float | None
    budget_shortfall: float | None     # positive = over budget
    budget_warnings: list[str] | None
    potential_savings: float | None    # how much could be saved by switching all tiers to cheapest

    # ── Final itinerary ───────────────────────────────────────────────────────
    itinerary: dict | None             # structured JSON output

    # ── Runtime / error tracking ──────────────────────────────────────────────
    errors: list[str] | None           # non-fatal errors logged during pipeline
    ws_manager: Any | None             # ConnectionManager (injected, not serialized)
    db: Any | None                     # AsyncSession (injected, not serialized)
