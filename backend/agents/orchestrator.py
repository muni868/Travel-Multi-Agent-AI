"""
agents/orchestrator.py — LangGraph state machine orchestrator.

ROLE: Wires all agent nodes into a directed graph and runs the pipeline.
The graph sequence is:
  Route Planner → [Flight, Train, Bus] → Transport Comparison →
  Hotel → Local Experience → Budget Optimizer → Itinerary Compiler

Also exports run_regenerate_section() for scoped "Regenerate" button feature.
Each section regeneration ONLY replaces its own slice of the itinerary — all
other sections (activities, hotel, journey legs) are preserved exactly.
"""

import json
import logging
from typing import Any

from langgraph.graph import StateGraph, END

from agents.trip_state import TripState
from agents.parser import parse_trip_request
from agents.route_planner import route_planner_node
from agents.flight_agent import flight_agent_node
from agents.train_agent import train_agent_node
from agents.bus_agent import bus_agent_node
from agents.international_flight_agent import international_flight_agent_node
from agents.last_mile_agent import last_mile_agent_node
from agents.transport_comparison import transport_comparison_node
from agents.hotel_agent import hotel_agent_node
from agents.local_experience import local_experience_node
from agents.budget_optimizer import budget_optimizer_node
from agents.itinerary_compiler import itinerary_compiler_node

logger = logging.getLogger(__name__)


# ── Parallel transport wrapper ─────────────────────────────────────────────────

async def transport_parallel_node(state: TripState) -> dict:
    """Runs transport agents dynamically based on domestic vs international route.

    International trips: international_flight_agent → last_mile_agent → assemble legs.
    Domestic trips: train_agent + bus_agent + flight_agent (parallel-ish).

    IMPORTANT: This node does NOT call route_planner_node to avoid recursive
    invocation. For international trips, leg assembly is done directly via
    _build_international_journey_legs from route_planner.
    """
    is_international = state.get("is_international", False)

    if is_international:
        logger.info("[transport_parallel_node] International trip — routing to International Flight Agent + Last-Mile Agent")

        # Step 1: International Flight Agent
        intl_result = await international_flight_agent_node(state)
        merged_state = {**state, **intl_result}

        # Step 2: Last-Mile Agent (receives landing_city from intl result)
        last_mile_result = await last_mile_agent_node(merged_state)
        merged_state.update(last_mile_result)

        # Step 3: Assemble journey legs directly (no recursive route_planner call)
        from agents.route_planner import _build_international_journey_legs
        legs, hub_orig, hub_dest = await _build_international_journey_legs(merged_state)

        return {
            **intl_result,
            **last_mile_result,
            "journey_legs": legs,
            "hub_origin": hub_orig,
            "hub_destination": hub_dest,
        }

    # ── Domestic path ──────────────────────────────────────────────────────────
    pref = (state.get("transport_preference") or "any").lower().strip()
    logger.info(f"[Orchestrator] transport_preference='{pref}' → selecting transport agent node")

    if pref == "train":
        logger.info(f"[Orchestrator] transport_preference='{pref}' → routing to train_agent_node ONLY")
        train_result = await train_agent_node(state)
        if not train_result.get("train_options"):
            logger.warning(f"[Orchestrator] train_agent_node returned NO train options for trip {state.get('trip_id')}")
        updated_legs = _update_journey_legs(state, train_result=train_result)
        return {**train_result, "bus_options": [], "flight_options": [], "journey_legs": updated_legs}

    elif pref == "bus":
        logger.info(f"[Orchestrator] transport_preference='{pref}' → routing to bus_agent_node ONLY")
        bus_result = await bus_agent_node(state)
        if not bus_result.get("bus_options"):
            logger.warning(f"[Orchestrator] bus_agent_node returned NO bus options for trip {state.get('trip_id')} — hub_origin='{state.get('hub_origin')}' hub_destination='{state.get('hub_destination')}'")
        updated_legs = _update_journey_legs(state, bus_result=bus_result)
        return {**bus_result, "train_options": [], "flight_options": [], "journey_legs": updated_legs}

    elif pref == "flight":
        logger.info(f"[Orchestrator] transport_preference='{pref}' → routing to flight_agent_node ONLY")
        flight_result = await flight_agent_node(state)
        if not flight_result.get("flight_options"):
            logger.warning(f"[Orchestrator] flight_agent_node returned NO flight options for trip {state.get('trip_id')}")
        updated_legs = _update_journey_legs(state, flight_result=flight_result)
        return {**flight_result, "train_options": [], "bus_options": [], "journey_legs": updated_legs}

    else:
        logger.info(f"[Orchestrator] transport_preference='{pref}' → routing to Train + Bus + Flight agents in parallel")
        train_result = await train_agent_node(state)
        bus_result = await bus_agent_node(state)
        flight_result = await flight_agent_node({**state, **train_result, **bus_result})
        updated_legs = _update_journey_legs(state, train_result=train_result, bus_result=bus_result, flight_result=flight_result)
        return {**train_result, **bus_result, **flight_result, "journey_legs": updated_legs}


