"""
tests/test_auth.py — Auth endpoint & validation tests.

Covers:
  - Valid signup with any non-empty password (e.g. "abc") & bcrypt password hashing
  - Email format validation (pydantic EmailStr)
  - Name length validation (2-50 chars)
  - Duplicate email handling
  - Login success & failure
  - /auth/me profile retrieval & unauthenticated rejection
"""

import pytest
import bcrypt
from httpx import AsyncClient
from sqlalchemy import select
from database import AsyncSessionLocal
from models import User


@pytest.mark.asyncio
async def test_signup_success_with_simple_password(client: AsyncClient):
    """Verify signup succeeds with a simple short password like 'abc'."""
    resp = await client.post("/auth/signup", json={
        "name": "Alice Sharma",
        "email": "alice.sharma@example.com",
        "password": "abc",
        "home_city": "Vijayawada",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert data["name"] == "Alice Sharma"
    assert data["home_city"] == "Vijayawada"

    # Verify database record & bcrypt hashed password
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.email == "alice.sharma@example.com"))
        user = result.scalar_one()
        assert user.hashed_password != "abc"
        assert bcrypt.checkpw("abc".encode("utf-8"), user.hashed_password.encode("utf-8"))


@pytest.mark.asyncio
async def test_signup_invalid_email_format(client: AsyncClient):
    invalid_emails = ["test", "test@", "test@domain", "plainaddress"]
    for email in invalid_emails:
        resp = await client.post("/auth/signup", json={
            "name": "Test User",
            "email": email,
            "password": "abc",
        })
        assert resp.status_code == 422, f"Email '{email}' should be rejected"


@pytest.mark.asyncio
async def test_signup_invalid_name_length(client: AsyncClient):
    resp = await client.post("/auth/signup", json={
        "name": "A", # < 2 chars
        "email": "user@example.com",
        "password": "abc",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_signup_duplicate_email(client: AsyncClient):
    payload = {"name": "Bob Kumar", "email": "bob@example.com", "password": "abc"}
    resp1 = await client.post("/auth/signup", json=payload)
    assert resp1.status_code == 201
    resp2 = await client.post("/auth/signup", json=payload)
    assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    await client.post("/auth/signup", json={
        "name": "Carol Verma",
        "email": "carol@example.com",
        "password": "simplepassword",
    })
    resp = await client.post("/auth/login", json={
        "email": "carol@example.com",
        "password": "simplepassword",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await client.post("/auth/signup", json={
        "name": "Dave Patel",
        "email": "dave@example.com",
        "password": "correctpassword",
    })
    resp = await client.post("/auth/login", json={
        "email": "dave@example.com",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid email or password."


@pytest.mark.asyncio
async def test_get_me(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "email" in data
    assert "name" in data


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client: AsyncClient):
    resp = await client.get("/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
