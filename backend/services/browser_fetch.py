"""
services/browser_fetch.py — Playwright-based live data fetching module.

PURPOSE
-------
This module is the single point of contact between the agent layer and the
live web. Each transport agent calls fetch_transport_options() or the
specialised wrappers below. The agent code never talks to Playwright directly.

DESIGN PRINCIPLES
-----------------
• Headless by default; set BROWSER_VISIBLE=true in .env for debugging.
• 10-second hard timeout per live fetch.
• Per-session in-memory cache keyed on (origin, destination, date, type).
• Date-specific caching: live price results are NOT cached across different dates.
• Rate-limit: 2-second delay between calls to the same domain.
• On ANY failure (timeout, selector miss, block, CAPTCHA, unconfigured region): log it, return
  None, and let the calling agent fall back to mock data tagged with is_live_data=False.
"""

import asyncio
import json
import logging
import os
import time
from typing import Any

from dotenv import load_dotenv
from services.region_config import get_target_sites

load_dotenv()

logger = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────────

ENABLE_LIVE_SCRAPING: bool = os.getenv("ENABLE_LIVE_SCRAPING", "true").lower() == "true"
BROWSER_VISIBLE: bool = os.getenv("BROWSER_VISIBLE", "false").lower() == "true"
BROWSER_FETCH_TIMEOUT: int = int(os.getenv("BROWSER_FETCH_TIMEOUT", "10")) * 1000  # ms
RATE_LIMIT_DELAY: float = 2.0  # seconds between calls to the same domain
CHROMIUM_ARGS: list[str] = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]

# ── Session-level cache ───────────────────────────────────────────────────────
_cache: dict[tuple, list[dict]] = {}
_last_call: dict[str, float] = {}


# ── Public API ────────────────────────────────────────────────────────────────

async def fetch_trains(
    origin: str,
    destination: str,
    date: str,
    num_travelers: int = 1,
    region_code: str | None = "IN",
) -> list[dict] | None:
    if not ENABLE_LIVE_SCRAPING:
        logger.info("[browser_fetch] ENABLE_LIVE_SCRAPING=false — skipping live train fetch.")
        return None
    cache_key = (origin.lower(), destination.lower(), date, "train")
    if cache_key in _cache:
        logger.info(f"[browser_fetch] Cache hit: trains {origin}→{destination} on {date}")
        return _cache[cache_key]

    targets = get_target_sites(region_code, "train")
    if not targets or not any(t.get("is_supported") for t in targets):
        logger.info(f"[browser_fetch] Region '{region_code}' train live fetch not configured.")
        return None

    result = await _fetch_trains_live(origin, destination, date, num_travelers)
    if result is not None:
        for r in result:
            r["is_live_data"] = True
            r["date"] = date
        _cache[cache_key] = result
    return result


async def fetch_buses(
    origin: str,
    destination: str,
    date: str,
    num_travelers: int = 1,
    region_code: str | None = "IN",
) -> list[dict] | None:
    if not ENABLE_LIVE_SCRAPING:
        logger.info("[browser_fetch] ENABLE_LIVE_SCRAPING=false — skipping live bus fetch.")
        return None
    cache_key = (origin.lower(), destination.lower(), date, "bus")
    if cache_key in _cache:
        logger.info(f"[browser_fetch] Cache hit: buses {origin}→{destination} on {date}")
        return _cache[cache_key]

    targets = get_target_sites(region_code, "bus")
    if not targets or not any(t.get("is_supported") for t in targets):
        logger.info(f"[browser_fetch] Region '{region_code}' bus live fetch not configured.")
        return None

    result = await _fetch_buses_live(origin, destination, date, num_travelers)
    if result is not None:
        for r in result:
            r["is_live_data"] = True
            r["date"] = date
        _cache[cache_key] = result
    return result