def _update_journey_legs(
    state: TripState,
    train_result: dict | None = None,
    bus_result: dict | None = None,
    flight_result: dict | None = None,
) -> list[dict]:
    """
    Constructs / updates journey_legs in state with the exact transport options,
    operator, segment_type, and tier_options returned by the executed transport agent.
    """
    from services import mock_data
    legs = [dict(leg) for leg in (state.get("journey_legs") or [])]
    pref = (state.get("transport_preference") or "any").lower().strip()
    num_travelers = state.get("num_travelers") or 1

    train_opts = (train_result or {}).get("train_options") or []
    bus_opts = (bus_result or {}).get("bus_options") or []
    flight_opts = (flight_result or {}).get("flight_options") or []

    # Find main legs (non-local hops)
    main_legs = [l for l in legs if l.get("segment_type") != "local_hop"]

    if not main_legs and (state.get("hub_origin") or state.get("origin")):
        from agents.route_planner import _make_leg
        leg_mode = "flight" if pref == "flight" else "bus" if pref == "bus" else "train"
        main_leg = _make_leg(
            leg_number=len(legs) + 1,
            mode=leg_mode,
            from_loc=state.get("hub_origin") or state.get("origin") or "",
            to_loc=state.get("hub_destination") or state.get("destination") or "",
            options=[],
        )
        legs.append(main_leg)
        main_legs = [main_leg]

    if pref == "flight":
        opts = flight_opts or mock_data.get_mock_flights(
            state.get("hub_origin") or state.get("origin") or "",
            state.get("hub_destination") or state.get("destination") or "",
            num_travelers,
        )
        best = opts[0] if opts else {}
        for leg in main_legs:
            leg["mode"] = "flight"
            leg["segment_type"] = "domestic_flight"
            leg["operator"] = best.get("airline") or "Airline Flight"
            leg["train_number"] = best.get("flight_number")
            leg["departure"] = best.get("departure") or "08:00"
            leg["arrival"] = best.get("arrival") or "11:00"
            leg["duration_hours"] = best.get("duration_hours") or 2.5
            leg["estimated_cost"] = float(best.get("price_per_person", 3500.0))
            leg["total_cost"] = float(best.get("total_cost", 3500.0 * num_travelers))
            leg["selected_tier"] = "Economy"
            leg["tier_options"] = [
                {"tier": "Economy", "price_per_person": leg["estimated_cost"], "total_cost": leg["total_cost"], "note": "Standard Economy Class"}
            ]
            leg["is_live_data"] = bool(best.get("is_live_data", False))
            leg["options"] = opts

    elif pref == "bus":
        opts = bus_opts or mock_data.get_mock_buses(
            state.get("hub_origin") or state.get("origin") or "",
            state.get("hub_destination") or state.get("destination") or "",
            num_travelers,
        )
        best = opts[0] if opts else {}
        for leg in main_legs:
            leg["mode"] = "bus"
            leg["segment_type"] = "ground_transport"
            leg["operator"] = best.get("operator") or "State Transport"
            leg["departure"] = best.get("departure") or "09:00 AM"
            leg["arrival"] = best.get("arrival") or "15:00 PM"
            leg["duration_hours"] = best.get("duration_hours") or 6.0
            leg["estimated_cost"] = float(best.get("price_per_person", 650.0))
            leg["total_cost"] = float(best.get("total_cost", 650.0 * num_travelers))
            leg["selected_tier"] = best.get("selected_tier") or "AC Sleeper"
            leg["tier_options"] = best.get("tier_options") or [
                {"tier": "Normal Seater", "price_per_person": leg["estimated_cost"] * 0.4, "total_cost": leg["total_cost"] * 0.4, "note": "Standard push-back seats"},
                {"tier": "Non-AC Sleeper", "price_per_person": leg["estimated_cost"] * 0.7, "total_cost": leg["total_cost"] * 0.7, "note": "Non-AC sleeper berths"},
                {"tier": "AC Sleeper", "price_per_person": leg["estimated_cost"], "total_cost": leg["total_cost"], "note": "AC sleeper berths"},
            ]
            leg["is_live_data"] = bool(best.get("is_live_data", False))
            leg["options"] = opts

    elif pref == "train":
        opts = train_opts or mock_data.get_mock_trains(
            state.get("hub_origin") or state.get("origin") or "",
            state.get("hub_destination") or state.get("destination") or "",
            num_travelers,
        )
        best = opts[0] if opts else {}
        for leg in main_legs:
            leg["mode"] = "train"
            leg["segment_type"] = "ground_transport"
            leg["operator"] = best.get("operator") or best.get("train_name") or "Indian Railways"
            leg["train_number"] = best.get("train_number")
            leg["departure"] = best.get("departure") or "08:00"
            leg["arrival"] = best.get("arrival") or "22:00"
            leg["duration_hours"] = best.get("duration_hours") or 14.0
            leg["estimated_cost"] = float(best.get("price_per_person", 950.0))
            leg["total_cost"] = float(best.get("total_cost", 950.0 * num_travelers))
            leg["selected_tier"] = best.get("selected_tier") or best.get("class") or "3rd AC"
            leg["tier_options"] = best.get("tier_options") or [
                {"tier": "General", "price_per_person": leg["estimated_cost"] * 0.25, "total_cost": leg["total_cost"] * 0.25, "note": "No reserved seating"},
                {"tier": "Sleeper", "price_per_person": leg["estimated_cost"] * 0.55, "total_cost": leg["total_cost"] * 0.55, "note": "Non-AC, open berths"},
                {"tier": "3rd AC", "price_per_person": leg["estimated_cost"], "total_cost": leg["total_cost"], "note": "AC, curtained berths"},
            ]
            leg["is_live_data"] = bool(best.get("is_live_data", False))
            leg["options"] = opts

    else:
        # "any": pick best among available options
        if flight_opts:
            best_flight = flight_opts[0]
            for leg in main_legs:
                leg["mode"] = "flight"
                leg["segment_type"] = "domestic_flight"
                leg["operator"] = best_flight.get("airline") or "Airline Flight"
                leg["train_number"] = best_flight.get("flight_number")
                leg["departure"] = best_flight.get("departure") or "08:00"
                leg["arrival"] = best_flight.get("arrival") or "11:00"
                leg["duration_hours"] = best_flight.get("duration_hours") or 2.5
                leg["estimated_cost"] = float(best_flight.get("price_per_person", 3500.0))
                leg["total_cost"] = float(best_flight.get("total_cost", 3500.0 * num_travelers))
                leg["selected_tier"] = "Economy"
                leg["tier_options"] = [{"tier": "Economy", "price_per_person": leg["estimated_cost"], "total_cost": leg["total_cost"], "note": "Standard Economy Class"}]
                leg["options"] = flight_opts
        elif bus_opts:
            best_bus = bus_opts[0]
            for leg in main_legs:
                leg["mode"] = "bus"
                leg["segment_type"] = "ground_transport"
                leg["operator"] = best_bus.get("operator") or "State Transport"
                leg["selected_tier"] = best_bus.get("selected_tier") or "AC Sleeper"
                leg["tier_options"] = best_bus.get("tier_options")
                leg["estimated_cost"] = float(best_bus.get("price_per_person", 650.0))
                leg["total_cost"] = float(best_bus.get("total_cost", 650.0 * num_travelers))
                leg["options"] = bus_opts
        elif train_opts:
            best_train = train_opts[0]
            for leg in main_legs:
                leg["mode"] = "train"
                leg["segment_type"] = "ground_transport"
                leg["operator"] = best_train.get("operator") or best_train.get("train_name") or "Indian Railways"
                leg["train_number"] = best_train.get("train_number")
                leg["selected_tier"] = best_train.get("selected_tier") or best_train.get("class") or "3rd AC"
                leg["tier_options"] = best_train.get("tier_options")
                leg["estimated_cost"] = float(best_train.get("price_per_person", 950.0))
                leg["total_cost"] = float(best_train.get("total_cost", 950.0 * num_travelers))
                leg["options"] = train_opts

    return legs



