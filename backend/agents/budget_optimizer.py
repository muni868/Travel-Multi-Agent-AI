"""
agents/budget_optimizer.py — Budget Optimizer Agent.

ROLE: Sum all costs (transport legs + hotel + activities), compare to budget_total.
If over budget:
  1. Downgrade transport leg(s) to cheaper tiers (General, Sleeper, Seater, Auto).
  2. Select budget hotel option.
  3. Drop lowest-priority activity.

Mutates state fields directly and recalculates total cost freshly on each loop
to ensure strict arithmetic accuracy.
"""

import logging
from copy import deepcopy

from agents.trip_state import TripState

logger = logging.getLogger(__name__)

MAX_OPTIMIZATION_LOOPS = 2


async def budget_optimizer_node(state: TripState) -> dict:
    """
    LangGraph node: optimise the plan to fit within budget.
    Returns updated state with cost summary and any warnings.
    """
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    await _broadcast(ws, trip_id, "starting", "Optimising plan for budget…")

    budget = float(state.get("budget_total") or 10000)
    num_travelers = int(state.get("num_travelers") or 1)

    # Clone state items so we can safely mutate state in place
    legs = [dict(leg) for leg in (state.get("journey_legs") or [])]
    selected_hotel = dict(state.get("selected_hotel")) if state.get("selected_hotel") else None
    activities = [dict(a) for a in (state.get("activities") or [])]

    # Compute initial fresh costs
    transport_cost = _calc_transport_cost(legs)
    hotel_cost = _calc_hotel_cost(selected_hotel)
    activity_cost = _calc_activity_cost(activities, num_travelers)
    total = transport_cost + hotel_cost + activity_cost

    warnings = []
    loops = 0

    budget_was_specified = state.get("budget_was_specified", True)

    # ── No-budget mode: skip all downgrades, compute savings suggestion ────────
    if not budget_was_specified or not budget:
        total = transport_cost + hotel_cost + activity_cost

        # Calculate potential savings = current cost - cheapest-tier-combination cost
        cheapest_transport = _calc_cheapest_transport_cost(legs)
        cheapest_hotel_cost = _calc_cheapest_hotel_cost(state.get("hotel_options") or [], selected_hotel)
        potential_savings = max(0.0, total - (cheapest_transport + cheapest_hotel_cost + activity_cost))

        summary = f"No budget limit — Total: ₹{total:,.0f} (could save ₹{potential_savings:,.0f} on economy tiers)"
        await _broadcast(ws, trip_id, "complete", summary)

        return {
            "journey_legs": legs,
            "selected_hotel": selected_hotel,
            "activities": activities,
            "total_estimated_cost": total,
            "budget_shortfall": 0.0,
            "budget_warnings": [],
            "potential_savings": round(potential_savings, 2),
        }

    # ── Budget-constrained mode: downgrade loop ────────────────────────────────
    while total > budget and loops < MAX_OPTIMIZATION_LOOPS:
        loops += 1
        logger.info(f"[Budget Optimizer] Loop {loops}: total={total:.0f} budget={budget:.0f}")

        # ── Priority 1: Downgrade last-mile / ground transport leg tiers ────────
        downgraded_transport = False
        for leg in legs:
            if leg.get("segment_type") == "international_flight":
                continue  # Handle international flight routes separately below
            current_tier = leg.get("selected_tier")
            tier_options = leg.get("tier_options") or []
            if not tier_options:
                continue

            cheaper_options = [
                t for t in tier_options
                if float(t.get("total_cost", 0)) < float(leg.get("total_cost", 0))
            ]
            if cheaper_options:
                cheapest_opt = min(cheaper_options, key=lambda t: float(t.get("total_cost", 0)))
                savings = float(leg.get("total_cost", 0)) - float(cheapest_opt["total_cost"])
                leg["selected_tier"] = cheapest_opt["tier"]
                leg["estimated_cost"] = float(cheapest_opt["price_per_person"])
                leg["total_cost"] = float(cheapest_opt["total_cost"])

                transport_cost = _calc_transport_cost(legs)
                total = transport_cost + hotel_cost + activity_cost
                downgraded_transport = True
                warnings.append(
                    f"Switched Leg {leg.get('leg_number', 1)} ({leg.get('from_location')} → {leg.get('to_location')}) "
                    f"to {cheapest_opt['tier']} tier (saved ₹{savings:,.0f})."
                )
                break

        if downgraded_transport:
            continue

        # ── Priority 1b: Swap international flight route to a cheaper route option ──
        for leg in legs:
            if leg.get("segment_type") == "international_flight":
                alt_routes = leg.get("alternative_routes") or leg.get("options") or []
                cheaper_routes = [
                    r for r in alt_routes
                    if float(r.get("total_cost", 0)) < float(leg.get("total_cost", 0))
                ]
                if cheaper_routes:
                    cheapest_r = min(cheaper_routes, key=lambda r: float(r.get("total_cost", 0)))
                    savings = float(leg.get("total_cost", 0)) - float(cheapest_r["total_cost"])
                    leg["operator"] = cheapest_r.get("airline")
                    leg["duration_hours"] = float(cheapest_r.get("duration_hours", leg.get("duration_hours")))
                    leg["estimated_cost"] = float(cheapest_r.get("price_per_person"))
                    leg["total_cost"] = float(cheapest_r.get("total_cost"))
                    leg["layovers"] = cheapest_r.get("layovers")
                    leg["stops_count"] = cheapest_r.get("stops")
                    leg["route_summary"] = cheapest_r.get("summary")
                    leg["selected_tier"] = cheapest_r.get("selected_tier", "Economy")
                    leg["tier_options"] = [{"tier": "Economy", "price_per_person": float(cheapest_r.get("price_per_person")), "total_cost": float(cheapest_r.get("total_cost")), "note": cheapest_r.get("note", "Cheaper Layover Route")}]

                    transport_cost = _calc_transport_cost(legs)
                    total = transport_cost + hotel_cost + activity_cost
                    downgraded_transport = True
                    warnings.append(
                        f"Switched international flight to cheaper route '{cheapest_r.get('summary')}' "
                        f"via {cheapest_r.get('airline')} (saved ₹{savings:,.0f})."
                    )
                    break

        if downgraded_transport:
            continue

        # ── Priority 2: Downgrade hotel to cheapest available option ──────────
        hotel_options = state.get("hotel_options") or []
        if hotel_options and selected_hotel:
            cheapest_h = min(hotel_options, key=lambda h: float(h.get("total_cost", float("inf"))))
            if float(cheapest_h.get("total_cost", 0)) < float(selected_hotel.get("total_cost", 0)):
                savings = float(selected_hotel.get("total_cost", 0)) - float(cheapest_h["total_cost"])
                selected_hotel = dict(cheapest_h)
                hotel_cost = _calc_hotel_cost(selected_hotel)
                total = transport_cost + hotel_cost + activity_cost
                warnings.append(
                    f"Selected budget hotel option '{selected_hotel.get('name')}' (saved ₹{savings:,.0f})."
                )
                continue

        # ── Priority 3: Drop the most expensive activity ─────────────────────
        if activities:
            priciest = max(
                activities,
                key=lambda a: (float(a.get("estimated_cost_per_person", 0)) * num_travelers)
            )
            drop_cost = float(priciest.get("estimated_cost_per_person", 0)) * num_travelers
            activities.remove(priciest)
            activity_cost = _calc_activity_cost(activities, num_travelers)
            total = transport_cost + hotel_cost + activity_cost
            warnings.append(
                f"Dropped '{priciest.get('name', 'activity')}' to reduce costs (saved ₹{drop_cost:,.0f})."
            )
        else:
            break

    # Recalculate exact total cost & shortfall
    total = transport_cost + hotel_cost + activity_cost
    shortfall = max(0.0, total - budget)

    if shortfall > 0:
        warnings.append(
            f"⚠️ Plan exceeds budget by ₹{shortfall:,.0f} after optimization."
        )

    summary = f"Total: ₹{total:,.0f} | Budget: ₹{budget:,.0f}"
    if shortfall > 0:
        summary += f" (₹{shortfall:,.0f} over)"
    await _broadcast(ws, trip_id, "complete", summary)

    return {
        "journey_legs": legs,
        "selected_hotel": selected_hotel,
        "activities": activities,
        "total_estimated_cost": total,
        "budget_shortfall": shortfall,
        "budget_warnings": warnings,
        "potential_savings": 0.0,
    }


