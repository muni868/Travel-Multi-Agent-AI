"""
tests/test_feasibility.py — Feasibility check test suite.

Tests all 6 transport mode preference feasibility combinations:
1. Train + is_international = True  → INFEASIBLE (reason specifies Train & rail)
2. Bus + is_international = True    → INFEASIBLE (reason specifies Bus & road)
3. Flight + is_international = True → FEASIBLE
4. Train + is_international = False → FEASIBLE
5. Bus + is_international = False   → FEASIBLE
6. Flight + is_international = False → FEASIBLE
7. Any + is_international = True    → FEASIBLE
8. Any + is_international = False   → FEASIBLE
"""

import pytest
from services.feasibility import check_transport_feasibility


def test_train_international_infeasible():
    res = check_transport_feasibility("train", True, "Hyderabad", "Dubai")
    assert res["is_feasible"] is False
    assert res["selected_mode"] == "train"
    assert res["suggested_mode"] == "flight"
    assert "Train travel isn't available for this route" in res["reason"]
    assert "no rail connection" in res["reason"]


def test_bus_international_infeasible():
    res = check_transport_feasibility("bus", True, "Hyderabad", "Dubai")
    assert res["is_feasible"] is False
    assert res["selected_mode"] == "bus"
    assert res["suggested_mode"] == "flight"
    assert "Bus travel isn't available for this route" in res["reason"]
    assert "no direct road connection" in res["reason"]


def test_flight_international_feasible():
    res = check_transport_feasibility("flight", True, "Hyderabad", "Dubai")
    assert res["is_feasible"] is True
    assert res["reason"] is None


def test_train_domestic_feasible():
    res = check_transport_feasibility("train", False, "Chennai", "Kerala")
    assert res["is_feasible"] is True
    assert res["reason"] is None


def test_bus_domestic_feasible():
    res = check_transport_feasibility("bus", False, "Chennai", "Kerala")
    assert res["is_feasible"] is True
    assert res["reason"] is None


def test_flight_domestic_feasible():
    res = check_transport_feasibility("flight", False, "Chennai", "Kerala")
    assert res["is_feasible"] is True
    assert res["reason"] is None


def test_any_international_feasible():
    res = check_transport_feasibility("any", True, "Hyderabad", "Dubai")
    assert res["is_feasible"] is True
    assert res["reason"] is None


def test_any_domestic_feasible():
    res = check_transport_feasibility("any", False, "Chennai", "Kerala")
    assert res["is_feasible"] is True
    assert res["reason"] is None
