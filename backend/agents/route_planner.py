"""
agents/route_planner.py — Route Planner Agent (THE core differentiator).

ROLE: Handles multi-leg journeys, remote village hub resolution, multi-candidate
hub evaluation, and fallback routing.

ALGORITHM (Phase 2A):
  a. Multi-candidate Hub Resolution: LLM returns a ranked list of 2–3 candidate hubs
     for origin and destination (with estimated distances).
  b. Try candidate hubs in ranked order for valid transport connectivity.
  c. If origin != hub_origin → add first-mile leg (auto/bus) with distance_km.
  d. Query Train & Bus Agents for hub_origin → hub_destination using date.
  e. If direct route unavailable:
     - Ask LLM for intermediate hub that connects hub_origin & hub_destination.
     - Re-query transport agents.
  f. If 3 hub attempts fail: return a clear unreached-hub warning leg to user.
  g. Calculate estimated_distance_km for all legs.
"""

import json
import logging
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from agents.llm_client import get_llm
from agents.trip_state import TripState, JourneyLeg
from agents.train_agent import fetch_trains_for_leg
from agents.bus_agent import fetch_buses_for_leg
from services.mock_data import get_mock_local_hop

logger = logging.getLogger(__name__)


# ── System prompts ─────────────────────────────────────────────────────────────

_TRAIN_HUB_RESOLUTION_PROMPT = """You are a global geography and railway routing expert.
Given a city, town, or remote village name, return a ranked list of 2 to 3 candidate RAILWAY STATIONS or JUNCTIONS nearby.

Rules:
- Return railway stations and junctions ONLY — not airports, not bus stands.
- Ranked by proximity, connectivity likelihood, and station size.
- Include estimated distance in km from the place to each candidate hub.
- Return ONLY a JSON object:
{{
  "is_same": true/false,
  "candidates": [
    {{"hub": "Name of Railway Station 1", "distance_km": number}},
    {{"hub": "Name of Railway Station 2", "distance_km": number}}
  ]
}}
- is_same = true if the input place IS already a major railway station itself.

Examples:
  Input: "Hyderabad" → {{"is_same": true, "candidates": [{{"hub": "Secunderabad Junction", "distance_km": 0}}, {{"hub": "Hyderabad Deccan (Nampally)", "distance_km": 4}}]}}
  Input: "Vijayawada" → {{"is_same": true, "candidates": [{{"hub": "Vijayawada Junction", "distance_km": 0}}]}}
  Input: "village near Bhadrachalam" → {{"is_same": false, "candidates": [{{"hub": "Bhadrachalam Road (Kothagudem)", "distance_km": 25}}, {{"hub": "Khammam Junction", "distance_km": 75}}]}}
  Input: "Bangalore" → {{"is_same": true, "candidates": [{{"hub": "KSR Bangalore City Junction", "distance_km": 0}}, {{"hub": "Yesvantpur Junction", "distance_km": 6}}]}}
  Input: "Chennai" → {{"is_same": true, "candidates": [{{"hub": "Chennai Central", "distance_km": 0}}, {{"hub": "Chennai Egmore", "distance_km": 1}}]}}"""

