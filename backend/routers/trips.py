"""
routers/trips.py — Trip CRUD endpoints + WebSocket for live agent updates.

Key routes:
  POST /trips/           — create trip, kick off LangGraph pipeline in background
  GET  /trips/           — list current user's saved trips
  GET  /trips/{id}       — fetch a single trip (with itinerary)
  POST /trips/{id}/regenerate — re-run a specific agent section
  WS   /trips/ws/{id}    — live WebSocket stream of agent status updates
"""

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dependencies import get_db, get_current_user
from models import Trip, User
from schemas import TripCreateRequest, TripOut, RegenerateRequest, ConfirmFeasibilityRequest
from services.connection_manager import ConnectionManager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/trips", tags=["trips"])

# Singleton WebSocket connection manager (shared across requests).
manager = ConnectionManager()


# ── Trip CRUD ─────────────────────────────────────────────────────────────────

@router.post("/", response_model=TripOut, status_code=status.HTTP_201_CREATED)
async def create_trip(
    body: TripCreateRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a new trip record and immediately launch the LangGraph pipeline
    as a background task.
    """
    trip = Trip(
        user_id=current_user.id,
        request_text=body.request_text,
        status="pending",
    )
    db.add(trip)
    await db.commit()
    await db.refresh(trip)

    logger.info(f"Trip {trip.id} created for user {current_user.id}. Spawning pipeline background task.")

    background_tasks.add_task(
        _run_pipeline,
        trip_id=trip.id,
        request_text=body.request_text,
        transport_preference=body.transport_preference,
        user_home_city=current_user.home_city,
    )

    return _serialize_trip(trip)


@router.get("/", response_model=list[TripOut])
async def list_trips(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return all saved trips for the authenticated user, newest first."""
    result = await db.execute(
        select(Trip)
        .where(Trip.user_id == current_user.id)
        .order_by(Trip.created_at.desc())
    )
    trips = result.scalars().all()
    return [_serialize_trip(t) for t in trips]


@router.get("/{trip_id}", response_model=TripOut)
async def get_trip(
    trip_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetch a single trip. Returns 404 if it doesn't belong to the user."""
    trip = await _get_user_trip(trip_id, current_user.id, db)
    return _serialize_trip(trip)


@router.post("/{trip_id}/regenerate")
async def regenerate_section(
    trip_id: str,
    body: RegenerateRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Re-run a specific section of the pipeline (e.g. 'train_leg', 'hotel')."""
    trip = await _get_user_trip(trip_id, current_user.id, db)
    if trip.status == "processing":
        raise HTTPException(status_code=409, detail="Pipeline is already running for this trip.")

    trip.status = "processing"
    await db.commit()

    background_tasks.add_task(
        _run_regenerate,
        trip_id=trip_id,
        section=body.section,
        current_itinerary=trip.itinerary_json,
    )
    return {"message": f"Regenerating section '{body.section}' for trip {trip_id}"}


@router.post("/{trip_id}/confirm_feasibility")
async def confirm_feasibility(
    trip_id: str,
    body: ConfirmFeasibilityRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Resumes pipeline execution after user confirms an infeasible mode adjustment (e.g. 'Proceed with Flight').
    Reuses parsed data stored in DB (NO second Parser LLM call).
    """
    trip = await _get_user_trip(trip_id, current_user.id, db)
    if trip.status == "processing":
        raise HTTPException(status_code=409, detail="Pipeline is already running for this trip.")

    trip.status = "processing"
    await db.commit()

    background_tasks.add_task(
        _run_resume_pipeline,
        trip_id=trip_id,
        parsed_json_str=trip.parsed_json,
        user_home_city=current_user.home_city,
    )
    return {"message": f"Resuming trip {trip_id} with transport preference '{body.transport_preference}'"}


# ── WebSocket ─────────────────────────────────────────────────────────────────

@router.websocket("/ws/{trip_id}")
async def websocket_trip(websocket: WebSocket, trip_id: str):
    """
    WebSocket endpoint that the frontend connects to for live agent updates.
    """
    logger.info(f"[WebSocket] Connection opened for trip {trip_id}")
    await manager.connect(trip_id, websocket)
    try:
        while True:
            # Keep connection alive
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        logger.info(f"[WebSocket] Client disconnected cleanly for trip {trip_id}")
        manager.disconnect(trip_id, websocket)
    except Exception as exc:
        logger.warning(f"[WebSocket] Disconnected with error for trip {trip_id}: {exc}")
        manager.disconnect(trip_id, websocket)


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_user_trip(trip_id: str, user_id: str, db: AsyncSession) -> Trip:
    result = await db.execute(
        select(Trip).where(Trip.id == trip_id, Trip.user_id == user_id)
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found.")
    return trip


def _serialize_trip(trip: Trip) -> dict[str, Any]:
    """Parse stored JSON blobs back into dicts before returning."""
    return {
        "id": trip.id,
        "user_id": trip.user_id,
        "request_text": trip.request_text,
        "parsed_json": json.loads(trip.parsed_json) if trip.parsed_json else None,
        "itinerary_json": json.loads(trip.itinerary_json) if trip.itinerary_json else None,
        "status": trip.status,
        "created_at": trip.created_at,
        "updated_at": trip.updated_at,
    }


async def _run_pipeline(
    trip_id: str,
    request_text: str,
    transport_preference: str | None,
    user_home_city: str | None,
) -> None:
    """
    Background task: runs the full LangGraph pipeline with a 75-second timeout safeguard.
    """
    from agents.orchestrator import run_pipeline
    from database import AsyncSessionLocal

    logger.info(f"[Pipeline Task] Starting pipeline execution for trip {trip_id}")

    async with AsyncSessionLocal() as db:
        try:
            # Enforce maximum 75-second pipeline timeout
            await asyncio.wait_for(
                run_pipeline(
                    trip_id=trip_id,
                    request_text=request_text,
                    transport_preference=transport_preference,
                    user_home_city=user_home_city,
                    ws_manager=manager,
                    db=db,
                ),
                timeout=75.0
            )
            logger.info(f"[Pipeline Task] Pipeline completed successfully for trip {trip_id}")

        except asyncio.TimeoutError:
            logger.error(f"[Pipeline Task] Pipeline timed out after 75 seconds for trip {trip_id}")
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.status = "failed"
                await db.commit()
            await manager.broadcast(trip_id, {
                "agent": "Orchestrator",
                "status": "error",
                "summary": "This is taking longer than expected — please try again.",
            })

        except Exception as exc:
            logger.error(f"[Pipeline Task] Pipeline failed for trip {trip_id}: {exc}", exc_info=True)
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.status = "failed"
                await db.commit()
            await manager.broadcast(trip_id, {
                "agent": "Orchestrator",
                "status": "error",
                "summary": f"Pipeline failed: {str(exc)[:200]}",
            })


async def _run_regenerate(trip_id: str, section: str, current_itinerary: str | None) -> None:
    """Background task: re-runs only the specified agent section."""
    from agents.orchestrator import run_regenerate_section
    from database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        try:
            await asyncio.wait_for(
                run_regenerate_section(
                    trip_id=trip_id,
                    section=section,
                    current_itinerary=json.loads(current_itinerary) if current_itinerary else {},
                    ws_manager=manager,
                    db=db,
                ),
                timeout=45.0
            )
        except Exception as exc:
            logger.error(f"Regenerate failed for trip {trip_id} section {section}: {exc}", exc_info=True)
            await manager.broadcast(trip_id, {
                "agent": "Orchestrator",
                "status": "error",
                "summary": f"Regenerate failed: {str(exc)[:200]}",
            })


async def _run_resume_pipeline(
    trip_id: str,
    parsed_json_str: str | None,
    user_home_city: str | None,
) -> None:
    """
    Background task: resumes pipeline execution after confirmation using stored parsed JSON.
    Skips calling Parser LLM a second time.
    """
    from agents.orchestrator import resume_pipeline_after_confirmation
    from database import AsyncSessionLocal

    parsed = json.loads(parsed_json_str) if parsed_json_str else {}

    async with AsyncSessionLocal() as db:
        try:
            await asyncio.wait_for(
                resume_pipeline_after_confirmation(
                    trip_id=trip_id,
                    parsed=parsed,
                    user_home_city=user_home_city,
                    ws_manager=manager,
                    db=db,
                ),
                timeout=75.0,
            )
            logger.info(f"[Pipeline Task] Resumed pipeline completed successfully for trip {trip_id}")

        except asyncio.TimeoutError:
            logger.error(f"[Pipeline Task] Resumed pipeline timed out after 75 seconds for trip {trip_id}")
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.status = "failed"
                await db.commit()
            await manager.broadcast(trip_id, {
                "agent": "Orchestrator",
                "status": "error",
                "summary": "This is taking longer than expected — please try again.",
            })

        except Exception as exc:
            logger.error(f"[Pipeline Task] Resumed pipeline failed for trip {trip_id}: {exc}", exc_info=True)
            result = await db.execute(select(Trip).where(Trip.id == trip_id))
            trip = result.scalar_one_or_none()
            if trip:
                trip.status = "failed"
                await db.commit()
            await manager.broadcast(trip_id, {
                "agent": "Orchestrator",
                "status": "error",
                "summary": f"Resume failed: {str(exc)[:200]}",
            })

