"""
agents/hotel_agent.py — Hotel Agent.

ROLE: Given destination, dates, budget, and group size, return 2–3 hotel
options. Mock-first for v1; same drop-in-replacement structure as transport
agents.

SWAP-IN POINT: Replace _fetch_hotels() with Booking.com/MakeMyTrip hotel API.
"""

import logging

from agents.trip_state import TripState
from services.mock_data import get_mock_hotels

logger = logging.getLogger(__name__)


async def hotel_agent_node(state: TripState) -> dict:
    """LangGraph node: fetch hotel options for the destination."""
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    destination = state.get("destination") or ""
    duration = state.get("duration_days") or 1
    num_travelers = state.get("num_travelers") or 1
    budget = state.get("budget_total") or 10000

    await _broadcast(ws, trip_id, "fetching",
                     f"Finding hotels in {destination} for {duration} night(s)…")

    options = await _fetch_hotels(destination, duration, num_travelers)

    if not options:
        await _broadcast(ws, trip_id, "fallback",
                         f"Using estimated hotel data for {destination}.")
        options = get_mock_hotels(destination, duration, num_travelers)

    # Filter options within budget (hotel budget ≈ 40% of total budget as heuristic)
    hotel_budget = budget * 0.4
    within_budget = [h for h in options if h.get("total_cost", 0) <= hotel_budget]
    display_options = within_budget or options  # show all if none fit budget

    # Recommend the best-rated within-budget option
    selected = max(display_options, key=lambda h: h.get("rating", 0)) if display_options else None

    await _broadcast(ws, trip_id, "complete",
                     f"Found {len(display_options)} hotel option(s) in {destination}.")

    return {
        "hotel_options": options,
        "selected_hotel": selected,
    }


async def _fetch_hotels(destination: str, num_nights: int, num_guests: int) -> list[dict]:
    """
    SWAP-IN POINT: replace this with a real hotel API call (Booking.com, etc.)
    For now, returns mock data directly (no browser automation for hotels in v1).
    """
    return get_mock_hotels(destination, num_nights, num_guests)


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Hotel Agent",
            "status": status,
            "summary": summary,
        })