_BUS_HUB_RESOLUTION_PROMPT = """You are a global geography and road-transport routing expert.
Given a city, town, or remote village name, return a ranked list of 2 to 3 candidate BUS STANDS, BUS TERMINALS, or ISBT/APSRTC/TSRTC/KSRTC terminals nearby.

Rules:
- Return bus terminals and bus stands ONLY — NOT railway junctions, NOT airports.
- Use the official local bus terminal name used by the state road transport corporation.
- Ranked by proximity, connectivity likelihood, and terminal size.
- Include estimated distance in km from the place to each candidate terminal.
- Return ONLY a JSON object:
{{
  "is_same": true/false,
  "candidates": [
    {{"hub": "Name of Bus Terminal 1", "distance_km": number}},
    {{"hub": "Name of Bus Terminal 2", "distance_km": number}}
  ]
}}
- is_same = true if the input place IS already a major bus terminal itself.

Examples:
  Input: "Hyderabad" → {{"is_same": true, "candidates": [{{"hub": "MGBS (Mahatma Gandhi Bus Station)", "distance_km": 0}}, {{"hub": "Jubilee Bus Station (JBS)", "distance_km": 4}}]}}
  Input: "Vijayawada" → {{"is_same": true, "candidates": [{{"hub": "Pandit Nehru Bus Station (PNBS)", "distance_km": 0}}]}}
  Input: "Bangalore" → {{"is_same": true, "candidates": [{{"hub": "Kempegowda Bus Station (KBS)", "distance_km": 0}}, {{"hub": "Shivajinagar Bus Station", "distance_km": 3}}]}}
  Input: "Chennai" → {{"is_same": true, "candidates": [{{"hub": "CMBT (Chennai Mofussil Bus Terminus)", "distance_km": 0}}, {{"hub": "Koyambedu Bus Stand", "distance_km": 1}}]}}
  Input: "Pune" → {{"is_same": true, "candidates": [{{"hub": "Pune Central Bus Stand (Swargate)", "distance_km": 0}}, {{"hub": "Shivajinagar Bus Station", "distance_km": 3}}]}}
  Input: "village near Guntur" → {{"is_same": false, "candidates": [{{"hub": "Guntur Bus Stand (APSRTC)", "distance_km": 20}}, {{"hub": "Vijayawada Pandit Nehru Bus Station (PNBS)", "distance_km": 55}}]}}"""

_FLIGHT_HUB_RESOLUTION_PROMPT = """You are a global geography and aviation routing expert.
Given a city, town, or remote village name, return a ranked list of 2 to 3 candidate AIRPORTS nearby.

Rules:
- Return airports ONLY — not railway junctions, not bus stands.
- Use the official IATA airport name and code in parentheses.
- Ranked by proximity, connectivity likelihood, and airport size.
- Include estimated distance in km from the place to each candidate airport.
- Return ONLY a JSON object:
{{
  "is_same": true/false,
  "candidates": [
    {{"hub": "Airport Name (IATA)", "distance_km": number}},
    {{"hub": "Airport Name 2 (IATA)", "distance_km": number}}
  ]
}}
- is_same = true if the input place IS already at/near a major airport.

Examples:
  Input: "Hyderabad" → {{"is_same": true, "candidates": [{{"hub": "Rajiv Gandhi International Airport (HYD)", "distance_km": 22}}]}}
  Input: "Bangalore" → {{"is_same": true, "candidates": [{{"hub": "Kempegowda International Airport (BLR)", "distance_km": 35}}]}}
  Input: "Chennai" → {{"is_same": true, "candidates": [{{"hub": "Chennai International Airport (MAA)", "distance_km": 16}}]}}
  Input: "Vijayawada" → {{"is_same": true, "candidates": [{{"hub": "Vijayawada Airport (VGA)", "distance_km": 20}}]}}
  Input: "village near Jaisalmer" → {{"is_same": false, "candidates": [{{"hub": "Jaisalmer Airport (JSA)", "distance_km": 12}}, {{"hub": "Jodhpur Airport (JDH)", "distance_km": 280}}]}}"""

INTERMEDIATE_HUB_PROMPT = """You are a global transport routing expert.
A direct {transport_mode} route from {hub_origin} to {hub_destination} is unavailable.

Find the best intermediate hub that:
1. Is reachable by {transport_mode} from {hub_origin}
2. Connects onwards to {hub_destination} (or is within 60km, reachable by road)
3. Is a {hub_type} (match the transport mode: bus terminal for bus, railway station for train, airport for flight)

Return ONLY JSON:
{{"intermediate_hub": "Hub Name", "reason": "brief explanation", "distance_km": number}}
No markdown, no explanation."""


# ── Main node ─────────────────────────────────────────────────────────────────

