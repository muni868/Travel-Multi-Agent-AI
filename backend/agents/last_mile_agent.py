"""
agents/last_mile_agent.py — Last-Mile Ground / Domestic Transport Agent.

ROLE: Given the international landing airport/city (e.g. Chicago) and the true
final destination (e.g. Michigan), determines the best way to cover the remaining distance.
Presents side-by-side domestic flight vs ground transport options (rental car, intercity bus, train/Amtrak)
with class tiers.
"""

import asyncio
import logging
from typing import Any

from agents.trip_state import TripState
from services.browser_fetch import fetch_flights
from services.mock_data import get_mock_last_mile
from services.region_config import get_target_sites

logger = logging.getLogger(__name__)


async def last_mile_agent_node(state: TripState) -> dict:
    """
    LangGraph node: finds domestic flight and ground transport (rental car, train, bus)
    options from landing city to final destination.
    """
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    landing_city = state.get("landing_city") or state.get("destination") or "Chicago"
    destination = state.get("destination") or "Michigan"
    num_travelers = state.get("num_travelers") or 1
    country = state.get("destination_country") or "United States"

    await _broadcast(ws, trip_id, "starting", f"Evaluating last-mile connection: {landing_city} → {destination}…")

    options = []
    is_same = (landing_city.lower().strip() == destination.lower().strip())

    if not is_same:
        # Check domestic flights via browser_fetch with 15s timeout safeguard
        targets = get_target_sites(state.get("region"), "flight")
        target = targets[0] if targets else None

        if target and target.get("search_url_template"):
            url = target["search_url_template"].format(
                origin=landing_city.lower().replace(" ", "+"),
                destination=destination.lower().replace(" ", "+"),
                date=state.get("start_date") or "",
            )
            await _broadcast(ws, trip_id, "fetching", f"Checking domestic flight alternatives: {landing_city} → {destination}…")
            try:
                live_flights = await asyncio.wait_for(
                    fetch_flights(
                        origin=landing_city,
                        destination=destination,
                        date=state.get("start_date") or "",
                        num_travelers=num_travelers,
                        region_code=state.get("region") or "US",
                    ),
                    timeout=15.0,
                )
                if live_flights:
                    options.extend(live_flights)
            except Exception as exc:
                logger.warning(f"[Last-Mile Agent] Live fetch failed: {exc}")

    # Fallback to realistic mock options for last-mile transport
    if not options:
        logger.info(f"[Last-Mile Agent] Using last-mile transport options for {landing_city} → {destination}")
        await _broadcast(ws, trip_id, "fallback", f"Comparing last-mile options (flight vs rental car / Amtrak / bus) for {landing_city} → {destination}")
        options = get_mock_last_mile(landing_city, destination, num_travelers, country)

    best = options[0] if options else {}
    summary = f"Generated {len(options)} last-mile option(s) (e.g. {best.get('mode')} via {best.get('operator')}, ₹{best.get('price_per_person', 0):,.0f})"
    await _broadcast(ws, trip_id, "complete", summary)

    return {
        "last_mile_options": options,
    }


async def _broadcast(ws: Any, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Last-Mile Agent",
            "status": status,
            "summary": summary,
        })