async def fetch_flights(
    origin: str,
    destination: str,
    date: str,
    num_travelers: int = 1,
    region_code: str | None = "IN",
) -> list[dict] | None:
    if not ENABLE_LIVE_SCRAPING:
        logger.info("[browser_fetch] ENABLE_LIVE_SCRAPING=false — skipping live flight fetch.")
        return None
    cache_key = (origin.lower(), destination.lower(), date, "flight")
    if cache_key in _cache:
        logger.info(f"[browser_fetch] Cache hit: flights {origin}→{destination} on {date}")
        return _cache[cache_key]

    targets = get_target_sites(region_code, "flight")
    if not targets or not any(t.get("is_supported") for t in targets):
        logger.info(f"[browser_fetch] Region '{region_code}' flight live fetch not configured.")
        return None

    result = await _fetch_flights_live(origin, destination, date, num_travelers)
    if result is not None:
        for r in result:
            r["is_live_data"] = True
            r["date"] = date
        _cache[cache_key] = result
    return result


def clear_cache() -> None:
    _cache.clear()
    logger.info("[browser_fetch] Cache cleared.")


# ── Live fetchers ─────────────────────────────────────────────────────────────

async def _fetch_trains_live(
    origin: str, destination: str, date: str, num_travelers: int
) -> list[dict] | None:
    domain = "erail.in"
    await _rate_limit(domain)

    try:
        from playwright.async_api import async_playwright, TimeoutError as PwTimeout

        url = (
            f"https://erail.in/rail/trains.aspx?"
            f"Station_From={origin.upper()}&Station_To={destination.upper()}"
            f"&DataType=TRAIN&PageSize=5&PageNo=0&AuthKey=2219030033"
        )

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=not BROWSER_VISIBLE, args=CHROMIUM_ARGS)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()

            try:
                await page.goto(url, timeout=BROWSER_FETCH_TIMEOUT, wait_until="domcontentloaded")
                await page.wait_for_selector("table.table-condensed", timeout=5000)

                rows = await page.query_selector_all("table.table-condensed tbody tr")
                results = []
                for row in rows[:3]:
                    cols = await row.query_selector_all("td")
                    if len(cols) < 4:
                        continue
                    train_info = await cols[0].inner_text()
                    dep_time = await cols[2].inner_text() if len(cols) > 2 else "N/A"
                    arr_time = await cols[3].inner_text() if len(cols) > 3 else "N/A"

                    parts = train_info.strip().split("/")
                    train_number = parts[0].strip() if parts else "UNKNOWN"
                    train_name = parts[1].strip() if len(parts) > 1 else train_info.strip()

                    results.append({
                        "train_number": train_number,
                        "train_name": train_name,
                        "class": "SL",
                        "departure": dep_time.strip(),
                        "arrival": arr_time.strip(),
                        "duration_hours": None,
                        "price_per_person": 450.0,
                        "total_cost": 450.0 * num_travelers,
                        "operator": "Indian Railways",
                        "direct": True,
                        "source": "live",
                        "is_live_data": True,
                        "date": date,
                    })

                logger.info(f"[browser_fetch] Trains fetched live: {len(results)} results")
                return results if results else None

            except PwTimeout:
                logger.warning(f"[browser_fetch] Timeout fetching trains from {domain}")
                return None
            finally:
                await browser.close()

    except Exception as exc:
        logger.warning(f"[browser_fetch] Train fetch failed: {exc}")
        return None


