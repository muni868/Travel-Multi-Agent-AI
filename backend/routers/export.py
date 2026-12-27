"""
routers/export.py — PDF export endpoint.

GET /trips/{id}/export-pdf
  → Generates a ReportLab PDF of the itinerary and returns it as a download.
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import json
import io

from dependencies import get_db, get_current_user
from models import Trip, User
from services.pdf_export import generate_itinerary_pdf

router = APIRouter(prefix="/trips", tags=["export"])


@router.get("/{trip_id}/export-pdf")
async def export_pdf(
    trip_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate and stream a PDF of the saved itinerary for the given trip.
    The PDF is built in-memory (no temp files) and returned as an attachment.
    """
    result = await db.execute(
        select(Trip).where(Trip.id == trip_id, Trip.user_id == current_user.id)
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found.")
    if not trip.itinerary_json:
        raise HTTPException(status_code=400, detail="Itinerary not yet ready. Pipeline may still be running.")

    itinerary = json.loads(trip.itinerary_json)
    pdf_bytes: bytes = generate_itinerary_pdf(itinerary, trip_name=trip.request_text[:60])

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="trip_{trip_id[:8]}.pdf"'
        },
    )
