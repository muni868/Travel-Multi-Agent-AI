"""
tests/test_transport_optimization.py — Transport agent execution optimization tests.

Verifies that when a specific transport mode is selected, ONLY that agent runs:
- Train → only train_agent_node executes
- Bus → only bus_agent_node executes
- Flight → only flight_agent_node executes
- Any → all three agents execute (existing behavior preserved)
- International → unchanged (intl flight + last mile only)

Also verifies that tier_options are still present in single-mode results.
"""
import pytest
from unittest.mock import AsyncMock, patch, call


def _make_state(pref="train", is_international=False):
    return {
        "trip_id": "opt-test-001",
        "origin": "Chennai",
        "destination": "Kerala",
        "is_international": is_international,
        "transport_preference": pref,
        "hub_origin": "Chennai Central",
        "hub_destination": "Ernakulam Junction",
        "start_date": "2026-08-15",
        "num_travelers": 1,
        "ws_manager": None,
        "db": None,
        "errors": [],
    }


MOCK_TRAIN_RESULT = {
    "train_options": [
        {
            "operator": "Kerala Express",
            "departure": "06:00",
            "arrival": "18:00",
            "duration_hours": 12.0,
            "price_per_person": 800.0,
            "total_cost": 800.0,
            "tier_options": [
                {"tier": "Sleeper", "price_per_person": 400.0, "total_cost": 400.0},
                {"tier": "3rd AC", "price_per_person": 800.0, "total_cost": 800.0},
                {"tier": "2nd AC", "price_per_person": 1200.0, "total_cost": 1200.0},
            ],
            "selected_tier": "3rd AC",
        }
    ],
    "errors": []
}

MOCK_BUS_RESULT = {"bus_options": [{"operator": "KSRTC", "price_per_person": 500.0, "total_cost": 500.0, "tier_options": [{"tier": "AC Sleeper", "price_per_person": 500.0, "total_cost": 500.0}]}]}
MOCK_FLIGHT_RESULT = {"flight_options": [{"operator": "Air India", "price_per_person": 3500.0, "total_cost": 3500.0, "tier_options": [{"tier": "Economy", "price_per_person": 3500.0, "total_cost": 3500.0}]}]}


@pytest.mark.asyncio
async def test_train_only_mode_runs_only_train_agent():
    """Train preference: only train_agent_node should execute."""
    from agents.orchestrator import transport_parallel_node
    state = _make_state(pref="train")

    with (
        patch("agents.orchestrator.train_agent_node", new_callable=AsyncMock, return_value=MOCK_TRAIN_RESULT) as mock_train,
        patch("agents.orchestrator.bus_agent_node", new_callable=AsyncMock) as mock_bus,
        patch("agents.orchestrator.flight_agent_node", new_callable=AsyncMock) as mock_flight,
    ):
        result = await transport_parallel_node(state)

    mock_train.assert_called_once()
    mock_bus.assert_not_called()
    mock_flight.assert_not_called()

    assert result["train_options"] == MOCK_TRAIN_RESULT["train_options"]
    assert result["bus_options"] == []
    assert result["flight_options"] == []


@pytest.mark.asyncio
async def test_bus_only_mode_runs_only_bus_agent():
    """Bus preference: only bus_agent_node should execute."""
    from agents.orchestrator import transport_parallel_node
    state = _make_state(pref="bus")

    with (
        patch("agents.orchestrator.train_agent_node", new_callable=AsyncMock) as mock_train,
        patch("agents.orchestrator.bus_agent_node", new_callable=AsyncMock, return_value=MOCK_BUS_RESULT) as mock_bus,
        patch("agents.orchestrator.flight_agent_node", new_callable=AsyncMock) as mock_flight,
    ):
        result = await transport_parallel_node(state)

    mock_bus.assert_called_once()
    mock_train.assert_not_called()
    mock_flight.assert_not_called()

    assert result["bus_options"] == MOCK_BUS_RESULT["bus_options"]
    assert result["train_options"] == []
    assert result["flight_options"] == []


@pytest.mark.asyncio
async def test_flight_only_mode_runs_only_flight_agent():
    """Flight preference: only flight_agent_node should execute."""
    from agents.orchestrator import transport_parallel_node
    state = _make_state(pref="flight")

    with (
        patch("agents.orchestrator.train_agent_node", new_callable=AsyncMock) as mock_train,
        patch("agents.orchestrator.bus_agent_node", new_callable=AsyncMock) as mock_bus,
        patch("agents.orchestrator.flight_agent_node", new_callable=AsyncMock, return_value=MOCK_FLIGHT_RESULT) as mock_flight,
    ):
        result = await transport_parallel_node(state)

    mock_flight.assert_called_once()
    mock_train.assert_not_called()
    mock_bus.assert_not_called()

    assert result["flight_options"] == MOCK_FLIGHT_RESULT["flight_options"]
    assert result["train_options"] == []
    assert result["bus_options"] == []


