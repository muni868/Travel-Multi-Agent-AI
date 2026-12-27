"""
agents/international_flight_agent.py — International Flight Agent.

ROLE: Given origin, destination, and dates, searches for 2–4 international flight
ROUTE options with layovers (e.g. Hyderabad → Abu Dhabi → Chicago).

SAFEGUARDS (CRITICAL):
  • Wrapped in asyncio.wait_for(timeout=15.0)
  • Uses wait_until="domcontentloaded" for browser_fetch to prevent networkidle hangs
  • Immediately falls back to mock layover route options on timeout or failure
  • Broadcasts "fallback" status: "Using estimated flight data"
"""

import asyncio
import logging
from typing import Any

from agents.trip_state import TripState
from services.browser_fetch import fetch_flights
from services.mock_data import get_mock_international_flights
from services.region_config import get_target_sites

logger = logging.getLogger(__name__)


async def international_flight_agent_node(state: TripState) -> dict:
    """
    LangGraph node: searches for international flight routes with layovers.
    """
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    origin = state.get("origin") or "New Delhi"
    destination = state.get("destination") or "London"
    start_date = state.get("start_date") or ""
    num_travelers = state.get("num_travelers") or 1
    region_code = state.get("region") or "GLOBAL"

    await _broadcast(ws, trip_id, "starting", f"Searching international flight routes: {origin} → {destination}…")

    routes = []
    is_live = False

    targets = get_target_sites(region_code, "flight") or get_target_sites("GLOBAL", "flight")
    target = targets[0] if targets else None

    if target and target.get("search_url_template"):
        url = target["search_url_template"].format(
            origin=origin.lower().replace(" ", "+"),
            destination=destination.lower().replace(" ", "+"),
            date=start_date,
        )
        await _broadcast(ws, trip_id, "fetching", f"Fetching live routes from {target['domain']}…")

    try:
        # 15s hard timeout safeguard — calls fetch_flights with GLOBAL region
        live_results = await asyncio.wait_for(
            fetch_flights(
                origin=origin,
                destination=destination,
                date=start_date,
                num_travelers=num_travelers,
                region_code="GLOBAL",
            ),
            timeout=15.0,
        )
        if live_results:
            logger.info("[International Flight Agent] Live results retrieved from aggregator")
            routes = live_results
            is_live = True
    except asyncio.TimeoutError:
        logger.warning("[International Flight Agent] Timeout fetching from aggregator")
    except Exception as exc:
        logger.warning(f"[International Flight Agent] Live fetch failed: {exc}")

    # Fallback to realistic layover routes if live fetch didn't produce options
    if not routes:
        logger.info(f"[International Flight Agent] Fallback triggered: using layover mock route options for {origin} → {destination}")
        await _broadcast(ws, trip_id, "fallback", f"Using estimated international flight routes for {origin} → {destination}")
        routes = get_mock_international_flights(origin, destination, num_travelers)

    best = routes[0] if routes else {}
    landing_city = best.get("landing_city") or destination
    landing_airport = best.get("landing_airport") or f"{landing_city} Intl"

    await _broadcast(
        ws,
        trip_id,
        "complete",
        f"Found {len(routes)} international route(s) (e.g. {best.get('summary')}, {best.get('duration_hours')}h, ₹{best.get('price_per_person', 0):,.0f})",
    )

    return {
        "international_flight_options": routes,
        "landing_city": landing_city,
        "landing_airport": landing_airport,
    }


async def _broadcast(ws: Any, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "International Flight Agent",
            "status": status,
            "summary": summary,
        })