def _calc_transport_cost(legs: list[dict]) -> float:
    return sum(float(leg.get("total_cost", 0)) for leg in legs)


def _calc_hotel_cost(hotel: dict | None) -> float:
    if not hotel:
        return 0.0
    return float(hotel.get("total_cost", hotel.get("price_per_night", 0)))


def _calc_activity_cost(activities: list[dict], num_travelers: int) -> float:
    return sum(
        (float(a.get("estimated_cost_per_person", 0)) * num_travelers)
        for a in activities
    )


def _calc_cheapest_transport_cost(legs: list[dict]) -> float:
    """Sum of the cheapest available tier cost for each leg."""
    total = 0.0
    for leg in legs:
        tier_opts = leg.get("tier_options") or []
        if tier_opts:
            cheapest = min(float(t.get("total_cost", 0)) for t in tier_opts)
        else:
            cheapest = float(leg.get("total_cost", 0))
        total += cheapest
    return total


def _calc_cheapest_hotel_cost(hotel_options: list[dict], current_hotel: dict | None) -> float:
    """Cheapest hotel option total cost, or current hotel cost if no alternatives."""
    if not hotel_options:
        return _calc_hotel_cost(current_hotel)
    return float(min(hotel_options, key=lambda h: float(h.get("total_cost", float("inf")))).get("total_cost", 0))


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Budget Optimizer",
            "status": status,
            "summary": summary,
        })

