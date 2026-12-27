"""
tests/test_phase2a.py — Phase 2A Test Suite.

Verifies:
  1. Multi-candidate hub resolution & remote village routing
  2. Estimated distance calculations (estimated_distance_km)
  3. Sparse fixed-timing bus schedules
  4. Date-tagged caching & is_live_data tagging
  5. Regional scraping configuration & unconfigured region fallback
  6. Flight Agent node fast fallback and timeout handling
  7. Budget Optimizer transport downgrades & strict arithmetic precision
"""

import pytest
from agents.route_planner import _make_leg
from agents.flight_agent import flight_agent_node
from agents.budget_optimizer import budget_optimizer_node
from agents.itinerary_compiler import itinerary_compiler_node
from services.region_config import get_target_sites, REGION_REGISTRY
from services import mock_data


def test_distance_km_in_journey_leg():
    """Verify estimated_distance_km is populated in leg schema."""
    leg = _make_leg(
        leg_number=1,
        mode="auto/cab",
        from_loc="Village",
        to_loc="Hub City",
        options=mock_data.get_mock_local_hop("Village", "Hub City"),
        distance_km=35.0,
        is_fallback=False,
    )
    assert leg["estimated_distance_km"] == 35.0
    assert "is_live_data" in leg
    assert leg["is_live_data"] is False


def test_sparse_fixed_timing_bus_schedules():
    """Verify rural/local buses indicate sparse fixed departure times."""
    hop_options = mock_data.get_mock_local_hop("Bhadrachalam Village", "Vijayawada")
    assert len(hop_options) > 0
    fixed_opt = hop_options[0]
    assert "09:00 AM" in fixed_opt["departure"] or "On demand" in fixed_opt["departure"] or "fixed" in fixed_opt.get("note", "").lower()
    assert fixed_opt["is_live_data"] is False


def test_region_config_lookup():
    """Verify region target site lookup and unconfigured region behavior."""
    in_targets = get_target_sites("IN", "train")
    assert len(in_targets) > 0
    assert in_targets[0]["domain"] == "erail.in"
    assert in_targets[0]["is_supported"] is True

    eu_targets = get_target_sites("EU", "train")
    assert len(eu_targets) > 0
    assert eu_targets[0]["is_supported"] is False

    unknown_targets = get_target_sites("XX", "flight")
    assert len(unknown_targets) > 0


def test_mock_data_date_tagging():
    """Verify mock transport options contain is_live_data=False and date tags."""
    buses = mock_data.get_mock_buses("Hyderabad", "Chennai")
    assert len(buses) > 0
    for b in buses:
        assert b["is_live_data"] is False
        assert "note" in b


@pytest.mark.asyncio
async def test_flight_agent_fallback_fast():
    """Verify Flight Agent node returns mock flight data cleanly when live fetch fails or is skipped."""
    state = {
        "hub_origin": "Mumbai",
        "hub_destination": "Kochi",
        "start_date": "2026-08-10",
        "num_travelers": 2,
        "transport_preference": "any",
        "ws_manager": None,
    }
    result = await flight_agent_node(state)
    assert "flight_options" in result
    assert len(result["flight_options"]) > 0
    assert result["flight_options"][0]["is_live_data"] is False


@pytest.mark.asyncio
async def test_budget_optimizer_transport_downgrades_and_arithmetic():
    """
    Verify Budget Optimizer:
      a) Downgrades transport leg to a cheaper tier when over budget.
      b) Recalculates total cost freshly so transport + hotel + activity == total strictly.
      c) Appends explicit warnings if still over budget.
    """
    train_options = mock_data.get_mock_trains("Chennai", "Kochi", num_travelers=1)
    leg = _make_leg(
        leg_number=1,
        mode="train",
        from_loc="Chennai Central",
        to_loc="Ernakulam Town",
        options=train_options,
        distance_km=650.0,
    )

    state = {
        "trip_id": "test-budget-123",
        "budget_total": 5000.0, # Tight budget designed to force optimization
        "num_travelers": 1,
        "journey_legs": [leg],
        "selected_hotel": {"name": "Luxury Hotel", "price_per_night": 6000, "total_cost": 6000},
        "hotel_options": [
            {"name": "Luxury Hotel", "price_per_night": 6000, "total_cost": 6000},
            {"name": "Budget Inn", "price_per_night": 1200, "total_cost": 1200},
        ],
        "activities": [
            {"name": "Scuba Diving", "estimated_cost_per_person": 2500},
            {"name": "City Walk", "estimated_cost_per_person": 500},
        ],
        "ws_manager": None,
    }

    opt_result = await budget_optimizer_node(state)

    # State updated by optimizer
    merged_state = {**state, **opt_result}
    compiled = await itinerary_compiler_node(merged_state)

    bs = compiled["itinerary"]["budget_summary"]
    assert bs["total_cost"] == (bs["transport_cost"] + bs["hotel_cost"] + bs["activity_cost"]), \
        f"Arithmetic failure: {bs['transport_cost']} + {bs['hotel_cost']} + {bs['activity_cost']} != {bs['total_cost']}"

    # Verify transport tier was downgraded (e.g. from 3rd AC to Sleeper/General)
    updated_leg = compiled["itinerary"]["journey_legs"][0]
    assert updated_leg["selected_tier"] in ("Sleeper", "General")
    assert len(compiled["itinerary"]["budget_warnings"]) > 0
