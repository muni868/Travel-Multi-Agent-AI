"""
agents/parser.py — Parser Agent.

ROLE: Takes the user's free-text trip request and converts it to structured
JSON. Improvements:
  • duration_was_inferred: true when the user didn't specify days (LLM picks a sensible default)
  • budget_was_specified: false when no budget mentioned (downstream uses savings suggestion)
  • is_round_trip: true when user implies returning to origin
"""

import json
import logging
import re
from datetime import datetime, timedelta

from langchain_core.messages import HumanMessage, SystemMessage

from agents.llm_client import get_llm

logger = logging.getLogger(__name__)

PARSER_SYSTEM_PROMPT = """You are a global travel request parser.
Extract structured information from the user's trip request and return ONLY valid JSON.

Today's date: {today}

Return this exact JSON schema (no markdown, no explanation, just raw JSON):
{{
  "origin": "string — the starting city/village/town",
  "destination": "string — the destination city/state/country",
  "origin_country": "string — country name of origin (e.g. India, United States, Japan)",
  "destination_country": "string — country name of destination (e.g. United States, India, France)",
  "is_international": true|false — true if origin and destination are in different countries,
  "start_date": "YYYY-MM-DD — infer from context ('tomorrow', 'next Monday', etc.). Default to tomorrow.",
  "duration_days": number — how many days (see rule below),
  "duration_was_inferred": true|false — set true if the user did NOT explicitly mention a number of days,
  "num_travelers": number — number of travelers (default 1 if not mentioned),
  "budget_total": number or null — total budget in local currency / INR. Set to null if not mentioned AT ALL,
  "budget_was_specified": true|false — false if budget_total is null,
  "is_round_trip": true|false — true if request implies returning to origin (keywords: "round trip", "and back", "return", "coming back", "return journey"),
  "interests": ["list", "of", "interests"] — e.g. temples, food, adventure, history, beaches,
  "transport_preference": "flight" | "train" | "bus" | "any",
  "region": "IN" | "EU" | "US" | "GLOBAL",
  "country": "string — country name of destination"
}}

Duration rule:
- If the user explicitly states a number of days, use it and set duration_was_inferred=false.
- If NOT mentioned, estimate a sensible duration based on destination distance/complexity:
    • Nearby city (same state, <300 km): 2-3 days
    • Medium distance (same country, 300-1000 km): 4-5 days
    • Long distance or elaborate destination (>1000 km, international, or known tourist hub): 5-7 days
  Set duration_was_inferred=true in this case.

Budget rule:
- If the user mentions a specific budget amount, use it and set budget_was_specified=true.
- If no budget mentioned, set budget_total=null and budget_was_specified=false.

International rule:
- Set is_international=true if origin_country and destination_country are different (e.g. Hyderabad, India -> Michigan, USA).
- Set region="GLOBAL" or "US"/"EU" for international destinations outside India.

Other rules:
- If origin not mentioned, use the user's home city if provided, else "New Delhi".
- transport_preference defaults to "any" if not stated.
- Default origin_country to "India" if origin is inside India.
- Always return valid parseable JSON. Do not include markdown code fences."""


async def parse_trip_request(
    request_text: str,
    user_home_city: str | None = None,
    transport_preference: str | None = None,
) -> dict:
    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    system_prompt = PARSER_SYSTEM_PROMPT.format(today=today)
    if user_home_city:
        system_prompt += f"\n\nThe user's home city/village is: {user_home_city}"

    llm = get_llm(temperature=0.0)

    try:
        response = await llm.ainvoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=request_text),
        ])
        raw = response.content.strip()
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)

        parsed = json.loads(raw)
        logger.info(f"[Parser] Parsed trip: {parsed}")

        if transport_preference and transport_preference != "any":
            parsed["transport_preference"] = transport_preference

        result = _apply_defaults(parsed, tomorrow)

        if result.get("duration_was_inferred"):
            logger.info(f"[Parser] Duration not specified — inferred {result['duration_days']} days for '{result.get('destination')}'")
        if not result.get("budget_was_specified"):
            logger.info(f"[Parser] No budget specified — plan will use mid-tier defaults with savings suggestion")
        if result.get("is_round_trip"):
            logger.info(f"[Parser] Round trip detected for {result.get('origin')} ↔ {result.get('destination')}")

        return result

    except Exception as exc:
        logger.error(f"[Parser] Parse failed: {exc}. Using defaults.")
        return _default_parse(request_text, tomorrow, transport_preference)