# ── Graph construction ─────────────────────────────────────────────────────────

def _build_graph() -> Any:
    graph = StateGraph(TripState)
    graph.add_node("route_planner", route_planner_node)
    graph.add_node("transport_agents", transport_parallel_node)
    graph.add_node("transport_comparison", transport_comparison_node)
    graph.add_node("hotel", hotel_agent_node)
    graph.add_node("local_experience", local_experience_node)
    graph.add_node("budget_optimizer", budget_optimizer_node)
    graph.add_node("itinerary_compiler", itinerary_compiler_node)

    graph.set_entry_point("route_planner")
    graph.add_edge("route_planner", "transport_agents")
    graph.add_edge("transport_agents", "transport_comparison")
    graph.add_edge("transport_comparison", "hotel")
    graph.add_edge("hotel", "local_experience")
    graph.add_edge("local_experience", "budget_optimizer")
    graph.add_edge("budget_optimizer", "itinerary_compiler")
    graph.add_edge("itinerary_compiler", END)

    return graph.compile()


_pipeline = _build_graph()


# ── Public API ────────────────────────────────────────────────────────────────

async def run_pipeline(
    trip_id: str,
    request_text: str,
    transport_preference: str | None,
    user_home_city: str | None,
    ws_manager: Any,
    db: Any,
) -> None:
    from sqlalchemy import select
    from models import Trip

    await ws_manager.broadcast(trip_id, {
        "agent": "Parser",
        "status": "starting",
        "summary": "Parsing your trip request…",
    })

    try:
        parsed = await parse_trip_request(
            request_text=request_text,
            user_home_city=user_home_city,
            transport_preference=transport_preference,
        )
    except Exception as exc:
        logger.error(f"[Orchestrator] Parser failed: {exc}")
        await ws_manager.broadcast(trip_id, {
            "agent": "Parser", "status": "error",
            "summary": f"Failed to parse trip request: {exc}",
        })
        return

    if parsed.get("_parse_error") or not parsed.get("destination") or str(parsed.get("destination")).strip().lower() == "unknown":
        detail = parsed.get("_parse_error_detail") or "Please specify a clear origin and destination (e.g., 'Hyderabad to Goa, 3 days')."
        logger.error(f"[Orchestrator] Aborting pipeline for trip {trip_id}: parse error — {detail}")
        try:
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.parsed_json = json.dumps(parsed)
                trip.status = "failed"
                await db.commit()
        except Exception as exc:
            logger.warning(f"[Orchestrator] DB persist of parse error failed: {exc}")
        await ws_manager.broadcast(trip_id, {
            "agent": "Parser",
            "status": "error",
            "summary": f"Could not parse origin/destination: {str(detail)[:200]}",
        })
        return

    from services.feasibility import check_transport_feasibility

    await ws_manager.broadcast(trip_id, {
        "agent": "Parser",
        "status": "complete",
        "summary": (
            f"Parsed: {parsed.get('origin')} → {parsed.get('destination')}, "
            f"{parsed.get('duration_days')}d"
            + (f", ₹{parsed['budget_total']:,.0f}" if parsed.get("budget_total") else ", no budget limit")
            + (" [duration inferred]" if parsed.get("duration_was_inferred") else "")
            + (" [fallback parser — LLM unavailable]" if parsed.get("_used_fallback_parser") else "")
        ),
        "data": parsed,
    })

    # ── Instant Feasibility Check ─────────────────────────────────────────────
    feasibility = check_transport_feasibility(
        transport_preference=parsed.get("transport_preference"),
        is_international=bool(parsed.get("is_international")),
        origin=parsed.get("origin"),
        destination=parsed.get("destination"),
    )

    if not feasibility["is_feasible"]:
        logger.info(f"[Orchestrator] Feasibility check failed for trip {trip_id}: {feasibility['reason']}")
        parsed["feasibility"] = feasibility

        try:
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.parsed_json = json.dumps(parsed)
                trip.status = "needs_confirmation"
                await db.commit()
        except Exception as exc:
            logger.warning(f"[Orchestrator] DB persist of needs_confirmation state failed: {exc}")

        await ws_manager.broadcast(trip_id, {
            "agent": "FeasibilityCheck",
            "status": "needs_confirmation",
            "summary": feasibility["reason"],
            "data": {
                "feasibility": feasibility,
                "parsed": parsed,
            },
        })
        return  # STOP before running Route Planner or any transport/hotel agent

    try:
        result = await db.execute(select(Trip).where(Trip.id == trip_id))
        trip = result.scalar_one_or_none()
        if trip:
            trip.parsed_json = json.dumps(parsed)
            trip.status = "processing"
            await db.commit()
    except Exception as exc:
        logger.warning(f"[Orchestrator] DB persist of parsed_json failed: {exc}")

    initial_state: TripState = {
        "trip_id": trip_id,
        "request_text": request_text,
        "transport_preference": parsed.get("transport_preference"),
        "user_home_city": user_home_city,
        "origin": parsed.get("origin"),
        "destination": parsed.get("destination"),
        "start_date": parsed.get("start_date"),
        "duration_days": parsed.get("duration_days"),
        "num_travelers": parsed.get("num_travelers"),
        "budget_total": parsed.get("budget_total"),
        "budget_was_specified": parsed.get("budget_was_specified", True),
        "is_round_trip": parsed.get("is_round_trip", False),
        "is_international": parsed.get("is_international", False),
        "origin_country": parsed.get("origin_country", "India"),
        "destination_country": parsed.get("destination_country", "India"),
        "duration_was_inferred": parsed.get("duration_was_inferred", False),
        "region": parsed.get("region", "IN"),
        "country": parsed.get("country", "India"),
        "interests": parsed.get("interests"),
        "ws_manager": ws_manager,
        "db": db,
        "hub_origin": None,
        "hub_destination": None,
        "journey_legs": None,
        "flight_options": None,
        "train_options": None,
        "bus_options": None,
        "recommended_transport": None,
        "hotel_options": None,
        "selected_hotel": None,
        "activities": None,
        "total_estimated_cost": None,
        "budget_shortfall": None,
        "budget_warnings": None,
        "potential_savings": None,
        "itinerary": None,
        "errors": [],
    }

    try:
        final_state = await _pipeline.ainvoke(initial_state)
    except Exception as exc:
        logger.error(f"[Orchestrator] Graph failed: {exc}", exc_info=True)
        await ws_manager.broadcast(trip_id, {
            "agent": "Orchestrator", "status": "error",
            "summary": f"Pipeline error: {exc}",
        })
        try:
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.status = "failed"
                await db.commit()
        except Exception:
            pass
        return

    itinerary = final_state.get("itinerary")
    if itinerary:
        try:
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.itinerary_json = json.dumps(itinerary)
                trip.status = "complete"
                await db.commit()
            logger.info(f"[Orchestrator] Trip {trip_id} complete.")
        except Exception as exc:
            logger.error(f"[Orchestrator] DB persist of itinerary failed: {exc}")

    await ws_manager.broadcast(trip_id, {
        "agent": "Orchestrator",
        "status": "complete",
        "summary": "Your itinerary is ready! 🎉",
        "data": itinerary,
    })


