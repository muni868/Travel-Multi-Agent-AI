"""
agents/flight_agent.py — Flight Agent.

ROLE: Given hub_origin, hub_destination, date, and num_travelers, returns 2–3
flight options with airline, price, departure/arrival time. Tries browser_fetch
first with a 15-second hard timeout safety guard; falls back gracefully to mock data.
"""

import asyncio
import logging

from agents.trip_state import TripState
from services import browser_fetch, mock_data

logger = logging.getLogger(__name__)


async def flight_agent_node(state: TripState) -> dict:
    """LangGraph node: fetch flight options for the main hub-to-hub leg."""
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    origin = state.get("hub_origin") or state.get("origin") or ""
    destination = state.get("hub_destination") or state.get("destination") or ""
    date = state.get("start_date") or ""
    num_travelers = state.get("num_travelers") or 1
    region_code = state.get("region") or "IN"

    pref = state.get("transport_preference") or "any"
    if pref in ("train", "bus"):
        await _broadcast(ws, trip_id, "complete",
                         f"Skipping flight search (preference: {pref}).")
        return {"flight_options": []}

    await _broadcast(ws, trip_id, "fetching",
                     f"Searching flights: {origin} → {destination}…")

    logger.info(f"[Flight Agent] Searching flights for leg: {origin} → {destination} (date: {date}, region: {region_code})")

    try:
        # Hard 15-second timeout safeguard around the live fetch call
        options = await asyncio.wait_for(
            _fetch_flights(origin, destination, date, num_travelers, region_code),
            timeout=15.0
        )
    except asyncio.TimeoutError:
        logger.warning(f"[Flight Agent] Live fetch timed out after 15s for {origin} → {destination}. Falling back to mock data.")
        options = None
    except Exception as exc:
        logger.warning(f"[Flight Agent] Live fetch error for {origin} → {destination}: {exc}. Falling back to mock data.")
        options = None

    if not options:
        logger.warning(f"[Flight Agent] Fallback triggered: using mock flight data for {origin} → {destination}.")
        await _broadcast(ws, trip_id, "fallback",
                         f"Using estimated flight data for {origin} → {destination}.")
        options = mock_data.get_mock_flights(origin, destination, num_travelers)
    else:
        logger.info(f"[Flight Agent] Live fetch returned {len(options)} flight option(s).")
        await _broadcast(ws, trip_id, "complete",
                         f"Found {len(options)} flight option(s): {origin} → {destination}.")

    return {"flight_options": options or []}


async def _fetch_flights(
    origin: str, destination: str, date: str, num_travelers: int, region_code: str = "IN"
) -> list[dict] | None:
    return await browser_fetch.fetch_flights(origin, destination, date, num_travelers, region_code)


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Flight Agent",
            "status": status,
            "summary": summary,
        })
