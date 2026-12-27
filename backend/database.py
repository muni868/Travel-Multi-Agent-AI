"""
database.py — SQLAlchemy async engine setup.

Uses aiosqlite for non-blocking SQLite I/O so FastAPI stays fully async.
To switch to Postgres, change DATABASE_URL in .env to a postgresql+asyncpg:// URL
and install asyncpg — no other changes needed.
"""

import os
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from dotenv import load_dotenv

load_dotenv()

# Read DB URL from environment; default to a local SQLite file.
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./travel_agent.db")

# echo=False in production; flip to True to see raw SQL in the console.
engine = create_async_engine(DATABASE_URL, echo=False, future=True)

# Session factory — each request gets its own session (see dependencies.py).
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # keep ORM objects usable after commit
)


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""
    pass


async def init_db() -> None:
    """Create all tables if they don't exist yet (called at app startup)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
