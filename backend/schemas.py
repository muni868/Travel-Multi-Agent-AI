"""
schemas.py — Pydantic v2 request/response schemas.

Keeps API contracts separate from ORM models so we can shape inputs/outputs
independently of the DB column layout.
"""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, EmailStr, Field, field_validator


# ── Auth ──────────────────────────────────────────────────────────────────────

class SignupRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=1)
    home_city: str | None = Field(default=None, max_length=200)

    @field_validator("home_city")
    @classmethod
    def validate_home_city(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            return None
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    name: str
    home_city: str | None


# ── User ──────────────────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: str
    name: str
    email: str
    home_city: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Trip ──────────────────────────────────────────────────────────────────────

class TripCreateRequest(BaseModel):
    """Sent by the frontend when the user submits the trip form."""
    request_text: str = Field(..., min_length=5)
    transport_preference: str | None = Field(
        default=None,
        description="One of: flight, train, bus, any"
    )


class TripOut(BaseModel):
    """Returned when listing or fetching a saved trip."""
    id: str
    user_id: str
    request_text: str
    parsed_json: Any | None
    itinerary_json: Any | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RegenerateRequest(BaseModel):
    """Sent by the frontend's 'Regenerate section' button."""
    section: str = Field(
        ...,
        description="Which section to re-run, e.g. 'train_leg', 'hotel', 'activities'"
    )


class ConfirmFeasibilityRequest(BaseModel):
    """Sent by the frontend when confirming an infeasible transport adjustment."""
    transport_preference: str = Field(
        default="flight",
        description="Transport preference to proceed with, defaults to 'flight'"
    )


# ── WebSocket message shape ────────────────────────────────────────────────────

class WSMessage(BaseModel):
    """Shape of every WebSocket message pushed to the frontend."""
    agent: str
    status: str
    summary: str
    data: Any | None = None
