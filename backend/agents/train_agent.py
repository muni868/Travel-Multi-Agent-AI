"""
agents/train_agent.py — Train Agent.

ROLE: Given hub_origin, hub_destination, date, and num_travelers, returns 2–3
train options. First tries browser_fetch; falls back to mock data if fetch
fails. Must return an empty list (not an error) when no direct route exists,
so the Route Planner Agent can trigger its fallback logic.
"""

import asyncio
import logging

from agents.trip_state import TripState
from services import browser_fetch, mock_data

logger = logging.getLogger(__name__)


async def train_agent_node(state: TripState) -> dict:
    """LangGraph node: fetch train options for the main hub-to-hub leg."""
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    origin = state.get("hub_origin") or state.get("origin") or ""
    destination = state.get("hub_destination") or state.get("destination") or ""
    date = state.get("start_date") or ""
    num_travelers = state.get("num_travelers") or 1
    region_code = state.get("region") or "IN"

    # ── Hard safeguard: reject cross-country train requests immediately ────────
    if state.get("is_international"):
        logger.error(
            f"[Train Agent] BLOCKED cross-country train request: {origin} → {destination}. "
            f"origin_country={state.get('origin_country')} dest_country={state.get('destination_country')}. "
            f"This should NEVER happen — international trips must route via International Flight Agent."
        )
        await _broadcast(ws, trip_id, "skipped",
                         f"Train Agent skipped — international trip ({origin} → {destination}) cannot use rail.")
        return {"train_options": [], "errors": _append_errors(state, [])}

    await _broadcast(ws, trip_id, "fetching",
                     f"Checking live train availability: {origin} → {destination}…")

    try:
        options = await asyncio.wait_for(
            _fetch_trains(origin, destination, date, num_travelers, region_code),
            timeout=10.0,
        )
    except asyncio.TimeoutError:
        logger.warning(f"[Train Agent] Live fetch timed out after 10s for {origin} → {destination}.")
        options = None
    except Exception as exc:
        logger.warning(f"[Train Agent] Live fetch error for {origin} → {destination}: {exc}.")
        options = None

    if options is None:
        logger.warning("[Train Agent] Live fetch failed, using mock data.")
        await _broadcast(ws, trip_id, "fallback",
                         f"Using cached train data for {origin} → {destination}.")
        options = mock_data.get_mock_trains(origin, destination, num_travelers)
    else:
        await _broadcast(ws, trip_id, "complete",
                         f"Found {len(options)} train option(s): {origin} → {destination}.")

    if not options:
        await _broadcast(ws, trip_id, "no_route",
                         f"No direct train found: {origin} → {destination}.")

    logger.info(f"[Train Agent] {len(options)} option(s) returned.")
    return {"train_options": options, "errors": _append_errors(state, [])}


async def fetch_trains_for_leg(
    origin: str,
    destination: str,
    date: str,
    num_travelers: int,
    region_code: str = "IN",
) -> list[dict]:
    """Utility called directly by the Route Planner Agent."""
    try:
        options = await asyncio.wait_for(
            _fetch_trains(origin, destination, date, num_travelers, region_code),
            timeout=10.0,
        )
    except asyncio.TimeoutError:
        logger.warning(f"[Train Agent] Live fetch timed out after 10s for {origin} → {destination}.")
        options = None
    except Exception as exc:
        logger.warning(f"[Train Agent] Live fetch error for {origin} → {destination}: {exc}.")
        options = None
    if options is None:
        options = mock_data.get_mock_trains(origin, destination, num_travelers)
    return options or []


async def _fetch_trains(
    origin: str, destination: str, date: str, num_travelers: int, region_code: str = "IN"
) -> list[dict] | None:
    return await browser_fetch.fetch_trains(origin, destination, date, num_travelers, region_code)


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Train Agent",
            "status": status,
            "summary": summary,
        })


def _append_errors(state: TripState, new_errors: list[str]) -> list[str]:
    existing = state.get("errors") or []
    return existing + new_errors