async def route_planner_node(state: TripState) -> dict:
    """LangGraph node for multi-candidate hub resolution & multi-leg journey planning."""
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    origin = state.get("origin") or ""
    destination = state.get("destination") or ""
    date = state.get("start_date") or ""
    num_travelers = state.get("num_travelers") or 1
    region_code = state.get("region") or "IN"
    transport_mode = (state.get("transport_preference") or "any").lower().strip()

    await _broadcast(ws, trip_id, "starting", f"Planning route: {origin} → {destination}…")
    logger.info(
        f"[Route Planner] transport_preference='{transport_mode}' → resolving "
        f"{'BUS terminals' if transport_mode == 'bus' else 'airports' if transport_mode == 'flight' else 'railway stations'} "
        f"for origin='{origin}' and destination='{destination}'"
    )

    # ── Hard guard: if international, pass through — leg assembly is done in
    # transport_parallel_node → _build_international_journey_legs to avoid
    # recursive double-calls and domestic hub resolution for cross-country routes.
    is_international = state.get("is_international", False)
    if is_international:
        await _broadcast(
            ws, trip_id, "starting",
            f"International trip detected ({origin} → {destination}): skipping domestic hub resolution."
        )
        logger.info(
            f"[Route Planner] International trip — passing through. "
            f"origin_country={state.get('origin_country')} dest_country={state.get('destination_country')} "
            f"is_international={is_international} region={region_code}"
        )
        return {
            "hub_origin": origin,
            "hub_destination": destination,
            "journey_legs": [],   # Will be populated by transport_parallel_node
        }


    # ── Step A: Multi-candidate hub resolution (MODE-AWARE) ───────────────────
    origin_candidates, origin_is_hub = await _resolve_hub_candidates(origin, transport_mode)
    dest_candidates, dest_is_hub = await _resolve_hub_candidates(destination, transport_mode)

    logger.info(f"[Route Planner] Origin candidates for '{origin}': {origin_candidates}")
    logger.info(f"[Route Planner] Dest candidates for '{destination}': {dest_candidates}")

    # ── Step B: Attempt routes across hub candidates ──────────────────────────
    chosen_origin_candidate = origin_candidates[0]
    chosen_dest_candidate = dest_candidates[0]

    hub_origin = chosen_origin_candidate["hub"]
    hub_destination = chosen_dest_candidate["hub"]

    await _broadcast(ws, trip_id, "starting", f"Selected hubs: {hub_origin} → {hub_destination}")

    legs: list[JourneyLeg] = []

    # ── First-mile leg (origin → hub_origin) ──────────────────────────────────
    if not origin_is_hub:
        dist_km = chosen_origin_candidate.get("distance_km", 25.0)
        first_mile_options = get_mock_local_hop(origin, hub_origin, num_travelers)
        legs.append(_make_leg(
            leg_number=1,
            mode="auto/cab",
            from_loc=origin,
            to_loc=hub_origin,
            options=first_mile_options,
            distance_km=dist_km,
            is_fallback=False,
        ))

    # ── Main leg query (with multi-candidate retry logic up to 3 attempts) ─────
    await _broadcast(ws, trip_id, "fetching", f"Searching routes: {hub_origin} → {hub_destination}…")

    train_options, bus_options, working_orig_hub, working_dest_hub = await _evaluate_candidate_connectivity(
        origin_candidates, dest_candidates, date, num_travelers, region_code, transport_mode
    )

    hub_origin = working_orig_hub
    hub_destination = working_dest_hub

    direct_found = bool(train_options or bus_options)

    if transport_mode == "flight":
        est_dist = 500.0
        legs.append(_make_leg(
            leg_number=len(legs) + 1,
            mode="flight",
            from_loc=hub_origin,
            to_loc=hub_destination,
            options=[],
            distance_km=est_dist,
            is_fallback=False,
            segment_type="domestic_flight",
        ))
        await _broadcast(ws, trip_id, "complete", f"Flight route: {hub_origin} → {hub_destination}.")

    elif direct_found:
        main_options = train_options + bus_options
        est_dist = _estimate_distance(hub_origin, hub_destination, main_options)
        legs.append(_make_leg(
            leg_number=len(legs) + 1,
            mode=_primary_mode(train_options, bus_options),
            from_loc=hub_origin,
            to_loc=hub_destination,
            options=main_options,
            distance_km=est_dist,
            is_fallback=False,
        ))
        await _broadcast(ws, trip_id, "complete", f"Direct route found: {hub_origin} → {hub_destination}.")

    else:
        # ── Intermediate hub fallback ─────────────────────────────────────────
        await _broadcast(ws, trip_id, "fallback", f"No direct route {hub_origin} → {hub_destination}. Finding detour hub…")
        intermediate, reason, inter_dist = await _find_intermediate_hub(hub_origin, hub_destination, transport_mode)

        inter_trains = await fetch_trains_for_leg(hub_origin, intermediate, date, num_travelers, region_code)
        inter_buses = await fetch_buses_for_leg(hub_origin, intermediate, date, num_travelers, region_code)
        inter_options = inter_trains + inter_buses

        if not inter_options:
            # 3 Hub Attempts failed to verify a route — return honest warning message
            no_route_msg = (
                f"No verified route found to {destination}. Nearest reachable hub is {hub_origin}, "
                f"approximately {chosen_dest_candidate.get('distance_km', 45)} km away — "
                "you may need to arrange local transport (auto/taxi) from there."
            )
            await _broadcast(ws, trip_id, "no_route", no_route_msg)
            legs.append(_make_leg(
                leg_number=len(legs) + 1,
                mode="bus",
                from_loc=hub_origin,
                to_loc=hub_destination,
                options=[],
                distance_km=chosen_dest_candidate.get("distance_km", 45.0),
                is_fallback=True,
                fallback_reason=no_route_msg,
            ))
        else:
            # Leg: hub_origin → intermediate hub
            legs.append(_make_leg(
                leg_number=len(legs) + 1,
                mode=_primary_mode(inter_trains, inter_buses),
                from_loc=hub_origin,
                to_loc=intermediate,
                options=inter_options,
                distance_km=inter_dist or 280.0,
                is_fallback=True,
                fallback_reason=f"No direct route to {hub_destination}; routing via {intermediate}",
            ))
            # Leg: intermediate hub → hub_destination (road hop)
            local_options = get_mock_local_hop(intermediate, hub_destination, num_travelers)
            legs.append(_make_leg(
                leg_number=len(legs) + 1,
                mode="auto/cab",
                from_loc=intermediate,
                to_loc=hub_destination,
                options=local_options,
                distance_km=45.0,
                is_fallback=True,
                fallback_reason=f"Local connection from {intermediate} to {hub_destination}",
            ))
            await _broadcast(ws, trip_id, "complete", f"Route via {intermediate}: {hub_origin} → {intermediate} → {hub_destination}.")

    # ── Last-mile leg (hub_destination → destination) ─────────────────────────
    if not dest_is_hub:
        last_dist = chosen_dest_candidate.get("distance_km", 20.0)
        last_mile_options = get_mock_local_hop(hub_destination, destination, num_travelers)
        legs.append(_make_leg(
            leg_number=len(legs) + 1,
            mode="auto/cab",
            from_loc=hub_destination,
            to_loc=destination,
            options=last_mile_options,
            distance_km=last_dist,
            is_fallback=False,
        ))

    # ── Round-trip: append mirrored return legs ───────────────────────────────
    is_round_trip = state.get("is_round_trip", False)
    if is_round_trip and legs:
        outbound_count = len(legs)
        return_legs: list[JourneyLeg] = []
        for i, leg in enumerate(reversed(legs)):
            return_leg = JourneyLeg(
                leg_number=outbound_count + i + 1,
                mode=leg.get("mode", "train"),
                from_location=leg.get("to_location", ""),
                to_location=leg.get("from_location", ""),
                operator=leg.get("operator"),
                train_number=leg.get("train_number"),
                departure=leg.get("departure"),
                arrival=leg.get("arrival"),
                duration_hours=leg.get("duration_hours"),
                estimated_distance_km=leg.get("estimated_distance_km"),
                estimated_cost=leg.get("estimated_cost", 150.0),
                total_cost=leg.get("total_cost", 150.0),
                selected_tier=leg.get("selected_tier"),
                tier_options=leg.get("tier_options"),
                is_live_data=leg.get("is_live_data", False),
                is_fallback=True,
                fallback_reason="Return journey",
                options=leg.get("options", []),
            )
            return_legs.append(return_leg)
        legs = legs + return_legs
        await _broadcast(ws, trip_id, "complete", f"Round trip: {len(return_legs)} return leg(s) added.")

    return {
        "hub_origin": hub_origin,
        "hub_destination": hub_destination,
        "journey_legs": legs,
    }


