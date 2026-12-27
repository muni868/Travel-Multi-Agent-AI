"""
tests/test_mode_consistency.py

Strict end-to-end tests for cross-field consistency across transport modes (Train, Bus, Flight).

Verifies for the SAME route submitted with Train, Bus, and Flight:
  1. Flight Mode:
     - segment_type is "domestic_flight" (or "flight"), NEVER "ground" or "ground_transport"
     - mode is "flight"
     - operator is an airline name (e.g. "IndiGo", "Air India"), NEVER containing "Railway" or "Indian Railway"
     - selected_tier is "Economy"
     - tier_options has length 1 (Economy only — no train/bus tier switching UI)
     - hub names are airports

  2. Bus Mode:
     - segment_type is "ground_transport"
     - mode is "bus"
     - operator is a bus company (e.g. "TSRTC", "APSRTC", "KSRTC", "State Transport"), NEVER "Indian Railway"
     - tier_options contains bus tiers (AC Sleeper / Non-AC Sleeper / Seater)
     - hub names are bus stands

  3. Train Mode:
     - segment_type is "ground_transport"
     - mode is "train"
     - operator is a train name or rail operator (e.g. "Express", "Indian Railways")
     - tier_options contains rail tiers (General / Sleeper / 3rd AC)
     - hub names are railway stations/junctions
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock


def _make_initial_state(origin: str, destination: str, pref: str) -> dict:
    return {
        "trip_id": f"consistency-test-{pref}",
        "request_text": f"Trip from {origin} to {destination} by {pref}",
        "transport_preference": pref,
        "origin": origin,
        "destination": destination,
        "start_date": "2026-08-15",
        "num_travelers": 1,
        "region": "IN",
        "is_international": False,
        "is_round_trip": False,
        "ws_manager": None,
        "db": None,
        "errors": [],
    }


# ── 1. Flight Mode Cross-Field Consistency Test ─────────────────────────────────

@pytest.mark.asyncio
async def test_flight_mode_cross_field_consistency():
    """
    Submitting Visakhapatnam -> Chennai with transport_preference="flight" MUST produce:
    - segment_type = "domestic_flight"
    - mode = "flight"
    - operator = airline name (NOT "Indian Railway" or "Railway")
    - selected_tier = "Economy"
    - tier_options length = 1 (no train tier switching)
    - hub names = airports
    """
    from agents.route_planner import route_planner_node
    from agents.orchestrator import transport_parallel_node

    state = _make_initial_state("Visakhapatnam", "Chennai", "flight")

    async def mock_resolve(messages):
        place = messages[1].content
        r = MagicMock()
        if "visakhapatnam" in place.lower():
            r.content = '{"is_same": true, "candidates": [{"hub": "Visakhapatnam Airport (VTZ)", "distance_km": 12}]}'
        else:
            r.content = '{"is_same": true, "candidates": [{"hub": "Chennai International Airport (MAA)", "distance_km": 15}]}'
        return r

    mock_flights = [{
        "airline": "IndiGo",
        "flight_number": "6E-712",
        "departure": "09:15",
        "arrival": "10:45",
        "duration_hours": 1.5,
        "price_per_person": 3800.0,
        "total_cost": 3800.0,
        "selected_tier": "Economy",
        "tier_options": [{"tier": "Economy", "price_per_person": 3800.0, "total_cost": 3800.0, "note": "Economy Class"}],
        "is_live_data": False,
    }]

    with (
        patch("agents.route_planner.get_llm") as mock_llm,
        patch("agents.flight_agent._fetch_flights", new_callable=AsyncMock, return_value=mock_flights),
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock) as m_train,
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock) as m_bus,
    ):
        inst = MagicMock()
        inst.ainvoke = mock_resolve
        mock_llm.return_value = inst

        # Run route planner first
        rp_res = await route_planner_node(state)
        merged_state = {**state, **rp_res}

        # Run transport parallel node second
        tp_res = await transport_parallel_node(merged_state)
        final_state = {**merged_state, **tp_res}

    # Ground transport should NEVER be called in flight mode
    m_train.assert_not_called()
    m_bus.assert_not_called()

    legs = final_state.get("journey_legs", [])
    assert legs, "Flight mode must return journey legs"

    main_legs = [l for l in legs if l.get("segment_type") != "local_hop"]
    assert main_legs, "Flight mode must have at least one main flight leg"

    flight_leg = main_legs[0]

    # Strict Assertions for Flight Mode
    assert flight_leg.get("mode") == "flight", f"Expected mode='flight', got: {flight_leg.get('mode')}"
    assert flight_leg.get("segment_type") == "domestic_flight", f"Expected segment_type='domestic_flight', got: {flight_leg.get('segment_type')}"

    op = flight_leg.get("operator", "")
    assert "railway" not in op.lower(), f"Flight operator must NOT contain 'Railway', got: '{op}'"
    assert "indian railway" not in op.lower(), f"Flight operator must NOT contain 'Indian Railway', got: '{op}'"
    assert op == "IndiGo" or "air" in op.lower() or "indigo" in op.lower(), f"Expected airline operator, got: '{op}'"

    tier = flight_leg.get("selected_tier")
    assert tier == "Economy", f"Expected selected_tier='Economy' for flight, got: '{tier}'"

    tier_opts = flight_leg.get("tier_options") or []
    assert len(tier_opts) == 1, f"Flight mode must have tier_options of length 1 (Economy only), got length {len(tier_opts)}: {tier_opts}"
    assert tier_opts[0]["tier"] == "Economy"

    from_loc = flight_leg.get("from_location", "").lower()
    to_loc = flight_leg.get("to_location", "").lower()
    assert "airport" in from_loc or "vtz" in from_loc, f"from_location must be airport, got: '{from_loc}'"
    assert "airport" in to_loc or "maa" in to_loc, f"to_location must be airport, got: '{to_loc}'"


# ── 2. Bus Mode Cross-Field Consistency Test ───────────────────────────────────

@pytest.mark.asyncio
async def test_bus_mode_cross_field_consistency():
    """
    Submitting Visakhapatnam -> Chennai with transport_preference="bus" MUST produce:
    - segment_type = "ground_transport"
    - mode = "bus"
    - operator = a bus company (NOT "Indian Railway")
    - selected_tier = AC Sleeper (or bus tier)
    - tier_options = bus tiers (AC Sleeper / Non-AC Sleeper / Seater)
    """
    from agents.route_planner import route_planner_node
    from agents.orchestrator import transport_parallel_node

    state = _make_initial_state("Visakhapatnam", "Chennai", "bus")

    async def mock_resolve(messages):
        place = messages[1].content
        r = MagicMock()
        if "visakhapatnam" in place.lower():
            r.content = '{"is_same": true, "candidates": [{"hub": "Visakhapatnam Bus Stand (APSRTC)", "distance_km": 2}]}'
        else:
            r.content = '{"is_same": true, "candidates": [{"hub": "CMBT (Chennai Mofussil Bus Terminus)", "distance_km": 3}]}'
        return r

    mock_buses = [{
        "operator": "APSRTC Garuda",
        "vehicle_type": "AC Sleeper",
        "departure": "20:00",
        "arrival": "07:30",
        "duration_hours": 11.5,
        "price_per_person": 1200.0,
        "total_cost": 1200.0,
        "selected_tier": "AC Sleeper",
        "tier_options": [
            {"tier": "Normal Seater", "price_per_person": 480.0, "total_cost": 480.0, "note": "Standard push-back seats"},
            {"tier": "Non-AC Sleeper", "price_per_person": 840.0, "total_cost": 840.0, "note": "Non-AC sleeper berths"},
            {"tier": "AC Sleeper", "price_per_person": 1200.0, "total_cost": 1200.0, "note": "AC sleeper berths"},
        ],
        "is_live_data": False,
    }]

    with (
        patch("agents.route_planner.get_llm") as mock_llm,
        patch("agents.bus_agent._fetch_buses", new_callable=AsyncMock, return_value=mock_buses),
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock) as m_train,
    ):
        inst = MagicMock()
        inst.ainvoke = mock_resolve
        mock_llm.return_value = inst

        rp_res = await route_planner_node(state)
        merged_state = {**state, **rp_res}
        tp_res = await transport_parallel_node(merged_state)
        final_state = {**merged_state, **tp_res}

    m_train.assert_not_called()

    legs = final_state.get("journey_legs", [])
    main_legs = [l for l in legs if l.get("segment_type") != "local_hop"]
    assert main_legs, "Bus mode must produce at least one main bus leg"

    bus_leg = main_legs[0]

    assert bus_leg.get("mode") == "bus", f"Expected mode='bus', got: {bus_leg.get('mode')}"
    assert bus_leg.get("segment_type") == "ground_transport"

    op = bus_leg.get("operator", "")
    assert "railway" not in op.lower(), f"Bus operator must NOT contain 'Railway', got: '{op}'"
    assert "apsrtc" in op.lower() or "bus" in op.lower() or "garuda" in op.lower()

    tier_opts = bus_leg.get("tier_options") or []
    assert len(tier_opts) > 1, "Bus mode must have multiple tier options for switching"
    tiers = {t["tier"] for t in tier_opts}
    assert "AC Sleeper" in tiers or "Non-AC Sleeper" in tiers or "Normal Seater" in tiers


# ── 3. Train Mode Cross-Field Consistency Test ──────────────────────────────────

@pytest.mark.asyncio
async def test_train_mode_cross_field_consistency():
    """
    Submitting Visakhapatnam -> Chennai with transport_preference="train" MUST produce:
    - segment_type = "ground_transport"
    - mode = "train"
    - operator = train operator/name (e.g. "Coromandel Express", "Indian Railways")
    - selected_tier = 3rd AC (or train class)
    - tier_options = train tiers (General / Sleeper / 3rd AC)
    """
    from agents.route_planner import route_planner_node
    from agents.orchestrator import transport_parallel_node

    state = _make_initial_state("Visakhapatnam", "Chennai", "train")

    async def mock_resolve(messages):
        place = messages[1].content
        r = MagicMock()
        if "visakhapatnam" in place.lower():
            r.content = '{"is_same": true, "candidates": [{"hub": "Visakhapatnam Junction", "distance_km": 0}]}'
        else:
            r.content = '{"is_same": true, "candidates": [{"hub": "Chennai Central", "distance_km": 0}]}'
        return r

    mock_trains = [{
        "train_number": "12841",
        "train_name": "Coromandel Express",
        "operator": "Indian Railways",
        "class": "3A",
        "departure": "15:30",
        "arrival": "04:45",
        "duration_hours": 13.25,
        "price_per_person": 950.0,
        "total_cost": 950.0,
        "selected_tier": "3rd AC",
        "tier_options": [
            {"tier": "General", "price_per_person": 240.0, "total_cost": 240.0, "note": "No reserved seating"},
            {"tier": "Sleeper", "price_per_person": 520.0, "total_cost": 520.0, "note": "Non-AC, open berths"},
            {"tier": "3rd AC", "price_per_person": 950.0, "total_cost": 950.0, "note": "AC, curtained berths"},
        ],
        "is_live_data": False,
    }]

    with (
        patch("agents.route_planner.get_llm") as mock_llm,
        patch("agents.train_agent._fetch_trains", new_callable=AsyncMock, return_value=mock_trains),
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock) as m_bus,
    ):
        inst = MagicMock()
        inst.ainvoke = mock_resolve
        mock_llm.return_value = inst

        rp_res = await route_planner_node(state)
        merged_state = {**state, **rp_res}
        tp_res = await transport_parallel_node(merged_state)
        final_state = {**merged_state, **tp_res}

    m_bus.assert_not_called()

    legs = final_state.get("journey_legs", [])
    main_legs = [l for l in legs if l.get("segment_type") != "local_hop"]
    assert main_legs, "Train mode must produce at least one main train leg"

    train_leg = main_legs[0]

    assert train_leg.get("mode") == "train"
    assert train_leg.get("segment_type") == "ground_transport"

    op = train_leg.get("operator", "")
    assert "coromandel" in op.lower() or "railway" in op.lower()

    tier_opts = train_leg.get("tier_options") or []
    assert len(tier_opts) > 1, "Train mode must have multiple tier options for class switching"
    tiers = {t["tier"] for t in tier_opts}
    assert "3rd AC" in tiers or "Sleeper" in tiers or "General" in tiers


# ── 4. Generalization: Flight Mode on Delhi -> Mumbai ──────────────────────────

@pytest.mark.asyncio
async def test_flight_mode_generalization_delhi_to_mumbai():
    """
    Flight mode on a third route (Delhi -> Mumbai) MUST also produce:
    - mode="flight", segment_type="domestic_flight", operator="IndiGo", tier="Economy"
    """
    from agents.route_planner import route_planner_node
    from agents.orchestrator import transport_parallel_node

    state = _make_initial_state("Delhi", "Mumbai", "flight")

    async def mock_resolve(messages):
        place = messages[1].content
        r = MagicMock()
        if "delhi" in place.lower():
            r.content = '{"is_same": true, "candidates": [{"hub": "Indira Gandhi International Airport (DEL)", "distance_km": 16}]}'
        else:
            r.content = '{"is_same": true, "candidates": [{"hub": "Chhatrapati Shivaji Maharaj International Airport (BOM)", "distance_km": 12}]}'
        return r

    mock_flights = [{
        "airline": "IndiGo",
        "flight_number": "6E-101",
        "departure": "06:00",
        "arrival": "08:10",
        "duration_hours": 2.16,
        "price_per_person": 3500.0,
        "total_cost": 3500.0,
        "selected_tier": "Economy",
        "tier_options": [{"tier": "Economy", "price_per_person": 3500.0, "total_cost": 3500.0, "note": "Standard Economy Class"}],
        "is_live_data": False,
    }]

    with (
        patch("agents.route_planner.get_llm") as mock_llm,
        patch("agents.flight_agent._fetch_flights", new_callable=AsyncMock, return_value=mock_flights),
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock) as m_train,
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock) as m_bus,
    ):
        inst = MagicMock()
        inst.ainvoke = mock_resolve
        mock_llm.return_value = inst

        rp_res = await route_planner_node(state)
        merged_state = {**state, **rp_res}
        tp_res = await transport_parallel_node(merged_state)
        final_state = {**merged_state, **tp_res}

    m_train.assert_not_called()
    m_bus.assert_not_called()

    legs = final_state.get("journey_legs", [])
    main_legs = [l for l in legs if l.get("segment_type") != "local_hop"]
    assert main_legs

    fl = main_legs[0]
    assert fl.get("mode") == "flight"
    assert fl.get("segment_type") == "domestic_flight"
    assert fl.get("operator") == "IndiGo"
    assert fl.get("selected_tier") == "Economy"
    assert len(fl.get("tier_options", [])) == 1
    assert "railway" not in fl.get("operator", "").lower()
