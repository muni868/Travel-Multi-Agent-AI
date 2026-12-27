"""
tests/test_international_routing.py — Phase 2B: International routing correctness.

Verifies:
1. Parser correctly detects Hyderabad→Michigan as international (hard-coded rule safeguard).
2. transport_parallel_node routes ONLY to International Flight + Last-Mile agents.
3. No train_agent or bus_agent executes for international trips.
4. journey_legs contain only international_flight / ground_transport segment types — never train/bus.
5. train_agent and bus_agent hard-safeguard returns empty immediately when is_international=True.
"""

import pytest
from unittest.mock import AsyncMock, patch


# ── Helpers ────────────────────────────────────────────────────────────────────

def _make_state(is_international=True, origin="Hyderabad", destination="Michigan"):
    return {
        "trip_id": "test-intl-001",
        "origin": origin,
        "destination": destination,
        "origin_country": "India",
        "destination_country": "United States",
        "is_international": is_international,
        "region": "US",
        "start_date": "2026-08-10",
        "num_travelers": 1,
        "budget_total": 100000.0,
        "budget_was_specified": True,
        "is_round_trip": False,
        "transport_preference": "flight",
        "hub_origin": origin,
        "hub_destination": destination,
        "ws_manager": None,
        "db": None,
        "journey_legs": [],
        "international_flight_options": None,
        "last_mile_options": None,
        "landing_city": None,
        "landing_airport": None,
        "errors": [],
    }


# ── Test 1: Parser hard-coded detection ───────────────────────────────────────

def test_parser_detects_michigan_as_international():
    """_apply_defaults must set is_international=True for Hyderabad→Michigan
    even if the LLM omits destination_country or sets it incorrectly."""
    from agents.parser import _apply_defaults

    parsed = {
        "origin": "Hyderabad",
        "destination": "Michigan",
        "origin_country": "India",
        "destination_country": None,   # LLM omitted — the common failure mode
        "is_international": False,     # LLM set this wrong
        "region": "IN",
        "country": None,
        "start_date": "2026-08-10",
        "duration_days": 5,
        "num_travelers": 1,
        "budget_total": 100000.0,
        "budget_was_specified": True,
        "is_round_trip": False,
        "transport_preference": "flight",
        "interests": ["sightseeing"],
    }
    result = _apply_defaults(parsed, "2026-08-10")

    assert result["is_international"] is True, (
        f"Expected is_international=True for Hyderabad→Michigan but got {result['is_international']}. "
        f"destination_country={result.get('destination_country')} region={result.get('region')}"
    )
    assert result["region"] == "US", f"Expected region=US for Michigan, got {result['region']}"
    assert result["destination_country"] == "United States", (
        f"Expected destination_country='United States', got {result.get('destination_country')}"
    )


def test_parser_detects_london_as_international():
    from agents.parser import _apply_defaults
    parsed = {
        "origin": "Mumbai", "destination": "London",
        "origin_country": "India", "destination_country": None,
        "is_international": False, "region": "IN",
        "start_date": "2026-08-10", "duration_days": 7,
        "num_travelers": 1, "budget_total": None, "budget_was_specified": False,
        "is_round_trip": False, "transport_preference": "any", "interests": [],
    }
    result = _apply_defaults(parsed, "2026-08-10")
    assert result["is_international"] is True
    assert result["region"] == "EU"


def test_parser_domestic_trip_stays_domestic():
    from agents.parser import _apply_defaults
    parsed = {
        "origin": "Delhi", "destination": "Mumbai",
        "origin_country": "India", "destination_country": "India",
        "is_international": False, "region": "IN",
        "start_date": "2026-08-10", "duration_days": 3,
        "num_travelers": 2, "budget_total": 20000.0, "budget_was_specified": True,
        "is_round_trip": False, "transport_preference": "train", "interests": [],
    }
    result = _apply_defaults(parsed, "2026-08-10")
    assert result["is_international"] is False
    assert result["region"] == "IN"


# ── Test 2: Train Agent safeguard ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_train_agent_blocks_international():
    from agents.train_agent import train_agent_node
    state = _make_state(is_international=True)
    with patch("agents.train_agent.browser_fetch") as mock_bf:
        result = await train_agent_node(state)
    assert result["train_options"] == [], (
        f"Train agent returned non-empty options for international trip: {result['train_options']}"
    )
    mock_bf.fetch_trains.assert_not_called()


