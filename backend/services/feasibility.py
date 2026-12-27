"""
services/feasibility.py — Rule-based transport mode feasibility service.

Validates whether a user's selected transport mode preference (Train, Bus, Flight, Any)
is feasible for the parsed trip route BEFORE running the full pipeline.

Feasibility Matrix:
  - Train + is_international = True  → INFEASIBLE (no rail connection)
  - Bus + is_international = True    → INFEASIBLE (no direct road connection)
  - Flight + is_international = True → FEASIBLE
  - Train / Bus / Flight + is_international = False → FEASIBLE
  - Any + any destination           → FEASIBLE
"""

import logging

logger = logging.getLogger(__name__)


def check_transport_feasibility(
    transport_preference: str | None,
    is_international: bool,
    origin: str | None,
    destination: str | None,
) -> dict:
    """
    Checks if transport_preference is valid for origin → destination.
    Instant, zero LLM / browser call.
    """
    pref = (transport_preference or "any").lower().strip()
    orig = origin or "Origin"
    dest = destination or "Destination"

    if is_international and pref in ("train", "bus"):
        mode_label = "Train" if pref == "train" else "Bus"
        connection_type = "no rail connection" if pref == "train" else "no direct road connection"
        reason = (
            f"{mode_label} travel isn't available for this route ({orig} → {dest} "
            f"is an international journey with {connection_type}). "
            f"We can plan this trip using Flight instead — the best available option for this route."
        )
        logger.info(
            f"[FeasibilityCheck] INFEASIBLE: {mode_label} requested for international trip "
            f"{orig} → {dest}"
        )
        return {
            "is_feasible": False,
            "selected_mode": pref,
            "suggested_mode": "flight",
            "reason": reason,
            "origin": orig,
            "destination": dest,
        }

    logger.info(
        f"[FeasibilityCheck] FEASIBLE: mode='{pref}' is_international={is_international} "
        f"for {orig} → {dest}"
    )
    return {
        "is_feasible": True,
        "selected_mode": pref,
        "suggested_mode": pref,
        "reason": None,
        "origin": orig,
        "destination": dest,
    }
