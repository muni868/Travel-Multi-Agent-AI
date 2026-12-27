"""
tests/test_bus_mode_hub_resolution.py

Tests for mode-aware hub resolution and bus-specific journey leg correctness.

Verifies:
  (a) transport_preference="bus" -> journey_legs never use railway-station-style
      hub names ("Junction", "Railway Station").
  (b) transport_preference="bus" -> journey legs show bus operators (APSRTC, TSRTC, etc.)
  (c) Hub names for Bus mode contain bus-stand terms (MGBS, JBS, PNBS, CMBT, etc.)
  (d) transport_preference="train" -> hub names still contain Junction/Station (regression guard).
  (e) _evaluate_candidate_connectivity skips train fetch in bus mode and vice versa.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock


# ── Term sets ───────────────────────────────────────────────────────────────────

_BUS_TERMS = {
    "bus station", "bus stand", "bus terminus", "terminus",
    "mgbs", "jbs", "pnbs", "cmbt", "kbs", "isbt",
    "garuda", "volvo",
}
_RAIL_TERMS = {
    "junction", "railway station", "central", "egmore",
    "yesvantpur", "deccan", "nampally",
}
_BUS_OPERATORS = {
    "apsrtc", "tsrtc", "ksrtc", "tnstc", "state transport",
    "garuda", "rajdhani", "airavat", "srs", "volvo",
}


def _hub_is_bus_stand(name: str) -> bool:
    n = name.lower()
    return any(term in n for term in _BUS_TERMS)


def _hub_is_railway(name: str) -> bool:
    n = name.lower()
    return any(term in n for term in _RAIL_TERMS)


def _operator_is_bus(operator: str) -> bool:
    op = (operator or "").lower()
    return any(term in op for term in _BUS_OPERATORS)


def _make_state(origin: str, destination: str, pref: str = "bus") -> dict:
    return {
        "trip_id": "hub-test-001",
        "origin": origin,
        "destination": destination,
        "is_international": False,
        "transport_preference": pref,
        "hub_origin": None,
        "hub_destination": None,
        "start_date": "2026-08-15",
        "num_travelers": 1,
        "region": "IN",
        "is_round_trip": False,
        "ws_manager": None,
        "db": None,
        "errors": [],
    }


# ── Hub resolution prompt selection ─────────────────────────────────────────────

def test_get_hub_prompt_bus_returns_bus_prompt():
    """Bus mode must get the bus-specific prompt (mentioning bus terminals/stands)."""
    from agents.route_planner import _get_hub_prompt, _BUS_HUB_RESOLUTION_PROMPT
    result = _get_hub_prompt("bus")
    # Must be the exact bus prompt object
    assert result is _BUS_HUB_RESOLUTION_PROMPT
    # Must describe bus terminals as the primary hub type
    assert "bus terminal" in result.lower() or "bus stand" in result.lower()
    # The bus prompt's first section must mention bus terminals as what to RETURN
    # (It may mention "not railway junctions" as an exclusion, which is fine)
    assert "return bus terminals" in result.lower() or "return a ranked list of" in result.lower()


def test_get_hub_prompt_train_returns_train_prompt():
    """Train mode must get the train-specific prompt (describing railway stations)."""
    from agents.route_planner import _get_hub_prompt, _TRAIN_HUB_RESOLUTION_PROMPT
    result = _get_hub_prompt("train")
    assert result is _TRAIN_HUB_RESOLUTION_PROMPT
    # The train prompt must describe railway stations as primary hub type
    assert "railway station" in result.lower() or "junction" in result.lower()
    # Crucially it must NOT say to return bus stands as the hub type
    assert "return bus terminals" not in result.lower()
    assert "return a ranked list of 2 to 3 candidate bus stands" not in result.lower()


def test_get_hub_prompt_flight_returns_flight_prompt():
    """Flight mode must get the airport-specific prompt."""
    from agents.route_planner import _get_hub_prompt, _FLIGHT_HUB_RESOLUTION_PROMPT
    result = _get_hub_prompt("flight")
    assert result is _FLIGHT_HUB_RESOLUTION_PROMPT
    # The flight prompt must describe airports as primary hub type
    assert "airport" in result.lower()
    # Must not return bus stands or railway stations as primary
    assert "return bus terminals" not in result.lower()
    assert "return railway stations" not in result.lower()


def test_get_hub_prompt_any_defaults_to_train_prompt():
    from agents.route_planner import _get_hub_prompt, _TRAIN_HUB_RESOLUTION_PROMPT
    assert _get_hub_prompt("any") is _TRAIN_HUB_RESOLUTION_PROMPT


def test_prompts_are_distinct():
    """All three mode prompts must be different objects with different content."""
    from agents.route_planner import _get_hub_prompt
    bus_p = _get_hub_prompt("bus")
    train_p = _get_hub_prompt("train")
    flight_p = _get_hub_prompt("flight")
    assert bus_p is not train_p
    assert bus_p is not flight_p
    assert train_p is not flight_p


# ── _resolve_hub_candidates uses correct prompt ──────────────────────────────────

@pytest.mark.asyncio
async def test_resolve_hub_candidates_bus_sends_bus_prompt():
    """Bus mode must invoke the LLM with the bus-specific prompt (mentions bus terminals)."""
    from agents.route_planner import _resolve_hub_candidates

    captured_system = []

    async def mock_ainvoke(messages):
        captured_system.append(messages[0].content)
        r = MagicMock()
        r.content = '{"is_same": true, "candidates": [{"hub": "MGBS (Mahatma Gandhi Bus Station)", "distance_km": 0}]}'
        return r

    with patch("agents.route_planner.get_llm") as mock_llm:
        inst = MagicMock()
        inst.ainvoke = mock_ainvoke
        mock_llm.return_value = inst
        candidates, _ = await _resolve_hub_candidates("Hyderabad", "bus")

    assert captured_system, "LLM must be invoked"
    prompt_used = captured_system[0].lower()
    # The bus prompt must mention bus terminals/stands as primary hub type
    assert "bus terminal" in prompt_used or "bus stand" in prompt_used, (
        f"Bus prompt must mention bus terminals. Snippet: {captured_system[0][:300]}"
    )
    # The bus prompt must NOT instruct to return railway stations as primary
    assert "return railway stations" not in prompt_used
    # Result must use a bus stand name
    assert candidates[0]["hub"] == "MGBS (Mahatma Gandhi Bus Station)"


@pytest.mark.asyncio
async def test_resolve_hub_candidates_train_sends_train_prompt():
    """Train mode must invoke the LLM with the train-specific prompt (mentions railway stations)."""
    from agents.route_planner import _resolve_hub_candidates

    captured_system = []

    async def mock_ainvoke(messages):
        captured_system.append(messages[0].content)
        r = MagicMock()
        r.content = '{"is_same": true, "candidates": [{"hub": "Secunderabad Junction", "distance_km": 0}]}'
        return r

    with patch("agents.route_planner.get_llm") as mock_llm:
        inst = MagicMock()
        inst.ainvoke = mock_ainvoke
        mock_llm.return_value = inst
        candidates, _ = await _resolve_hub_candidates("Hyderabad", "train")

    prompt_used = captured_system[0].lower()
    assert "railway station" in prompt_used or "junction" in prompt_used
    # The train prompt must NOT instruct to return bus stands as primary
    assert "return bus terminals" not in prompt_used
    assert "return a ranked list of 2 to 3 candidate bus stands" not in prompt_used
    assert "secunderabad junction" in candidates[0]["hub"].lower()


# ── _evaluate_candidate_connectivity mode filtering ──────────────────────────────

@pytest.mark.asyncio
async def test_evaluate_connectivity_bus_mode_never_calls_trains():
    """Bus mode must only call fetch_buses_for_leg, never fetch_trains_for_leg."""
    from agents.route_planner import _evaluate_candidate_connectivity

    mock_buses = [{"operator": "TSRTC Garuda Plus", "price_per_person": 850}]

    with (
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock) as m_train,
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock, return_value=mock_buses),
    ):
        orig = [{"hub": "MGBS (Mahatma Gandhi Bus Station)", "distance_km": 0}]
        dest = [{"hub": "Pandit Nehru Bus Station (PNBS)", "distance_km": 0}]
        trains, buses, o_hub, d_hub = await _evaluate_candidate_connectivity(
            orig, dest, "2026-08-15", 1, "IN", "bus"
        )

    m_train.assert_not_called()
    assert buses == mock_buses
    assert trains == []


@pytest.mark.asyncio
async def test_evaluate_connectivity_train_mode_never_calls_buses():
    """Train mode must only call fetch_trains_for_leg, never fetch_buses_for_leg."""
    from agents.route_planner import _evaluate_candidate_connectivity

    mock_trains = [{"operator": "Indian Railways", "price_per_person": 950}]

    with (
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock, return_value=mock_trains),
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock) as m_bus,
    ):
        orig = [{"hub": "Secunderabad Junction", "distance_km": 0}]
        dest = [{"hub": "Vijayawada Junction", "distance_km": 0}]
        trains, buses, o_hub, d_hub = await _evaluate_candidate_connectivity(
            orig, dest, "2026-08-15", 1, "IN", "train"
        )

    m_bus.assert_not_called()
    assert trains == mock_trains
    assert buses == []


# ── End-to-end: Hyderabad → Vijayawada in Bus mode ──────────────────────────────

@pytest.mark.asyncio
async def test_bus_mode_hyderabad_vijayawada_produces_bus_stand_hubs():
    """Bus mode Hyderabad→Vijayawada must produce bus stand hubs, bus operators, and bus tiers."""
    from agents.route_planner import route_planner_node
    from services.mock_data import get_mock_buses

    state = _make_state("Hyderabad", "Vijayawada", "bus")

    async def mock_resolve(messages):
        place = messages[1].content
        r = MagicMock()
        if "hyderabad" in place.lower():
            r.content = '{"is_same": true, "candidates": [{"hub": "MGBS (Mahatma Gandhi Bus Station)", "distance_km": 0}, {"hub": "Jubilee Bus Station (JBS)", "distance_km": 4}]}'
        else:
            r.content = '{"is_same": true, "candidates": [{"hub": "Pandit Nehru Bus Station (PNBS)", "distance_km": 0}]}'
        return r

    bus_opts = get_mock_buses("MGBS (Mahatma Gandhi Bus Station)", "Pandit Nehru Bus Station (PNBS)", 1)

    with (
        patch("agents.route_planner.get_llm") as mock_llm,
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock, return_value=[]) as m_train,
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock, return_value=bus_opts),
    ):
        inst = MagicMock()
        inst.ainvoke = mock_resolve
        mock_llm.return_value = inst
        result = await route_planner_node(state)

    # Trains must never be fetched in bus mode
    m_train.assert_not_called()

    hub_origin = result.get("hub_origin", "")
    hub_destination = result.get("hub_destination", "")
    legs = result.get("journey_legs", [])

    # Hub names must be bus stands, not railway junctions
    assert _hub_is_bus_stand(hub_origin), f"hub_origin must be a bus stand, got: '{hub_origin}'"
    assert _hub_is_bus_stand(hub_destination), f"hub_destination must be a bus stand, got: '{hub_destination}'"
    assert not _hub_is_railway(hub_origin), f"hub_origin must NOT be a railway junction, got: '{hub_origin}'"
    assert not _hub_is_railway(hub_destination), f"hub_destination must NOT be a railway junction, got: '{hub_destination}'"

    # Must have journey legs
    assert legs, "Bus mode must produce journey legs"

    # Main transport leg must have bus operator
    main_legs = [l for l in legs if l.get("mode") not in ("auto/cab", "auto", "cab")]
    assert main_legs, "Must have at least one non-local main leg"

    operator = (main_legs[0].get("operator") or "").lower()
    assert _operator_is_bus(operator), f"Main leg operator must be a bus operator, got: '{operator}'"

    # Must have correct bus tier_options
    tier_opts = main_legs[0].get("tier_options") or []
    assert tier_opts, "Bus leg must have tier_options"
    tier_names = {t["tier"].lower() for t in tier_opts}
    bus_tiers = {"ac sleeper", "non-ac sleeper", "normal seater"}
    assert tier_names & bus_tiers, f"Must have bus tiers (AC Sleeper etc), got: {tier_names}"


# ── Regression: Train mode still uses railway junction names ────────────────────

@pytest.mark.asyncio
async def test_train_mode_still_uses_railway_junction_names():
    """Train mode regression guard: hub names must still be railway junctions."""
    from agents.route_planner import route_planner_node
    from services.mock_data import get_mock_trains

    state = _make_state("Hyderabad", "Vijayawada", "train")

    async def mock_resolve(messages):
        place = messages[1].content
        r = MagicMock()
        if "hyderabad" in place.lower():
            r.content = '{"is_same": true, "candidates": [{"hub": "Secunderabad Junction", "distance_km": 0}]}'
        else:
            r.content = '{"is_same": true, "candidates": [{"hub": "Vijayawada Junction", "distance_km": 0}]}'
        return r

    train_opts = get_mock_trains("Secunderabad Junction", "Vijayawada Junction", 1)

    with (
        patch("agents.route_planner.get_llm") as mock_llm,
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock, return_value=train_opts),
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock, return_value=[]) as m_bus,
    ):
        inst = MagicMock()
        inst.ainvoke = mock_resolve
        mock_llm.return_value = inst
        result = await route_planner_node(state)

    # Buses must never be fetched in train mode
    m_bus.assert_not_called()

    hub_origin = result.get("hub_origin", "")
    hub_destination = result.get("hub_destination", "")

    assert _hub_is_railway(hub_origin), f"Train mode hub_origin must be a railway station, got: '{hub_origin}'"
    assert _hub_is_railway(hub_destination), f"Train mode hub_destination must be a railway station, got: '{hub_destination}'"


# ── Critical: Bus mode hub names must never contain 'Junction' ─────────────────

@pytest.mark.asyncio
async def test_bus_mode_hub_names_never_contain_junction_term():
    """Chennai→Bangalore in bus mode must not produce Junction hub names."""
    from agents.route_planner import route_planner_node
    from services.mock_data import get_mock_buses

    state = _make_state("Chennai", "Bangalore", "bus")

    async def mock_resolve(messages):
        place = messages[1].content
        r = MagicMock()
        if "chennai" in place.lower():
            r.content = '{"is_same": true, "candidates": [{"hub": "CMBT (Chennai Mofussil Bus Terminus)", "distance_km": 0}]}'
        else:
            r.content = '{"is_same": true, "candidates": [{"hub": "Kempegowda Bus Station (KBS)", "distance_km": 0}]}'
        return r

    bus_opts = get_mock_buses("CMBT (Chennai Mofussil Bus Terminus)", "Kempegowda Bus Station (KBS)", 1)

    with (
        patch("agents.route_planner.get_llm") as mock_llm,
        patch("agents.route_planner.fetch_trains_for_leg", new_callable=AsyncMock, return_value=[]),
        patch("agents.route_planner.fetch_buses_for_leg", new_callable=AsyncMock, return_value=bus_opts),
    ):
        inst = MagicMock()
        inst.ainvoke = mock_resolve
        mock_llm.return_value = inst
        result = await route_planner_node(state)

    hub_origin = result.get("hub_origin", "")
    hub_destination = result.get("hub_destination", "")

    # The critical assertion from the bug report: no "Junction" in bus mode
    assert "junction" not in hub_origin.lower(), (
        f"Bus mode hub_origin must NOT contain 'Junction', got: '{hub_origin}'"
    )
    assert "junction" not in hub_destination.lower(), (
        f"Bus mode hub_destination must NOT contain 'Junction', got: '{hub_destination}'"
    )
    assert "railway station" not in hub_origin.lower()
    assert "railway station" not in hub_destination.lower()
