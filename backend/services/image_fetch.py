"""
services/image_fetch.py — Destination Image Fetching Service.

ROLE: Fetches high-quality representative photos for travel destinations using
free Unsplash/Pexels API or reliable curated fallback placeholders.
Caches by location name to avoid duplicate API calls.
"""

import logging
import os
import urllib.parse
import httpx

logger = logging.getLogger(__name__)

# Session cache: { "location_name": "https://..." }
_IMAGE_CACHE: dict[str, str] = {}

# Fallback travel topic images (high quality, reliable Unsplash CDN)
DEFAULT_PLACEHOLDERS = [
    "https://images.unsplash.com/photo-1488646953014-85cb44e25828?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1469854523086-cc02fe5d8800?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1476514525535-ce74f458149e?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1500835556837-99ac94a94552?auto=format&fit=crop&w=800&q=80",
]


async def fetch_destination_image(location_name: str) -> str:
    """
    Fetch a representative hero image URL for a given location name.
    Checks memory cache first. Never fails or throws — returns a fallback URL.
    """
    if not location_name:
        return DEFAULT_PLACEHOLDERS[0]

    normalized = location_name.strip().lower()
    if normalized in _IMAGE_CACHE:
        return _IMAGE_CACHE[normalized]

    unsplash_key = os.getenv("UNSPLASH_ACCESS_KEY")
    pexels_key = os.getenv("PEXELS_API_KEY")

    url = None

    # Attempt Unsplash API
    if unsplash_key and not url:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(
                    "https://api.unsplash.com/search/photos",
                    params={"query": location_name, "per_page": 1, "orientation": "landscape"},
                    headers={"Authorization": f"Client-ID {unsplash_key}"},
                )
                if resp.status_code == 200:
                    results = resp.json().get("results", [])
                    if results:
                        url = results[0]["urls"]["regular"]
        except Exception as exc:
            logger.warning(f"[image_fetch] Unsplash API error for '{location_name}': {exc}")

    # Attempt Pexels API
    if pexels_key and not url:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(
                    "https://api.pexels.com/v1/search",
                    params={"query": location_name, "per_page": 1, "orientation": "landscape"},
                    headers={"Authorization": pexels_key},
                )
                if resp.status_code == 200:
                    photos = resp.json().get("photos", [])
                    if photos:
                        url = photos[0]["src"]["medium"]
        except Exception as exc:
            logger.warning(f"[image_fetch] Pexels API error for '{location_name}': {exc}")

    # Fallback to deterministic curated Unsplash placeholder or keyword-based Unsplash Source
    if not url:
        # Deterministic index based on string hash
        idx = abs(hash(normalized)) % len(DEFAULT_PLACEHOLDERS)
        url = DEFAULT_PLACEHOLDERS[idx]

    _IMAGE_CACHE[normalized] = url
    return url
