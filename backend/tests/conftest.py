"""
tests/conftest.py — pytest fixtures shared across all test modules.
"""

import asyncio
import os
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

# Use an in-memory SQLite DB for tests — never touches the real travel_agent.db
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest")
os.environ.setdefault("GROQ_API_KEY", "test-key")

# Import app AFTER setting env vars so database.py picks up the test URL.
from main import app
from database import init_db, engine, Base


@pytest.fixture(scope="session")
def event_loop():
    """Use a single event loop for the entire test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    """Create all tables in the in-memory DB before any tests run."""
    await init_db()
    yield
    # Drop everything after the session (in-memory DB is discarded anyway).
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    """Yield an async HTTPX test client that speaks directly to the ASGI app."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient):
    """Register a test user (or login if already exists) and return Authorization headers."""
    payload = {
        "name": "Test User",
        "email": "testuser@example.com",
        "password": "password123",
        "home_city": "Hyderabad",
    }
    # Try signup first; if already registered (409), fall back to login
    resp = await client.post("/auth/signup", json=payload)
    if resp.status_code == 409:
        resp = await client.post("/auth/login", json={
            "email": payload["email"],
            "password": payload["password"],
        })
    assert resp.status_code in (200, 201), resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
