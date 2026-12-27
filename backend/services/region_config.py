"""
services/region_config.py — Region and Country Scraping Target Configuration.

ROLE: Maps geographic regions/countries to target web sites for browser_fetch.
Enables global scalability by cleanly decoupling target site configurations
from core agent logic.
"""

from typing import TypedDict


class ScrapingTarget(TypedDict):
    domain: str
    name: str
    mode: str           # "train" | "bus" | "flight"
    search_url_template: str
    is_supported: bool
    note: str | None


class RegionConfig(TypedDict):
    region_code: str    # e.g. "IN", "EU", "US", "GLOBAL"
    region_name: str
    targets: dict[str, list[ScrapingTarget]] # mode -> list of targets


# ── Region Mapping Registry ───────────────────────────────────────────────────

REGION_REGISTRY: dict[str, RegionConfig] = {
    "IN": {
        "region_code": "IN",
        "region_name": "India",
        "targets": {
            "train": [
                {
                    "domain": "erail.in",
                    "name": "eRail India",
                    "mode": "train",
                    "search_url_template": "https://erail.in/trains-between-stations/{origin}/{destination}",
                    "is_supported": True,
                    "note": None,
                }
            ],
            "bus": [
                {
                    "domain": "abhibus.com",
                    "name": "AbhiBus",
                    "mode": "bus",
                    "search_url_template": "https://www.abhibus.com/bus_search/{origin}/{destination}",
                    "is_supported": True,
                    "note": None,
                }
            ],
            "flight": [
                {
                    "domain": "google.com/travel/flights",
                    "name": "Google Flights",
                    "mode": "flight",
                    "search_url_template": "https://www.google.com/travel/flights?q=flights+from+{origin}+to+{destination}",
                    "is_supported": True,
                    "note": None,
                }
            ],
        },
    },
    "EU": {
        "region_code": "EU",
        "region_name": "Europe",
        "targets": {
            "train": [
                {
                    "domain": "raileurope.com",
                    "name": "Rail Europe",
                    "mode": "train",
                    "search_url_template": "https://www.raileurope.com/search?from={origin}&to={destination}",
                    "is_supported": False,
                    "note": "Live fetch target for Rail Europe in Phase 2B config.",
                }
            ],
            "bus": [
                {
                    "domain": "flixbus.com",
                    "name": "FlixBus",
                    "mode": "bus",
                    "search_url_template": "https://www.flixbus.com/search?from={origin}&to={destination}",
                    "is_supported": False,
                    "note": "Live fetch target for FlixBus in Phase 2B config.",
                }
            ],
            "flight": [
                {
                    "domain": "google.com/travel/flights",
                    "name": "Google Flights EU",
                    "mode": "flight",
                    "search_url_template": "https://www.google.com/travel/flights",
                    "is_supported": True,
                    "note": None,
                }
            ],
        },
    },
    "US": {
        "region_code": "US",
        "region_name": "United States / North America",
        "targets": {
            "train": [
                {
                    "domain": "amtrak.com",
                    "name": "Amtrak",
                    "mode": "train",
                    "search_url_template": "https://www.amtrak.com",
                    "is_supported": False,
                    "note": "Live fetch target for Amtrak in Phase 2B config.",
                }
            ],
            "bus": [
                {
                    "domain": "greyhound.com",
                    "name": "Greyhound",
                    "mode": "bus",
                    "search_url_template": "https://www.greyhound.com",
                    "is_supported": False,
                    "note": "Live fetch target for Greyhound in Phase 2B config.",
                }
            ],
            "flight": [
                {
                    "domain": "google.com/travel/flights",
                    "name": "Google Flights US",
                    "mode": "flight",
                    "search_url_template": "https://www.google.com/travel/flights",
                    "is_supported": True,
                    "note": None,
                }
            ],
        },
    },
    "GLOBAL": {
        "region_code": "GLOBAL",
        "region_name": "International / Global",
        "targets": {
            "flight": [
                {
                    "domain": "google.com/travel/flights",
                    "name": "Google Flights International",
                    "mode": "flight",
                    "search_url_template": "https://www.google.com/travel/flights?q=flights+from+{origin}+to+{destination}",
                    "is_supported": True,
                    "note": "International route & layover search target.",
                },
                {
                    "domain": "skyscanner.com",
                    "name": "Skyscanner",
                    "mode": "flight",
                    "search_url_template": "https://www.skyscanner.com/transport/flights/{origin}/{destination}",
                    "is_supported": True,
                    "note": "Aggregator route search fallback.",
                },
            ],
        },
    },
}


# ── Per-Country Last-Mile Transport Configuration ──────────────────────────────

LAST_MILE_CONFIG: dict[str, list[str]] = {
    "US": ["rental_car", "amtrak", "bus", "domestic_flight"],
    "USA": ["rental_car", "amtrak", "bus", "domestic_flight"],
    "UNITED STATES": ["rental_car", "amtrak", "bus", "domestic_flight"],
    "EU": ["rail_pass", "flixbus", "rental_car", "domestic_flight"],
    "EUROPE": ["rail_pass", "flixbus", "rental_car", "domestic_flight"],
    "AU": ["domestic_flight", "rental_car", "bus"],
    "AUSTRALIA": ["domestic_flight", "rental_car", "bus"],
    "IN": ["train", "bus", "cab", "domestic_flight"],
    "INDIA": ["train", "bus", "cab", "domestic_flight"],
    "DEFAULT": ["rental_car", "bus", "train", "domestic_flight"],
}


def get_region_config(region_code: str | None) -> RegionConfig:
    """Return region config for region code (defaults to IN if unmapped)."""
    code = (region_code or "IN").upper()
    return REGION_REGISTRY.get(code, REGION_REGISTRY.get("GLOBAL", REGION_REGISTRY["IN"]))


def get_target_sites(region_code: str | None, mode: str) -> list[ScrapingTarget]:
    """Get scraping targets for a region and transport mode."""
    cfg = get_region_config(region_code)
    return cfg["targets"].get(mode, [])


def get_last_mile_modes(country: str | None) -> list[str]:
    """Return common/realistic last-mile transport modes for a given destination country."""
    c = (country or "DEFAULT").upper().strip()
    return LAST_MILE_CONFIG.get(c, LAST_MILE_CONFIG["DEFAULT"])

