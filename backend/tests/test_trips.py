"""
tests/test_trips.py — Trip CRUD endpoint tests (Step 1 scope).

The pipeline itself is stubbed so these tests just validate:
  • authenticated trip creation
  • unauthenticated rejection
  • listing trips
  • fetching a single trip
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_trip(client: AsyncClient, auth_headers: dict):
    resp = await client.post("/trips/", json={
        "request_text": "Plan a 5-day trip from Vijayawada to Goa, budget ₹20000",
        "transport_preference": "train",
    }, headers=auth_headers)
    assert resp.status_code == 201
    data = resp.json()
    assert "id" in data
    assert data["status"] == "pending"
    assert data["request_text"].startswith("Plan a 5-day trip")


@pytest.mark.asyncio
async def test_create_trip_unauthenticated(client: AsyncClient):
    resp = await client.post("/trips/", json={
        "request_text": "Plan a trip to Kerala",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_list_trips(client: AsyncClient, auth_headers: dict):
    # Create two trips
    for i in range(2):
        await client.post("/trips/", json={
            "request_text": f"Trip request {i}",
        }, headers=auth_headers)
    resp = await client.get("/trips/", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 2


@pytest.mark.asyncio
async def test_get_trip_not_found(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/trips/non-existent-id", headers=auth_headers)
    assert resp.status_code == 404