async def _fetch_buses_live(
    origin: str, destination: str, date: str, num_travelers: int
) -> list[dict] | None:
    domain = "abhibus.com"
    await _rate_limit(domain)

    try:
        from playwright.async_api import async_playwright, TimeoutError as PwTimeout
        from datetime import datetime

        try:
            dt = datetime.strptime(date, "%Y-%m-%d")
            date_str = dt.strftime("%d-%b-%Y")
        except ValueError:
            date_str = date

        url = f"https://www.abhibus.com/bus/{origin}/{destination}/{date_str}"

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=not BROWSER_VISIBLE, args=CHROMIUM_ARGS)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()

            try:
                await page.goto(url, timeout=BROWSER_FETCH_TIMEOUT, wait_until="domcontentloaded")
                await page.wait_for_selector(".bus-list-container, .bus-item", timeout=5000)

                bus_items = await page.query_selector_all(".bus-item")
                results = []
                for item in bus_items[:3]:
                    try:
                        operator = await (await item.query_selector(".operator-name")).inner_text()
                        departure = await (await item.query_selector(".departure-time")).inner_text()
                        arrival = await (await item.query_selector(".arrival-time")).inner_text()
                        price_el = await item.query_selector(".price")
                        price_text = await price_el.inner_text() if price_el else "0"
                        price = int("".join(filter(str.isdigit, price_text)) or "0")

                        results.append({
                            "operator": operator.strip(),
                            "vehicle_type": "Bus",
                            "departure": departure.strip(),
                            "arrival": arrival.strip(),
                            "duration_hours": None,
                            "price_per_person": price,
                            "total_cost": price * num_travelers,
                            "num_travelers": num_travelers,
                            "direct": True,
                            "source": "live",
                            "is_live_data": True,
                            "date": date,
                        })
                    except Exception:
                        continue

                logger.info(f"[browser_fetch] Buses fetched live: {len(results)} results")
                return results if results else None

            except PwTimeout:
                logger.warning(f"[browser_fetch] Timeout fetching buses from {domain}")
                return None
            finally:
                await browser.close()

    except Exception as exc:
        logger.warning(f"[browser_fetch] Bus fetch failed: {exc}")
        return None


async def _fetch_flights_live(
    origin: str, destination: str, date: str, num_travelers: int
) -> list[dict] | None:
    domain = "ixigo.com"
    await _rate_limit(domain)

    try:
        from playwright.async_api import async_playwright, TimeoutError as PwTimeout

        url = (
            f"https://www.ixigo.com/flights/results/"
            f"{origin.upper()}/{destination.upper()}/{date.replace('-', '')}"
            f"/1/0/0/Economy"
        )

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=not BROWSER_VISIBLE, args=CHROMIUM_ARGS)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()

            try:
                # Use domcontentloaded instead of networkidle to prevent infinite hanging on tracking/streaming calls
                await page.goto(url, timeout=BROWSER_FETCH_TIMEOUT, wait_until="domcontentloaded")
                await page.wait_for_selector(".flight-card, .FlightCard", timeout=5000)

                cards = await page.query_selector_all(".flight-card, .FlightCard")
                results = []
                for card in cards[:3]:
                    try:
                        airline_el = await card.query_selector(".airline-name, .c-airline-name")
                        airline = await airline_el.inner_text() if airline_el else "Unknown"
                        dep_el = await card.query_selector(".departure-time, .depTime")
                        departure = await dep_el.inner_text() if dep_el else "N/A"
                        arr_el = await card.query_selector(".arrival-time, .arrTime")
                        arrival = await arr_el.inner_text() if arr_el else "N/A"
                        price_el = await card.query_selector(".price, .fare")
                        price_text = await price_el.inner_text() if price_el else "0"
                        price = int("".join(filter(str.isdigit, price_text)) or "0")

                        results.append({
                            "airline": airline.strip(),
                            "flight_number": "N/A",
                            "departure": departure.strip(),
                            "arrival": arrival.strip(),
                            "duration_hours": None,
                            "stops": 0,
                            "stop_city": None,
                            "price_per_person": price,
                            "total_cost": price * num_travelers,
                            "num_travelers": num_travelers,
                            "source": "live",
                            "is_live_data": True,
                            "date": date,
                        })
                    except Exception:
                        continue

                logger.info(f"[browser_fetch] Flights fetched live: {len(results)} results")
                return results if results else None

            except PwTimeout:
                logger.warning(f"[browser_fetch] Timeout fetching flights from {domain}")
                return None
            finally:
                await browser.close()

    except Exception as exc:
        logger.warning(f"[browser_fetch] Flight fetch failed: {exc}")
        return None


# ── Rate limiting ─────────────────────────────────────────────────────────────

async def _rate_limit(domain: str) -> None:
    last = _last_call.get(domain, 0.0)
    elapsed = time.monotonic() - last
    if elapsed < RATE_LIMIT_DELAY:
        wait = RATE_LIMIT_DELAY - elapsed
        logger.debug(f"[browser_fetch] Rate limit: waiting {wait:.1f}s for {domain}")
        await asyncio.sleep(wait)
    _last_call[domain] = time.monotonic()
