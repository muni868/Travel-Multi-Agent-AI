"""
main.py — FastAPI application entry point.

Startup sequence:
  1. Load environment variables from .env
  2. Initialize the SQLite database (create tables if missing)
  3. Mount all routers and WebSocket endpoints
  4. Configure CORS so the React frontend (localhost:5173) can talk to us
"""

import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

# Load .env before anything else so os.getenv() picks up all variables.
load_dotenv()

from database import init_db
from dependencies import get_current_user, get_db
from models import User
from routers import auth as auth_router
from routers import trips as trips_router
from routers import export as export_router
from routers import geocode as geocode_router
from schemas import UserOut

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup tasks before the server starts accepting requests."""
    logger.info("Starting up — initialising database …")
    await init_db()
    logger.info("Database ready.")
    yield
    logger.info("Shutting down.")


# ── App factory ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="Travel Agent API",
    description="Multi-agent AI travel planner — LangGraph + Groq + FastAPI",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow requests from Vite dev server, localhost, and optional production origins via ALLOWED_ORIGINS env var.
raw_origins = os.getenv("ALLOWED_ORIGINS", "")
allowed_origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
]
if raw_origins:
    for origin_item in raw_origins.split(","):
        cleaned = origin_item.strip()
        if cleaned and cleaned not in allowed_origins:
            allowed_origins.append(cleaned)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────

app.include_router(auth_router.router)
app.include_router(trips_router.router)
app.include_router(export_router.router)
app.include_router(geocode_router.router)

# Mount top-level WebSocket aliases to handle both /ws/trip/{trip_id} and /trips/ws/{trip_id}
@app.websocket("/ws/trip/{trip_id}")
async def ws_trip_alias_1(websocket: WebSocket, trip_id: str):
    await trips_router.websocket_trip(websocket, trip_id)

@app.websocket("/trips/ws/{trip_id}")
async def ws_trip_alias_2(websocket: WebSocket, trip_id: str):
    await trips_router.websocket_trip(websocket, trip_id)


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
