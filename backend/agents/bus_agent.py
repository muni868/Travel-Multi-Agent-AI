"""
agents/bus_agent.py — Bus Agent.

ROLE: Given a city pair (hub or first/last-mile leg), date, and num_travelers,
returns 2–3 bus/local transport options. Tries browser_fetch first; falls back
to mock data. Returns [] for no-direct-route (same contract as Train Agent).
"""

import asyncio
import logging

from agents.trip_state import TripState
from services import browser_fetch, mock_data

logger = logging.getLogger(__name__)


async def bus_agent_node(state: TripState) -> dict:
    """LangGraph node: fetch bus options for the main hub-to-hub leg."""
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    origin = state.get("hub_origin") or state.get("origin") or ""
    destination = state.get("hub_destination") or state.get("destination") or ""
    date = state.get("start_date") or ""
    num_travelers = state.get("num_travelers") or 1
    region_code = state.get("region") or "IN"

    # ── Hard safeguard: reject cross-country bus requests immediately ──────────
    if state.get("is_international"):
        logger.error(
            f"[Bus Agent] BLOCKED cross-country bus request: {origin} → {destination}. "
            f"origin_country={state.get('origin_country')} dest_country={state.get('destination_country')}. "
            f"This should NEVER happen — international trips must route via International Flight Agent."
        )
        await _broadcast(ws, trip_id, "skipped",
                         f"Bus Agent skipped — international trip ({origin} → {destination}) cannot use bus.")
        return {"bus_options": []}

    await _broadcast(ws, trip_id, "fetching",
                     f"Checking live bus availability: {origin} → {destination}…")

    try:
        options = await asyncio.wait_for(
            _fetch_buses(origin, destination, date, num_travelers, region_code),
            timeout=10.0,
        )
    except asyncio.TimeoutError:
        logger.warning(f"[Bus Agent] Live fetch timed out after 10s for {origin} → {destination}.")
        options = None
    except Exception as exc:
        logger.warning(f"[Bus Agent] Live fetch error for {origin} → {destination}: {exc}.")
        options = None

    if options is None:
        logger.warning("[Bus Agent] Live fetch failed, using mock data.")
        await _broadcast(ws, trip_id, "fallback",
                         f"Using cached bus data for {origin} → {destination}.")
        options = mock_data.get_mock_buses(origin, destination, num_travelers)
    else:
        await _broadcast(ws, trip_id, "complete",
                         f"Found {len(options)} bus option(s): {origin} → {destination}.")

    if not options:
        await _broadcast(ws, trip_id, "no_route",
                         f"No direct bus found: {origin} → {destination}.")

    return {"bus_options": options}


async def fetch_buses_for_leg(
    origin: str,
    destination: str,
    date: str,
    num_travelers: int,
    region_code: str = "IN",
    local_hop: bool = False,
) -> list[dict]:
    """Utility for Route Planner to query buses for a specific leg."""
    if local_hop:
        return mock_data.get_mock_local_hop(origin, destination, num_travelers)

    try:
        options = await asyncio.wait_for(
            _fetch_buses(origin, destination, date, num_travelers, region_code),
            timeout=10.0,
        )
    except asyncio.TimeoutError:
        logger.warning(f"[Bus Agent] Live fetch timed out after 10s for {origin} → {destination}.")
        options = None
    except Exception as exc:
        logger.warning(f"[Bus Agent] Live fetch error for {origin} → {destination}: {exc}.")
        options = None
    if options is None:
        options = mock_data.get_mock_buses(origin, destination, num_travelers)
    return options or []


async def _fetch_buses(
    origin: str, destination: str, date: str, num_travelers: int, region_code: str = "IN"
) -> list[dict] | None:
    return await browser_fetch.fetch_buses(origin, destination, date, num_travelers, region_code)


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Bus Agent",
            "status": status,
            "summary": summary,
        })
