"""
agents/transport_comparison.py — Transport Comparison Node.

ROLE: After all transport legs are resolved, compare full end-to-end journey
options by total cost, total duration, and comfort. Presents all viable
combinations and recommends the best fit — but does NOT filter out options.
The recommendation is a suggestion, not a hidden filter.
"""

import logging

from agents.trip_state import TripState

logger = logging.getLogger(__name__)


async def transport_comparison_node(state: TripState) -> dict:
    """
    LangGraph node: compare all available transport options and produce a
    recommendation. All options are preserved in the state; only a
    'recommended_transport' summary is added.
    """
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    await _broadcast(ws, trip_id, "starting", "Comparing transport options…")

    journey_legs = state.get("journey_legs") or []
    budget = state.get("budget_total") or 10000
    num_travelers = state.get("num_travelers") or 1
    pref = state.get("transport_preference") or "any"

    # Build summary of all multi-leg combinations
    combinations = _build_combinations(journey_legs, pref)

    if not combinations:
        await _broadcast(ws, trip_id, "complete", "No transport combinations to compare.")
        return {"recommended_transport": None}

    # Score each combination: lower total cost + shorter duration = better score
    scored = []
    for combo in combinations:
        score = _score_combo(combo, budget, pref)
        scored.append({**combo, "score": score})

    scored.sort(key=lambda x: x["score"])
    best = scored[0]

    summary = (
        f"Best option: {best['summary']} — "
        f"₹{best['total_cost']:,.0f} total, ~{best['total_duration_hours']:.0f}h journey"
    )
    await _broadcast(ws, trip_id, "complete", summary)

    return {
        "recommended_transport": {
            "best": best,
            "all_options": scored,
            "recommendation_note": "This is a suggestion; all options are shown in the UI.",
        }
    }


def _build_combinations(legs: list[dict], pref: str) -> list[dict]:
    """
    For each main leg (non-local-hop), enumerate its top options and build
    a total-cost/duration summary. Combines with fixed first/last-mile costs.
    """
    if not legs:
        return []

    # Identify fixed legs (local hops) and variable main legs
    local_legs = [l for l in legs if l.get("mode") in ("auto/cab", "auto", "cab")]
    main_legs = [l for l in legs if l.get("mode") not in ("auto/cab", "auto", "cab")]

    local_cost = sum(l.get("total_cost", 150) for l in local_legs)
    local_duration = sum(l.get("duration_hours") or 0.75 for l in local_legs)

    combinations = []
    if not main_legs:
        return [{
            "summary": "Local transport only",
            "total_cost": local_cost,
            "total_duration_hours": local_duration,
            "legs": local_legs,
        }]

    # For simplicity, build combinations from the first main leg's options
    # (multi-leg combos with full cartesian product would be a v2 enhancement)
    main_leg = main_legs[0]
    for opt in (main_leg.get("options") or [])[:3]:
        mode = opt.get("operator") or opt.get("train_name") or opt.get("airline") or "Transport"
        cost = (opt.get("total_cost") or opt.get("price_per_person") or 0) + local_cost
        duration = (opt.get("duration_hours") or 0) + local_duration
        combinations.append({
            "summary": f"{mode}",
            "total_cost": cost,
            "total_duration_hours": duration,
            "main_option": opt,
            "legs": legs,
        })

    return combinations or [{
        "summary": "Estimated route",
        "total_cost": local_cost + 1000,
        "total_duration_hours": local_duration + 10,
        "legs": legs,
    }]


def _score_combo(combo: dict, budget: float, pref: str) -> float:
    """
    Lower score = better. Weighs cost (within budget), duration, and preference.
    """
    cost = combo.get("total_cost", 0)
    duration = combo.get("total_duration_hours", 0)

    # Penalise going over budget
    over_budget_penalty = max(0, (cost - budget) / budget) * 1000

    # Preference bonus: favour the right mode
    pref_bonus = 0.0
    summary = combo.get("summary", "").lower()
    if pref == "train" and "railway" in summary or "express" in summary or "rajdhani" in summary:
        pref_bonus = -200
    elif pref == "flight" and "airlines" in summary or "indigo" in summary or "air" in summary:
        pref_bonus = -200
    elif pref == "bus" and "roadways" in summary or "bus" in summary:
        pref_bonus = -200

    return cost * 0.5 + duration * 10 + over_budget_penalty + pref_bonus


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Transport Comparison",
            "status": status,
            "summary": summary,
        })
