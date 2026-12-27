"""
routers/geocode.py — Nominatim geocoding proxy endpoint.

Free OpenStreetMap geocoding — no API key required.
Used by the frontend RouteMap to resolve unknown city/place coordinates
rather than relying on a hardcoded table or random hash fallback.
"""

import logging
import httpx
from fastapi import APIRouter, Query

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["geocode"])

_geocode_cache: dict[str, list[float]] = {}


@router.get("/geocode")
async def geocode_place(q: str = Query(..., description="Place name to geocode")):
    """
    Proxy to Nominatim OpenStreetMap geocoding.
    Returns: {"lat": float, "lng": float, "display_name": str} or 404-like {"error": ...}
    """
    q_norm = q.strip().lower()
    if q_norm in _geocode_cache:
        lat, lng = _geocode_cache[q_norm]
        return {"lat": lat, "lng": lng, "display_name": q, "cached": True}

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": q, "format": "json", "limit": 1},
                headers={"User-Agent": "TravelAgentApp/1.0"},
            )
            results = resp.json()

        if results:
            r = results[0]
            lat = float(r["lat"])
            lng = float(r["lon"])
            _geocode_cache[q_norm] = [lat, lng]
            return {"lat": lat, "lng": lng, "display_name": r.get("display_name", q)}
        else:
            return {"error": f"No results found for '{q}'"}

    except Exception as exc:
        logger.warning(f"[Geocode] Nominatim failed for '{q}': {exc}")
        return {"error": str(exc)}
