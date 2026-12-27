"""
agents/llm_client.py — Shared Groq LLM client factory & response helpers.

All agents import `get_llm()` from here so the model name, API key,
and timeouts are configured in exactly one place.
"""

import os
import re
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


def get_llm(temperature: float = 0.2) -> ChatGroq:
    """
    Return a configured ChatGroq client.

    Model is read from GROQ_MODEL env var (defaults to openai/gpt-oss-120b).
    Includes a 30-second request_timeout and max 2 retries to prevent network hangs.
    """
    return ChatGroq(
        api_key=os.getenv("GROQ_API_KEY"),
        model=os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL),
        temperature=temperature,
        request_timeout=30.0,
        max_retries=2,
    )


def extract_json_text(raw: str) -> str:
    """
    Strip reasoning tags (<think>...</think>), markdown code fences, and
    any surrounding prose so `json.loads()` succeeds reliably across models.
    """
    if not raw:
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", str(raw), flags=re.DOTALL | re.IGNORECASE).strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        cleaned = re.sub(r"```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE).strip()

    # If surrounding prose remains, slice from the first JSON opener to its matching closer.
    obj_start = cleaned.find("{")
    obj_end = cleaned.rfind("}")
    arr_start = cleaned.find("[")
    arr_end = cleaned.rfind("]")

    candidates = []
    if obj_start != -1 and obj_end > obj_start:
        candidates.append((obj_start, cleaned[obj_start:obj_end + 1]))
    if arr_start != -1 and arr_end > arr_start:
        candidates.append((arr_start, cleaned[arr_start:arr_end + 1]))

    if candidates:
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1].strip()
    return cleaned
