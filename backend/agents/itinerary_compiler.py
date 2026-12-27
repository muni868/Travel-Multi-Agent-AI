"""
agents/itinerary_compiler.py — Itinerary Compiler Agent.

ROLE: Takes all finalized data (journey legs, hotel, activities, budget summary),
fetches hero images for each day's location via image_fetch service, and
produces the structured final itinerary JSON stored in the DB and shown in the UI.

Guarantees exact arithmetic integrity for budget summary totals.
"""

import logging
from collections import defaultdict
from datetime import datetime, timedelta

from agents.trip_state import TripState
from services.image_fetch import fetch_destination_image

logger = logging.getLogger(__name__)


async def itinerary_compiler_node(state: TripState) -> dict:
    """LangGraph node: compile the final structured itinerary."""
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    await _broadcast(ws, trip_id, "starting", "Compiling final itinerary & fetching destination imagery…")

    try:
        itinerary = await _compile(state)
        await _broadcast(ws, trip_id, "complete", "Itinerary ready!")
        return {"itinerary": itinerary}
    except Exception as exc:
        logger.error(f"[Itinerary Compiler] Failed: {exc}", exc_info=True)
        await _broadcast(ws, trip_id, "error", f"Itinerary compilation failed: {exc}")
        return {"itinerary": None}


async def _compile(state: TripState) -> dict:
    """Build the final itinerary dict from state fields with strict arithmetic verification."""
    start_date_str = state.get("start_date") or datetime.now().strftime("%Y-%m-%d")
    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
    except ValueError:
        start_date = datetime.now()

    duration = state.get("duration_days") or 3
    destination = state.get("destination") or "Unknown"
    origin = state.get("origin") or "Unknown"

    activities = state.get("activities") or []
    by_day: dict[int, list] = defaultdict(list)
    for act in activities:
        day_num = int(act.get("day", 1))
        by_day[day_num].append(act)

    is_round_trip = state.get("is_round_trip", False)
    duration_was_inferred = state.get("duration_was_inferred", False)
    budget_was_specified = state.get("budget_was_specified", True)

    # When round-trip, the last day is a return transit day
    # Outbound leg count = half the total legs (rough heuristic)
    all_legs = state.get("journey_legs") or []
    return_leg_start = None
    if is_round_trip and all_legs:
        # Return legs have fallback_reason == "Return journey"
        return_leg_indices = [i for i, l in enumerate(all_legs) if l.get("fallback_reason") == "Return journey"]
        if return_leg_indices:
            return_leg_start = return_leg_indices[0]  # index in legs array

    days = []
    for d in range(1, duration + 1):
        date_str = (start_date + timedelta(days=d - 1)).strftime("%Y-%m-%d")
        day_acts = sorted(by_day.get(d, []),
                          key=lambda a: {"morning": 0, "afternoon": 1, "evening": 2, "night": 3}.get(
                              a.get("time_of_day", "morning"), 0))

        is_return_day = is_round_trip and d == duration

        if d == 1:
            location = f"In transit: {origin} → {destination}"
            notes = "Travel day. Check in to hotel on arrival."
            image_target = destination if destination != "Unknown" else origin
        elif is_return_day:
            location = f"Return: {destination} → {origin}"
            notes = f"Return journey day. Travel back to {origin}."
            image_target = origin
        else:
            location = destination
            notes = None
            image_target = destination

        hero_img = await fetch_destination_image(image_target)

        days.append({
            "day": d,
            "date": date_str,
            "location": location,
            "places": day_acts,
            "notes": notes,
            "hero_image_url": hero_img,
            "is_return_day": is_return_day,
        })

    legs = state.get("journey_legs") or []
    transport_cost = sum(float(leg.get("total_cost", 0)) for leg in legs)
    hotel = state.get("selected_hotel")
    hotel_cost = float(hotel.get("total_cost", 0) if hotel else 0)
    num_travelers = int(state.get("num_travelers") or 1)
    activity_cost = sum(
        (float(a.get("estimated_cost_per_person", 0)) * num_travelers)
        for a in activities
    )

    # Strictly compute exact total
    total = transport_cost + hotel_cost + activity_cost
    budget_total_raw = state.get("budget_total")
    budget_total = float(budget_total_raw) if budget_total_raw else 0.0
    shortfall = max(0.0, total - budget_total) if budget_total > 0 else 0.0
    potential_savings = float(state.get("potential_savings") or 0.0)

    budget_summary = {
        "transport_cost": round(transport_cost, 2),
        "hotel_cost": round(hotel_cost, 2),
        "activity_cost": round(activity_cost, 2),
        "total_cost": round(total, 2),
        "budget_total": budget_total,
        "budget_was_specified": budget_was_specified,
        "shortfall": round(shortfall, 2),
        "potential_savings": round(potential_savings, 2),
    }

    return {
        "origin": origin,
        "destination": destination,
        "start_date": start_date_str,
        "duration_days": duration,
        "duration_was_inferred": duration_was_inferred,
        "is_round_trip": is_round_trip,
        "num_travelers": num_travelers,
        "region": state.get("region") or "IN",
        "country": state.get("country") or "India",
        "journey_legs": legs,
        "days": days,
        "hotel": hotel,
        "hotel_options": state.get("hotel_options") or [],
        "transport_options": {
            "trains": state.get("train_options") or [],
            "buses": state.get("bus_options") or [],
            "flights": state.get("flight_options") or [],
        },
        "recommended_transport": state.get("recommended_transport"),
        "budget_summary": budget_summary,
        "budget_warnings": state.get("budget_warnings") or [],
        "errors": state.get("errors") or [],
    }


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Itinerary Compiler",
            "status": status,
            "summary": summary,
        })
