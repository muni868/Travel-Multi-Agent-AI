"""
agents/llm_client.py — Shared Groq LLM client factory.

All agents import `get_llm()` from here so the model name, API key,
and timeouts are configured in exactly one place.
"""

import os
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()


def get_llm(temperature: float = 0.2) -> ChatGroq:
    """
    Return a configured ChatGroq client.

    Model is read from GROQ_MODEL env var (defaults to llama-3.3-70b-versatile).
    Includes a 30-second request_timeout and max 2 retries to prevent network hangs.
    """
    return ChatGroq(
        api_key=os.getenv("GROQ_API_KEY"),
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        temperature=temperature,
        request_timeout=30.0,
        max_retries=2,
    )