# ── Candidates & Hub evaluation ────────────────────────────────────────────────

def _get_hub_prompt(transport_mode: str) -> str:
    """Return the appropriate mode-specific hub resolution prompt."""
    if transport_mode == "bus":
        return _BUS_HUB_RESOLUTION_PROMPT
    if transport_mode == "flight":
        return _FLIGHT_HUB_RESOLUTION_PROMPT
    # Default: train or any → railway stations
    return _TRAIN_HUB_RESOLUTION_PROMPT


async def _resolve_hub_candidates(place: str, transport_mode: str = "train") -> tuple[list[dict], bool]:
    """
    Prompt LLM for a ranked list of 2-3 candidate hubs with distances.
    Hub type is determined by transport_mode: railway stations, bus terminals, or airports.
    Returns (list_of_candidates, is_same).
    """
    prompt = _get_hub_prompt(transport_mode)
    llm = get_llm(temperature=0.0)
    logger.info(f"[Route Planner] Resolving hub candidates for '{place}' using mode='{transport_mode}'")
    try:
        response = await llm.ainvoke([
            SystemMessage(content=prompt),
            HumanMessage(content=place),
        ])
        raw = response.content.strip()
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        data = json.loads(raw)
        is_same = data.get("is_same", True)
        candidates = data.get("candidates") or [{"hub": place, "distance_km": 0.0}]
        logger.info(f"[Route Planner] Resolved '{place}' → {[c['hub'] for c in candidates]} (mode={transport_mode})")
        return candidates, is_same
    except Exception as exc:
        logger.warning(f"[Route Planner] Multi-hub resolution failed for '{place}' (mode={transport_mode}): {exc}")
        return [{"hub": place, "distance_km": 0.0}], True