# ── Test 3: Bus Agent safeguard ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_bus_agent_blocks_international():
    from agents.bus_agent import bus_agent_node
    state = _make_state(is_international=True)
    with patch("agents.bus_agent.browser_fetch") as mock_bf:
        result = await bus_agent_node(state)
    assert result["bus_options"] == [], (
        f"Bus agent returned non-empty options for international trip: {result['bus_options']}"
    )
    mock_bf.fetch_buses.assert_not_called()


# ── Test 4: Route Planner no-op for international ─────────────────────────────

@pytest.mark.asyncio
async def test_route_planner_passes_through_for_international():
    from agents.route_planner import route_planner_node
    state = _make_state(is_international=True)
    with patch("agents.route_planner._resolve_hub_candidates") as mock_hub:
        result = await route_planner_node(state)
    mock_hub.assert_not_called()
    assert result["hub_origin"] == "Hyderabad"
    assert result["hub_destination"] == "Michigan"
    assert result["journey_legs"] == []


# ── Test 5: transport_parallel_node routes correctly ─────────────────────────

@pytest.mark.asyncio
async def test_transport_parallel_routes_international_only():
    """For international trips, transport_parallel_node must call intl+last_mile agents
    and must NOT call train_agent or bus_agent."""
    from agents.orchestrator import transport_parallel_node
    from services.mock_data import get_mock_international_flights, get_mock_last_mile

    state = _make_state(is_international=True)

    mock_intl_result = {
        "international_flight_options": get_mock_international_flights("Hyderabad", "Michigan", 1),
        "landing_city": "Chicago",
        "landing_airport": "Chicago O'Hare (ORD)",
    }
    mock_last_mile_result = {
        "last_mile_options": get_mock_last_mile("Chicago", "Michigan", 1, "United States"),
    }

    train_call_count = 0
    bus_call_count = 0

    async def fake_intl(s):
        return mock_intl_result

    async def fake_lm(s):
        return mock_last_mile_result

    async def fake_train(s):
        nonlocal train_call_count
        train_call_count += 1
        return {"train_options": []}

    async def fake_bus(s):
        nonlocal bus_call_count
        bus_call_count += 1
        return {"bus_options": []}

    with (
        patch("agents.orchestrator.international_flight_agent_node", side_effect=fake_intl) as mock_intl_patch,
        patch("agents.orchestrator.last_mile_agent_node", side_effect=fake_lm) as mock_lm_patch,
        patch("agents.orchestrator.train_agent_node", side_effect=fake_train),
        patch("agents.orchestrator.bus_agent_node", side_effect=fake_bus),
        patch("agents.orchestrator.flight_agent_node", new_callable=AsyncMock),
    ):
        result = await transport_parallel_node(state)

    assert mock_intl_patch.call_count == 1, "international_flight_agent_node was not called exactly once!"
    assert mock_lm_patch.call_count == 1, "last_mile_agent_node was not called exactly once!"
    assert train_call_count == 0, f"train_agent_node was called {train_call_count} time(s) for international trip!"
    assert bus_call_count == 0, f"bus_agent_node was called {bus_call_count} time(s) for international trip!"

    legs = result.get("journey_legs", [])
    assert len(legs) >= 1, f"Expected at least 1 journey leg, got {len(legs)}"


# ── Test 6: Journey legs have correct segment types ───────────────────────────

@pytest.mark.asyncio
async def test_international_journey_legs_have_correct_segment_types():
    from agents.route_planner import _build_international_journey_legs
    from services.mock_data import get_mock_international_flights, get_mock_last_mile

    state = _make_state(is_international=True)
    state["international_flight_options"] = get_mock_international_flights("Hyderabad", "Michigan", 1)
    state["landing_city"] = "Chicago"
    state["last_mile_options"] = get_mock_last_mile("Chicago", "Michigan", 1, "United States")

    legs, hub_orig, hub_dest = await _build_international_journey_legs(state)

    assert len(legs) >= 2, f"Expected at least 2 legs (intl flight + last-mile), got {len(legs)}"

    VALID_TYPES = {"international_flight", "domestic_flight", "ground_transport", None}
    FORBIDDEN_MODES = {"train", "bus"}

    for leg in legs:
        seg_type = leg.get("segment_type")
        mode = (leg.get("mode") or "").lower()
        assert seg_type in VALID_TYPES, (
            f"Invalid segment_type '{seg_type}' in international leg: {leg}"
        )
        assert mode not in FORBIDDEN_MODES, (
            f"Forbidden mode '{mode}' in international journey leg — train/bus must never appear"
        )

    first_leg = legs[0]
    assert first_leg.get("segment_type") == "international_flight", (
        f"First leg must be international_flight, got: {first_leg.get('segment_type')}"
    )
    assert first_leg.get("layovers") is not None, "International flight leg must have layovers"
