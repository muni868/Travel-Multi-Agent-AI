"""
agents/local_experience.py — Local Experience Agent.

ROLE: Given destination and user interests, return 6–10 recommended
places/activities tagged to a day-region. Uses the LLM's own geographic
knowledge — no external fetch needed for v1.
"""

import json
import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage

from agents.llm_client import get_llm
from agents.trip_state import TripState

logger = logging.getLogger(__name__)

LOCAL_EXPERIENCE_PROMPT = """You are an expert travel guide.
Create a list of 6–10 recommended places and activities for a trip to {destination}.
Tailor recommendations to these interests: {interests}.
The trip is {duration_days} day(s) long with {num_travelers} traveler(s).

Return ONLY valid JSON — a list of activity objects:
[
  {{
    "name": "Activity/Place Name",
    "category": "temple|food|market|museum|nature|adventure|history|beach|shopping|sightseeing",
    "place_type": "temple|lake|mountain|beach|fort|market|museum|garden|waterfall|city|monument|other",
    "day": 1,
    "time_of_day": "morning|afternoon|evening|night",
    "duration_hours": 2,
    "estimated_cost_per_person": 200,
    "description": "One sentence why this is worth visiting.",
    "location": "Specific area/neighbourhood in {destination}"
  }},
  ...
]

Rules:
- Spread activities across all {duration_days} day(s) (day 1 through {duration_days}).
- Include a mix of paid and free activities.
- Keep estimated costs realistic for the destination country.
- place_type must be chosen from the allowed values: temple, lake, mountain, beach, fort, market, museum, garden, waterfall, city, monument, other.
- No markdown, no explanation — only the JSON array."""



async def local_experience_node(state: TripState) -> dict:
    """LangGraph node: generate local activities using LLM knowledge."""
    ws = state.get("ws_manager")
    trip_id = state.get("trip_id", "")

    destination = state.get("destination") or "New Delhi"
    interests = state.get("interests") or ["sightseeing"]
    duration = state.get("duration_days") or 3
    num_travelers = state.get("num_travelers") or 1

    await _broadcast(ws, trip_id, "starting",
                     f"Discovering experiences in {destination}…")

    activities = await _generate_activities(destination, interests, duration, num_travelers)

    await _broadcast(ws, trip_id, "complete",
                     f"Found {len(activities)} activities in {destination}.")

    return {"activities": activities}


async def _generate_activities(
    destination: str,
    interests: list[str],
    duration_days: int,
    num_travelers: int,
) -> list[dict]:
    """Call LLM to generate activity recommendations."""
    llm = get_llm(temperature=0.4)  # slightly creative for variety
    prompt = LOCAL_EXPERIENCE_PROMPT.format(
        destination=destination,
        interests=", ".join(interests),
        duration_days=duration_days,
        num_travelers=num_travelers,
    )
    try:
        response = await llm.ainvoke([
            SystemMessage(content=prompt),
            HumanMessage(content=f"Generate activities for {destination}"),
        ])
        raw = response.content.strip()
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        activities = json.loads(raw)
        if isinstance(activities, list):
            return activities[:10]
        logger.warning("[Local Experience] LLM returned non-list, using fallback.")
    except Exception as exc:
        logger.error(f"[Local Experience] LLM failed: {exc}")

    return _fallback_activities(destination, duration_days)


def _fallback_activities(destination: str, duration_days: int) -> list[dict]:
    """Generic fallback activities when LLM fails."""
    base = [
        {"name": f"{destination} City Walk", "category": "sightseeing", "day": 1,
         "time_of_day": "morning", "duration_hours": 2, "estimated_cost_per_person": 0,
         "description": "Explore the city centre on foot.", "location": "City Centre"},
        {"name": "Local Cuisine Experience", "category": "food", "day": 1,
         "time_of_day": "evening", "duration_hours": 1.5, "estimated_cost_per_person": 300,
         "description": "Try authentic local dishes at a popular restaurant.", "location": "Market area"},
        {"name": "Historical Monument Visit", "category": "history", "day": 2,
         "time_of_day": "morning", "duration_hours": 3, "estimated_cost_per_person": 150,
         "description": "Visit the main historical attraction.", "location": "Heritage zone"},
        {"name": "Local Market Shopping", "category": "shopping", "day": 2,
         "time_of_day": "afternoon", "duration_hours": 2, "estimated_cost_per_person": 500,
         "description": "Browse local handicrafts and souvenirs.", "location": "Main bazaar"},
        {"name": "Sunrise Viewpoint", "category": "nature", "day": 3,
         "time_of_day": "morning", "duration_hours": 1.5, "estimated_cost_per_person": 50,
         "description": "Watch the sunrise from the best viewpoint.", "location": "Hilltop/Ghat"},
        {"name": "Farewell Dinner", "category": "food", "day": duration_days,
         "time_of_day": "evening", "duration_hours": 2, "estimated_cost_per_person": 600,
         "description": "A memorable last dinner with local specialties.", "location": "Restaurant district"},
    ]
    # Only return activities up to duration_days
    return [a for a in base if a["day"] <= duration_days]


async def _broadcast(ws, trip_id: str, status: str, summary: str):
    if ws:
        await ws.broadcast(trip_id, {
            "agent": "Local Experience",
            "status": status,
            "summary": summary,
        })