async def run_regenerate_section(
    trip_id: str,
    section: str,
    current_itinerary: dict,
    ws_manager: Any,
    db: Any,
) -> None:
    """
    Re-run ONLY the specified section and broadcast a section-scoped patch.
    All other sections of the itinerary are preserved exactly as they are.

    Supported sections: 'train_leg', 'bus_leg', 'flight_leg', 'hotel', 'activities'
    """
    from sqlalchemy import select
    from models import Trip

    await ws_manager.broadcast(trip_id, {
        "agent": "Orchestrator",
        "status": "starting",
        "summary": f"Regenerating {section}…",
        "section": section,
    })

    try:
        result = await db.execute(select(Trip).where(Trip.id == trip_id))
        trip = result.scalar_one_or_none()
        if not trip or not trip.parsed_json:
            await ws_manager.broadcast(trip_id, {
                "agent": "Orchestrator", "status": "error",
                "summary": "Cannot regenerate: trip state not found.",
                "section": section,
            })
            return
        parsed = json.loads(trip.parsed_json)
    except Exception as exc:
        logger.error(f"[Orchestrator] Regenerate load failed: {exc}")
        return

    # ── Build partial state, preserving all non-targeted sections ──────────────
    # This is the key fix: each section carries forward the EXISTING data for
    # every other section so the compiler doesn't blank them out.
    existing_legs    = current_itinerary.get("journey_legs") or []
    existing_hotel   = current_itinerary.get("hotel")
    existing_hotel_opts = current_itinerary.get("hotel_options") or []
    existing_acts    = current_itinerary.get("activities") or _flatten_activities(current_itinerary)
    existing_bs      = current_itinerary.get("budget_summary") or {}

    partial_state: TripState = {
        "trip_id": trip_id,
        "request_text": trip.request_text,
        "transport_preference": parsed.get("transport_preference"),
        "user_home_city": None,
        "origin": parsed.get("origin"),
        "destination": parsed.get("destination"),
        "start_date": parsed.get("start_date"),
        "duration_days": parsed.get("duration_days"),
        "num_travelers": parsed.get("num_travelers"),
        "budget_total": parsed.get("budget_total"),
        "budget_was_specified": parsed.get("budget_was_specified", True),
        "is_round_trip": parsed.get("is_round_trip", False),
        "duration_was_inferred": parsed.get("duration_was_inferred", False),
        "interests": parsed.get("interests"),
        # Hub info derived from existing legs
        "hub_origin": existing_legs[0].get("from_location") if existing_legs else parsed.get("origin"),
        "hub_destination": existing_legs[-1].get("to_location") if existing_legs else parsed.get("destination"),
        # Preserve ALL existing sections — only the targeted one will be overwritten below
        "journey_legs": existing_legs,
        "flight_options": current_itinerary.get("transport_options", {}).get("flights"),
        "train_options": current_itinerary.get("transport_options", {}).get("trains"),
        "bus_options": current_itinerary.get("transport_options", {}).get("buses"),
        "recommended_transport": current_itinerary.get("recommended_transport"),
        "hotel_options": existing_hotel_opts,
        "selected_hotel": existing_hotel,
        "activities": existing_acts,
        "total_estimated_cost": existing_bs.get("total_cost"),
        "budget_shortfall": existing_bs.get("shortfall"),
        "budget_warnings": current_itinerary.get("budget_warnings"),
        "potential_savings": existing_bs.get("potential_savings"),
        "itinerary": None,
        "errors": [],
        "ws_manager": ws_manager,
        "db": db,
    }

    updated_state = dict(partial_state)

    try:
        if section in ("train_leg", "bus_leg"):
            updated_state.update(await train_agent_node(partial_state))
            updated_state.update(await bus_agent_node({**partial_state, **updated_state}))
            # Re-run route planner to rebuild legs from new train/bus options
            updated_state.update(await route_planner_node({**partial_state, **updated_state}))

        elif section == "flight_leg":
            updated_state.update(await flight_agent_node(partial_state))

        elif section == "hotel":
            # ONLY re-run hotel agent; keep journey_legs and activities as-is
            updated_state.update(await hotel_agent_node(partial_state))

        elif section == "activities":
            # ONLY re-run local experience; keep journey_legs and hotel as-is
            updated_state.update(await local_experience_node(partial_state))

        else:
            await ws_manager.broadcast(trip_id, {
                "agent": "Orchestrator", "status": "error",
                "summary": f"Unknown section: {section}",
                "section": section,
            })
            return

        # Re-run budget optimizer and compiler with fully merged state
        merged: TripState = {**partial_state, **updated_state}
        updated_state.update(await budget_optimizer_node(merged))
        merged = {**partial_state, **updated_state}
        compiler_result = await itinerary_compiler_node(merged)
        updated_state.update(compiler_result)

        new_itinerary = updated_state.get("itinerary")
        if new_itinerary:
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.itinerary_json = json.dumps(new_itinerary)
                trip.status = "complete"
                await db.commit()

        # Broadcast section-scoped completion — frontend merges only the changed slice
        await ws_manager.broadcast(trip_id, {
            "agent": "Orchestrator",
            "status": "section_complete",
            "section": section,
            "summary": f"'{section}' regenerated successfully.",
            "data": new_itinerary,
        })

    except Exception as exc:
        logger.error(f"[Orchestrator] Regenerate failed: {exc}", exc_info=True)
        await ws_manager.broadcast(trip_id, {
            "agent": "Orchestrator", "status": "error",
            "summary": f"Regeneration failed: {exc}",
            "section": section,
        })


