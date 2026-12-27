"""
models.py — SQLAlchemy ORM models.

Two tables:
  • users   — accounts created via /auth/signup
  • trips   — each trip planning session, linked to a user
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def _now() -> datetime:
    """UTC-aware current timestamp, used as column default."""
    return datetime.now(timezone.utc)


class User(Base):
    """Represents a registered user of the travel planner."""
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    # Home city/village — captured at signup, used to pre-fill trip origin.
    home_city: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    # One-to-many: a user can have many saved trips.
    trips: Mapped[list["Trip"]] = relationship("Trip", back_populates="owner", lazy="select")


class Trip(Base):
    """Represents a single trip planning session."""
    __tablename__ = "trips"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # The raw free-text request the user typed.
    request_text: Mapped[str] = mapped_column(Text, nullable=False)
    # JSON blob produced by the Parser agent (structured trip parameters).
    parsed_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Final JSON produced by the Itinerary Compiler agent.
    itinerary_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Lifecycle status: pending → processing → complete | failed
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    owner: Mapped["User"] = relationship("User", back_populates="trips")