async def _evaluate_candidate_connectivity(
    orig_candidates: list[dict],
    dest_candidates: list[dict],
    date: str,
    num_travelers: int,
    region_code: str,
    transport_mode: str = "any",
) -> tuple[list, list, str, str]:
    """Try candidates in order (max 3 combinations) for direct connectivity.

    Only fetches data for the relevant mode:
    - transport_mode='train' → only fetch_trains_for_leg (skip buses)
    - transport_mode='bus'   → only fetch_buses_for_leg (skip trains)
    - transport_mode='flight' → return empty (flight agent fetches flights in transport_parallel_node)
    - transport_mode='any'   → fetch both
    """
    if transport_mode == "flight":
        return [], [], orig_candidates[0]["hub"], dest_candidates[0]["hub"]

    attempts = 0
    for o_cand in orig_candidates:
        o_hub = o_cand["hub"]
        for d_cand in dest_candidates:
            d_hub = d_cand["hub"]
            attempts += 1
            if attempts > 3:
                break

            trains: list = []
            buses: list = []

            if transport_mode == "bus":
                buses = await fetch_buses_for_leg(o_hub, d_hub, date, num_travelers, region_code)
                logger.info(f"[Route Planner] Mode=bus: fetched {len(buses)} bus option(s) for {o_hub} → {d_hub}")
            elif transport_mode == "train":
                trains = await fetch_trains_for_leg(o_hub, d_hub, date, num_travelers, region_code)
                logger.info(f"[Route Planner] Mode=train: fetched {len(trains)} train option(s) for {o_hub} → {d_hub}")
            else:
                # 'any' — fetch both for hub connectivity check
                trains = await fetch_trains_for_leg(o_hub, d_hub, date, num_travelers, region_code)
                buses = await fetch_buses_for_leg(o_hub, d_hub, date, num_travelers, region_code)
                logger.info(f"[Route Planner] Mode={transport_mode}: fetched {len(trains)} train + {len(buses)} bus option(s) for {o_hub} → {d_hub}")

            if trains or buses:
                return trains, buses, o_hub, d_hub

    # Default to first candidate pair if none return direct options
    return [], [], orig_candidates[0]["hub"], dest_candidates[0]["hub"]