def _flatten_activities(itinerary: dict) -> list[dict]:
    """Extract all activities from days array (itinerary format) into a flat list."""
    acts = []
    for day in (itinerary.get("days") or []):
        acts.extend(day.get("places") or [])
    return acts


async def resume_pipeline_after_confirmation(
    trip_id: str,
    parsed: dict,
    user_home_city: str | None,
    ws_manager: Any,
    db: Any,
) -> None:
    """
    Resumes pipeline execution after user confirms an infeasible mode adjustment (e.g. 'Proceed with Flight').
    Reuses already-parsed data from DB (NO second Parser LLM call).
    Sets transport_preference = 'flight' and launches graph execution directly.
    """
    from sqlalchemy import select
    from models import Trip

    parsed["transport_preference"] = "flight"
    if "feasibility" in parsed:
        parsed["feasibility"]["is_feasible"] = True

    await ws_manager.broadcast(trip_id, {
        "agent": "Parser",
        "status": "complete",
        "summary": (
            f"Parsed: {parsed.get('origin')} → {parsed.get('destination')}, "
            f"{parsed.get('duration_days')}d (Proceeding with Flight)"
        ),
        "data": parsed,
    })

    try:
        result = await db.execute(select(Trip).where(Trip.id == trip_id))
        trip = result.scalar_one_or_none()
        if trip:
            trip.parsed_json = json.dumps(parsed)
            trip.status = "processing"
            await db.commit()
    except Exception as exc:
        logger.warning(f"[Orchestrator] DB persist of updated parsed_json failed: {exc}")

    initial_state: TripState = {
        "trip_id": trip_id,
        "request_text": parsed.get("_original_request") or trip_id,
        "transport_preference": "flight",
        "user_home_city": user_home_city,
        "origin": parsed.get("origin"),
        "destination": parsed.get("destination"),
        "start_date": parsed.get("start_date"),
        "duration_days": parsed.get("duration_days"),
        "num_travelers": parsed.get("num_travelers"),
        "budget_total": parsed.get("budget_total"),
        "budget_was_specified": parsed.get("budget_was_specified", True),
        "is_round_trip": parsed.get("is_round_trip", False),
        "is_international": parsed.get("is_international", False),
        "origin_country": parsed.get("origin_country", "India"),
        "destination_country": parsed.get("destination_country", "India"),
        "duration_was_inferred": parsed.get("duration_was_inferred", False),
        "region": parsed.get("region", "IN"),
        "country": parsed.get("country", "India"),
        "interests": parsed.get("interests"),
        "ws_manager": ws_manager,
        "db": db,
        "hub_origin": None,
        "hub_destination": None,
        "journey_legs": None,
        "flight_options": None,
        "train_options": None,
        "bus_options": None,
        "recommended_transport": None,
        "hotel_options": None,
        "selected_hotel": None,
        "activities": None,
        "total_estimated_cost": None,
        "budget_shortfall": None,
        "budget_warnings": None,
        "potential_savings": None,
        "itinerary": None,
        "errors": [],
    }

    try:
        final_state = await _pipeline.ainvoke(initial_state)
    except Exception as exc:
        logger.error(f"[Orchestrator] Graph failed during resume: {exc}", exc_info=True)
        await ws_manager.broadcast(trip_id, {
            "agent": "Orchestrator", "status": "error",
            "summary": f"Pipeline error: {exc}",
        })
        try:
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.status = "failed"
                await db.commit()
        except Exception:
            pass
        return

    itinerary = final_state.get("itinerary")
    if itinerary:
        try:
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.itinerary_json = json.dumps(itinerary)
                trip.status = "complete"
                await db.commit()
        except Exception as exc:
            logger.warning(f"[Orchestrator] DB persist of itinerary_json failed: {exc}")

    await ws_manager.broadcast(trip_id, {
        "agent": "Orchestrator",
        "status": "complete",
        "summary": "Itinerary generation complete!",
        "data": itinerary,
    })

