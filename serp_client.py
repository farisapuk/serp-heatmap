"""
serp_client.py — Wraps the SerpAPI Google Search endpoint.
Handles organic results, local pack, and map pack extraction.
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
SERPAPI_ENDPOINT = "https://serpapi.com/search"


def query_serp(keyword: str, location: str) -> dict:
    """
    Query SerpAPI for a keyword at a given location.
    location can be a zip code, city name, neighborhood, or GPS "lat,lng" string.

    Returns a dict with:
        organic_rank: int | None
        local_pack_rank: int | None
        map_pack_rank: int | None
        url: str | None
        raw: dict (full API response)
    """
    params = {
        "engine": "google",
        "q": keyword,
        "location": location,
        "api_key": SERPAPI_KEY,
        "num": 20,
        "hl": "en",
        "gl": "us",
    }

    try:
        response = requests.get(SERPAPI_ENDPOINT, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as e:
        raise RuntimeError(f"SerpAPI request failed: {e}")

    return _parse_results(data)


def _parse_results(data: dict) -> dict:
    """Extract ranking positions and top URL from raw SerpAPI response."""
    result = {
        "organic_rank": None,
        "local_pack_rank": None,
        "map_pack_rank": None,
        "url": None,
        "raw": data,
    }

    # --- Organic results ---
    organic = data.get("organic_results", [])
    if organic:
        result["url"] = organic[0].get("link")
        result["organic_rank"] = 1  # position of first organic result

    # --- Local pack (local_results) ---
    local_results = data.get("local_results", [])
    if local_results:
        result["local_pack_rank"] = 1  # first entry in local pack

    # --- Map pack (maps_results or local_results with type=maps) ---
    map_results = data.get("maps_results", local_results)
    if map_results:
        result["map_pack_rank"] = 1

    return result