def _apply_defaults(parsed: dict, tomorrow: str) -> dict:
    if not parsed.get("origin"):
        parsed["origin"] = "New Delhi"
    if not parsed.get("destination"):
        parsed["destination"] = "Mumbai"
    if not parsed.get("origin_country"):
        parsed["origin_country"] = "India"
    if not parsed.get("destination_country"):
        parsed["destination_country"] = parsed.get("country") or "India"
    if not parsed.get("start_date"):
        parsed["start_date"] = tomorrow
    if not parsed.get("num_travelers"):
        parsed["num_travelers"] = 1
    if not parsed.get("interests"):
        parsed["interests"] = ["sightseeing"]
    if not parsed.get("transport_preference"):
        parsed["transport_preference"] = "any"
    if not parsed.get("region"):
        parsed["region"] = "IN"
    if not parsed.get("country"):
        parsed["country"] = parsed.get("destination_country") or "India"

    # ── Hard-coded international destination detection safeguard ──────────────
    # The LLM sometimes fails to set destination_country correctly for well-known
    # foreign places (US states, EU capitals, etc.) — catch these cases with a
    # rule-based lookup BEFORE computing is_international.
    destination_str = (parsed.get("destination") or "").lower()
    _US_STATES = {
        "michigan", "california", "new york", "texas", "florida", "illinois",
        "ohio", "pennsylvania", "georgia", "north carolina", "new jersey",
        "virginia", "washington", "arizona", "massachusetts", "tennessee",
        "indiana", "colorado", "maryland", "nevada", "oregon", "missouri",
        "alabama", "utah", "kentucky", "connecticut", "minnesota", "oklahoma",
        "iowa", "mississippi", "arkansas", "kansas", "new mexico", "nebraska",
        "wyoming", "west virginia", "hawaii", "alaska", "detroit", "chicago",
        "los angeles", "houston", "phoenix", "philadelphia", "san antonio",
        "san diego", "dallas", "san jose", "austin", "jacksonville", "boston",
        "seattle", "denver", "nashville", "portland", "las vegas", "memphis",
        "new orleans", "baltimore", "louisville", "milwaukee",
    }
    _EU_PLACES = {
        "london", "paris", "berlin", "madrid", "rome", "amsterdam", "zurich",
        "vienna", "brussels", "lisbon", "oslo", "stockholm", "copenhagen",
        "dublin", "milan", "barcelona", "munich", "frankfurt", "prague",
        "budapest", "warsaw", "athens", "istanbul", "uk", "france", "germany",
        "spain", "italy", "netherlands", "portugal", "europe",
    }
    _OTHER_INTL = {
        "tokyo", "osaka", "beijing", "shanghai", "singapore", "sydney",
        "melbourne", "dubai", "abu dhabi", "toronto", "vancouver", "montreal",
        "nairobi", "johannesburg", "cairo", "riyadh", "bangkok", "kuala lumpur",
        "jakarta", "manila", "seoul", "hong kong", "new zealand", "canada",
        "australia", "japan", "china", "uae", "united arab emirates",
        "south africa", "kenya", "egypt", "saudi arabia", "thailand",
        "malaysia", "indonesia", "philippines", "south korea",
    }

    origin_str = (parsed.get("origin") or "").lower()
    # Only apply this safeguard when origin appears to be in India
    _INDIA_ORIGINS = {
        "hyderabad", "delhi", "mumbai", "bangalore", "bengaluru", "chennai",
        "kolkata", "pune", "ahmedabad", "jaipur", "surat", "lucknow",
        "kochi", "cochin", "visakhapatnam", "vizag", "new delhi", "india",
    }
    origin_is_india = any(c in origin_str for c in _INDIA_ORIGINS) or \
        (parsed.get("origin_country") or "").lower().strip() == "india"

    if origin_is_india:
        if any(us in destination_str for us in _US_STATES):
            parsed["destination_country"] = "United States"
            parsed["is_international"] = True
            parsed["region"] = "US"
            logger.info(f"[Parser] Hard-coded rule: '{parsed['destination']}' detected as US destination → is_international=True")
        elif any(eu in destination_str for eu in _EU_PLACES):
            parsed["destination_country"] = "Europe"
            parsed["is_international"] = True
            parsed["region"] = "EU"
            logger.info(f"[Parser] Hard-coded rule: '{parsed['destination']}' detected as EU destination → is_international=True")
        elif any(oth in destination_str for oth in _OTHER_INTL):
            parsed["destination_country"] = parsed.get("destination_country") or "International"
            parsed["is_international"] = True
            parsed["region"] = "GLOBAL"
            logger.info(f"[Parser] Hard-coded rule: '{parsed['destination']}' detected as international destination → is_international=True")

    # ── LLM-based international detection (fallback if rule didn't fire) ──────
    orig_c = (parsed.get("origin_country") or "India").lower().strip()
    dest_c = (parsed.get("destination_country") or "India").lower().strip()
    is_intl = (orig_c != dest_c) or bool(parsed.get("is_international", False))
    parsed["is_international"] = is_intl

    if is_intl and parsed.get("region") == "IN":
        if "united states" in dest_c or "usa" in dest_c or "us" in dest_c:
            parsed["region"] = "US"
        elif any(c in dest_c for c in ["france", "germany", "uk", "italy", "spain", "europe", "netherlands", "portugal"]):
            parsed["region"] = "EU"
        else:
            parsed["region"] = "GLOBAL"

    # duration_days: may be inferred by LLM; fall back to 3 only if completely missing
    if not parsed.get("duration_days"):
        parsed["duration_days"] = 5 if is_intl else 3
        parsed["duration_was_inferred"] = True
    parsed["duration_was_inferred"] = bool(parsed.get("duration_was_inferred", False))

    # budget_was_specified / budget_total
    budget_raw = parsed.get("budget_total")
    if budget_raw is None or budget_raw == 0:
        parsed["budget_total"] = None
        parsed["budget_was_specified"] = False
    else:
        parsed["budget_total"] = float(budget_raw)
        parsed["budget_was_specified"] = parsed.get("budget_was_specified", True)

    # round trip
    parsed["is_round_trip"] = bool(parsed.get("is_round_trip", False))

    # Ensure numeric types
    parsed["duration_days"] = int(parsed.get("duration_days") or (5 if is_intl else 3))
    parsed["num_travelers"] = int(parsed.get("num_travelers") or 1)

    return parsed



def _default_parse(request_text: str, tomorrow: str, transport_preference: str | None) -> dict:
    return {
        "origin": "New Delhi",
        "destination": "unknown",
        "origin_country": "India",
        "destination_country": "India",
        "is_international": False,
        "start_date": tomorrow,
        "duration_days": 3,
        "duration_was_inferred": True,
        "num_travelers": 1,
        "budget_total": None,
        "budget_was_specified": False,
        "is_round_trip": False,
        "interests": ["sightseeing"],
        "transport_preference": transport_preference or "any",
        "region": "IN",
        "country": "India",
        "_parse_error": True,
        "_original_request": request_text,
    }