@pytest.mark.asyncio
async def test_any_mode_runs_all_three_agents():
    """Any preference: all three agents must execute (unchanged behavior)."""
    from agents.orchestrator import transport_parallel_node
    state = _make_state(pref="any")

    with (
        patch("agents.orchestrator.train_agent_node", new_callable=AsyncMock, return_value=MOCK_TRAIN_RESULT) as mock_train,
        patch("agents.orchestrator.bus_agent_node", new_callable=AsyncMock, return_value=MOCK_BUS_RESULT) as mock_bus,
        patch("agents.orchestrator.flight_agent_node", new_callable=AsyncMock, return_value=MOCK_FLIGHT_RESULT) as mock_flight,
    ):
        result = await transport_parallel_node(state)

    mock_train.assert_called_once()
    mock_bus.assert_called_once()
    mock_flight.assert_called_once()

    # All three result sets must be present
    assert result["train_options"] == MOCK_TRAIN_RESULT["train_options"]
    assert result["bus_options"] == MOCK_BUS_RESULT["bus_options"]
    assert result["flight_options"] == MOCK_FLIGHT_RESULT["flight_options"]


@pytest.mark.asyncio
async def test_international_trip_unchanged_runs_intl_and_last_mile_only():
    """International trips must still only use intl flight + last-mile agents."""
    from agents.orchestrator import transport_parallel_node
    from services.mock_data import get_mock_international_flights, get_mock_last_mile

    state = _make_state(pref="train", is_international=True)
    state.update({
        "origin": "Hyderabad",
        "destination": "Michigan",
        "origin_country": "India",
        "destination_country": "United States",
        "region": "US",
    })

    mock_intl = {"international_flight_options": get_mock_international_flights("Hyderabad", "Michigan", 1), "landing_city": "Chicago", "landing_airport": "Chicago O'Hare (ORD)"}
    mock_lm = {"last_mile_options": get_mock_last_mile("Chicago", "Michigan", 1, "United States")}

    with (
        patch("agents.orchestrator.international_flight_agent_node", new_callable=AsyncMock, return_value=mock_intl) as mock_i,
        patch("agents.orchestrator.last_mile_agent_node", new_callable=AsyncMock, return_value=mock_lm) as mock_l,
        patch("agents.orchestrator.train_agent_node", new_callable=AsyncMock) as mock_train,
        patch("agents.orchestrator.bus_agent_node", new_callable=AsyncMock) as mock_bus,
        patch("agents.orchestrator.flight_agent_node", new_callable=AsyncMock) as mock_flight,
    ):
        result = await transport_parallel_node(state)

    mock_i.assert_called_once()
    mock_l.assert_called_once()
    mock_train.assert_not_called()
    mock_bus.assert_not_called()
    mock_flight.assert_not_called()

    assert len(result.get("journey_legs", [])) >= 1


@pytest.mark.asyncio
async def test_train_result_includes_full_tier_options():
    """Train-only result must include tier_options array for Switch to cheaper option feature."""
    from agents.orchestrator import transport_parallel_node
    state = _make_state(pref="train")

    with (
        patch("agents.orchestrator.train_agent_node", new_callable=AsyncMock, return_value=MOCK_TRAIN_RESULT),
        patch("agents.orchestrator.bus_agent_node", new_callable=AsyncMock),
        patch("agents.orchestrator.flight_agent_node", new_callable=AsyncMock),
    ):
        result = await transport_parallel_node(state)

    trains = result.get("train_options", [])
    assert len(trains) > 0, "Train options must not be empty"

    first_train = trains[0]
    tier_opts = first_train.get("tier_options")
    assert tier_opts is not None and len(tier_opts) > 0, (
        f"Train result must include tier_options for Switch to cheaper option feature, got: {tier_opts}"
    )
    tiers = [t["tier"] for t in tier_opts]
    assert "Sleeper" in tiers or "3rd AC" in tiers or "Economy" in tiers, (
        f"Expected rail tiers (Sleeper/3rd AC etc.) in tier_options, got: {tiers}"
    )