async def _find_intermediate_hub(hub_origin: str, hub_destination: str, transport_mode: str = "train") -> tuple[str, str, float]:
    llm = get_llm(temperature=0.1)
    _HUB_TYPE_LABELS = {
        "train": "railway station / junction",
        "bus": "bus terminal / bus stand",
        "flight": "airport",
    }
    hub_type = _HUB_TYPE_LABELS.get(transport_mode, "transport hub")
    prompt = INTERMEDIATE_HUB_PROMPT.format(
        hub_origin=hub_origin,
        hub_destination=hub_destination,
        transport_mode=transport_mode,
        hub_type=hub_type,
    )
    try:
        response = await llm.ainvoke([
            SystemMessage(content=prompt),
            HumanMessage(content=f"Find intermediate {hub_type} between {hub_origin} and {hub_destination}"),
        ])
        raw = response.content.strip()
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        data = json.loads(raw)
        hub = data.get("intermediate_hub", hub_destination)
        reason = data.get("reason", f"Routing via {hub_type}")
        dist = float(data.get("distance_km") or 250.0)
        return hub, reason, dist
    except Exception as exc:
        logger.warning(f"[Route Planner] Intermediate hub lookup failed (mode={transport_mode}): {exc}")
        return hub_destination, "Direct route", 300.0


def _make_leg(
    leg_number: int,
    mode: str,
    from_loc: str,
    to_loc: str,
    options: list[dict],
    distance_km: float = 50.0,
    is_fallback: bool = False,
    fallback_reason: str | None = None,
    segment_type: str | None = None,
) -> JourneyLeg:
    best = options[0] if options else {}
    is_live = bool(best.get("is_live_data", False))

    if not segment_type:
        if mode == "flight":
            segment_type = "domestic_flight"
        elif mode in ("auto", "cab", "taxi", "auto/cab"):
            segment_type = "local_hop"
        else:
            segment_type = "ground_transport"

    if mode == "flight":
        default_tier = "Economy"
        default_operator = best.get("airline") or "Airline Flight"
        default_tiers = [{"tier": "Economy", "price_per_person": best.get("price_per_person", 3500.0), "total_cost": best.get("total_cost", 3500.0), "note": "Standard Economy Class"}]
    elif mode == "bus":
        default_tier = best.get("selected_tier") or best.get("vehicle_type") or "AC Sleeper"
        default_operator = best.get("operator") or "Bus Transport"
        default_tiers = best.get("tier_options") or [
            {"tier": "Normal Seater", "price_per_person": 300.0, "total_cost": 300.0, "note": "Standard push-back seats"},
            {"tier": "Non-AC Sleeper", "price_per_person": 500.0, "total_cost": 500.0, "note": "Non-AC sleeper berths"},
            {"tier": "AC Sleeper", "price_per_person": 750.0, "total_cost": 750.0, "note": "AC sleeper berths"},
        ]
    elif mode in ("auto", "cab", "taxi", "auto/cab"):
        default_tier = "Taxi/Cab"
        default_operator = best.get("operator") or "Local Transport"
        default_tiers = best.get("tier_options") or [
            {"tier": "Auto-rickshaw", "price_per_person": 120.0, "total_cost": 120.0, "note": "Auto-rickshaw"},
            {"tier": "Taxi/Cab", "price_per_person": 350.0, "total_cost": 350.0, "note": "Standard cab"},
        ]
    else:
        default_tier = best.get("selected_tier") or best.get("class") or "3rd AC"
        default_operator = best.get("operator") or best.get("train_name") or "Indian Railways"
        default_tiers = best.get("tier_options") or [
            {"tier": "General", "price_per_person": 250.0, "total_cost": 250.0, "note": "No reserved seating"},
            {"tier": "Sleeper", "price_per_person": 450.0, "total_cost": 450.0, "note": "Non-AC, open berths"},
            {"tier": "3rd AC", "price_per_person": 850.0, "total_cost": 850.0, "note": "AC, curtained berths"},
        ]

    selected_tier = best.get("selected_tier") or default_tier
    tier_options = best.get("tier_options") or default_tiers

    return JourneyLeg(
        leg_number=leg_number,
        mode=mode,
        segment_type=segment_type,
        from_location=from_loc,
        to_location=to_loc,
        operator=best.get("operator") or best.get("train_name") or best.get("airline") or default_operator,
        train_number=best.get("train_number") or best.get("flight_number"),
        departure=best.get("departure"),
        arrival=best.get("arrival"),
        duration_hours=best.get("duration_hours") or round(distance_km / (200.0 if mode == "flight" else 50.0), 1),
        estimated_distance_km=distance_km,
        estimated_cost=best.get("price_per_person") or (3500.0 if mode == "flight" else 650.0 if mode == "bus" else 850.0),
        total_cost=best.get("total_cost") or (3500.0 if mode == "flight" else 650.0 if mode == "bus" else 850.0),
        selected_tier=selected_tier,
        tier_options=tier_options,
        is_live_data=is_live,
        is_fallback=is_fallback,
        fallback_reason=fallback_reason,
        options=options,
    )


def _estimate_distance(origin: str, destination: str, options: list[dict]) -> float:
    best = options[0] if options else {}
    dur = best.get("duration_hours")
    if dur:
        return round(dur * 60.0, 1)  # approx 60 km/h average train/bus speed
    return 250.0


def _primary_mode(train_options: list, bus_options: list) -> str:
    if train_options:
        return "train"
    if bus_options:
        return "bus"
    return "train"


async def _broadcast(ws: Any, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Route Planner",
            "status": status,
            "summary": summary,
        })


async def _build_international_journey_legs(state: TripState) -> tuple[list[JourneyLeg], str, str]:
    """Assemble international flight + last-mile ground/domestic legs."""
    origin = state.get("origin") or "Hyderabad"
    destination = state.get("destination") or "Michigan"
    num_travelers = state.get("num_travelers") or 1

    intl_routes = state.get("international_flight_options")
    if not intl_routes:
        from agents.international_flight_agent import international_flight_agent_node
        res = await international_flight_agent_node(state)
        intl_routes = res.get("international_flight_options") or []
        landing_city = res.get("landing_city") or destination
        landing_airport = res.get("landing_airport") or f"{landing_city} Intl"
    else:
        landing_city = state.get("landing_city") or destination
        landing_airport = state.get("landing_airport") or f"{landing_city} Intl"

    last_mile_opts = state.get("last_mile_options") or []

    legs: list[JourneyLeg] = []

    # 1. International Flight Leg (with layovers and route switching options)
    best_route = intl_routes[0] if intl_routes else {
        "summary": f"{origin} → {landing_city}",
        "airline": "International Air",
        "duration_hours": 20.0,
        "price_per_person": 65000.0,
        "total_cost": 65000.0 * num_travelers,
        "layovers": [{"airport": "Hub Intl", "duration": "3h 00m"}],
        "stops": 1,
        "selected_tier": "Economy",
        "is_live_data": False,
    }

    # Build tier_options from all available routes so the route selector shows all options
    tier_options_from_routes = [
        {
            "tier": r.get("airline", f"Route {i+1}"),
            "price_per_person": float(r.get("price_per_person", 65000.0)),
            "total_cost": float(r.get("total_cost", 65000.0 * num_travelers)),
            "note": r.get("summary", ""),
        }
        for i, r in enumerate(intl_routes)
    ] if intl_routes else [{"tier": "Economy", "price_per_person": 65000.0, "total_cost": 65000.0 * num_travelers, "note": "Layover Flight Route"}]

    intl_leg = JourneyLeg(
        leg_number=1,
        mode="flight",
        segment_type="international_flight",
        from_location=origin,
        to_location=landing_city,
        operator=best_route.get("airline"),
        departure="06:00",
        arrival="22:00",
        duration_hours=float(best_route.get("duration_hours", 20.0)),
        estimated_distance_km=8500.0,
        estimated_cost=float(best_route.get("price_per_person", 65000.0)),
        total_cost=float(best_route.get("total_cost", 65000.0 * num_travelers)),
        selected_tier=best_route.get("selected_tier", "Economy"),
        tier_options=tier_options_from_routes,
        is_live_data=bool(best_route.get("is_live_data", False)),
        is_fallback=False,
        layovers=best_route.get("layovers"),
        stops_count=int(best_route.get("stops", 1)),
        route_summary=best_route.get("summary"),
        alternative_routes=intl_routes,
        options=intl_routes,
    )
    legs.append(intl_leg)

    # 2. Last-Mile Leg (Ground Transport / Domestic Flight)
    best_lm = last_mile_opts[0] if last_mile_opts else {}
    lm_tier = best_lm.get("selected_tier") or "Standard"
    lm_tiers = best_lm.get("tier_options") or [{"tier": lm_tier, "price_per_person": best_lm.get("price_per_person", 3500.0), "total_cost": best_lm.get("total_cost", 3500.0 * num_travelers), "note": "Standard transport"}]

    last_mile_leg = JourneyLeg(
        leg_number=2,
        mode=best_lm.get("mode", "cab"),
        segment_type=best_lm.get("segment_type", "ground_transport"),
        from_location=landing_city,
        to_location=destination,
        operator=best_lm.get("operator", "Local Transport"),
        departure=best_lm.get("departure", "On arrival"),
        arrival=best_lm.get("arrival", "~4 hours"),
        duration_hours=float(best_lm.get("duration_hours", 4.0)),
        estimated_distance_km=float(best_lm.get("estimated_distance_km", 350.0)),
        estimated_cost=float(best_lm.get("price_per_person", 3500.0)),
        total_cost=float(best_lm.get("total_cost", 3500.0 * num_travelers)),
        selected_tier=lm_tier,
        tier_options=lm_tiers,
        is_live_data=bool(best_lm.get("is_live_data", False)),
        is_fallback=False,
        options=last_mile_opts,
    )
    legs.append(last_mile_leg)

    # 3. Round-trip return legs (mirror outbound legs in reverse)
    is_round_trip = state.get("is_round_trip", False)
    if is_round_trip:
        outbound_count = len(legs)
        return_legs: list[JourneyLeg] = []
        for i, leg in enumerate(reversed(legs)):
            return_leg = JourneyLeg(
                leg_number=outbound_count + i + 1,
                mode=leg.get("mode", "flight"),
                segment_type=leg.get("segment_type"),
                from_location=leg.get("to_location", ""),
                to_location=leg.get("from_location", ""),
                operator=leg.get("operator"),
                departure=leg.get("departure"),
                arrival=leg.get("arrival"),
                duration_hours=leg.get("duration_hours"),
                estimated_distance_km=leg.get("estimated_distance_km"),
                estimated_cost=leg.get("estimated_cost", 65000.0),
                total_cost=leg.get("total_cost", 65000.0),
                selected_tier=leg.get("selected_tier"),
                tier_options=leg.get("tier_options"),
                is_live_data=leg.get("is_live_data", False),
                is_fallback=True,
                fallback_reason="Return journey",
                layovers=leg.get("layovers"),
                stops_count=leg.get("stops_count"),
                route_summary=leg.get("route_summary"),
                options=leg.get("options", []),
            )
            return_legs.append(return_leg)
        legs = legs + return_legs

    return legs, origin, landing_city



