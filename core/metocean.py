"""
Live Route Metocean (Wave, Wind & Ocean Current) Fetcher.
Uses Open-Meteo Marine & Weather Forecast APIs (free, no API key) with
SQLite caching (3-hour TTL) and silent offline fallback.
"""

import json
import os
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

CACHE_DB_PATH = os.path.join("data", "route_cache.db")
MARINE_API_URL = "https://marine-api.open-meteo.com/v1/marine"
WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"
METOCEAN_TTL_SECONDS = 3 * 3600
DEFAULT_WEATHER_FACTOR = 1.08

_db_lock = threading.Lock()


def _get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(CACHE_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(CACHE_DB_PATH, check_same_thread=False)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS metocean_cache (cache_key TEXT PRIMARY KEY, payload TEXT, created_at REAL)"
    )
    conn.commit()
    return conn


def _cache_get(key: str) -> Optional[Dict[str, Any]]:
    with _db_lock:
        conn = _get_conn()
        row = conn.execute(
            "SELECT payload, created_at FROM metocean_cache WHERE cache_key = ?", (key,)
        ).fetchone()
        conn.close()
        if not row:
            return None
        payload, created_at = row
        if time.time() - float(created_at) > METOCEAN_TTL_SECONDS:
            return None
        return json.loads(payload)


def _cache_set(key: str, data: Dict[str, Any]) -> None:
    with _db_lock:
        conn = _get_conn()
        conn.execute(
            "INSERT OR REPLACE INTO metocean_cache (cache_key, payload, created_at) VALUES (?, ?, ?)",
            (key, json.dumps(data), time.time()),
        )
        conn.commit()
        conn.close()


def wind_knots_to_beaufort(knots: float) -> int:
    """Converts wind speed in knots to WMO Beaufort scale (0-12)."""
    thresholds = [1, 4, 7, 11, 17, 22, 28, 34, 41, 48, 56, 64]
    for b, limit in enumerate(thresholds):
        if knots < limit:
            return b
    return 12


def compute_weather_factor(wave_height_m: float, wind_speed_knots: float) -> float:
    """Computes Admiralty sea-state weather penalty: 1.0 + 0.05 * Beaufort + 0.02 * Hs."""
    bft = wind_knots_to_beaufort(max(0.0, float(wind_speed_knots)))
    factor = 1.0 + 0.05 * bft + 0.02 * max(0.0, float(wave_height_m))
    return round(min(max(factor, 1.0), 2.0), 3)


def sample_route_waypoints(
    coords: Optional[List[List[float]]], max_points: int = 6
) -> List[Tuple[float, float]]:
    """Samples up to `max_points` evenly spaced (lat, lng) waypoints from [lng, lat] route coords."""
    if not coords:
        return []
    n = len(coords)
    if n <= max_points:
        return [(round(float(pt[1]), 2), round(float(pt[0]), 2)) for pt in coords]
    indices = [round(i * (n - 1) / (max_points - 1)) for i in range(max_points)]
    return [(round(float(coords[idx][1]), 2), round(float(coords[idx][0]), 2)) for idx in indices]


def _normalize_batch_response(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return [data]
    return []


def _fallback_summary(waypoints_count: int = 0) -> Dict[str, Any]:
    return {
        "weather_factor": DEFAULT_WEATHER_FACTOR,
        "avg_wave_height_m": 1.5,
        "avg_wind_knots": 12.0,
        "avg_current_knots": 0.3,
        "avg_beaufort": 3.0,
        "waypoints_sampled": waypoints_count,
        "source": "fallback",
    }


def get_route_metocean(
    coords: Optional[List[List[float]]],
    max_points: int = 6,
    use_live: bool = True,
    timeout: float = 3.0,
) -> Dict[str, Any]:
    """
    Fetches or reads cached Open-Meteo marine + wind conditions along route waypoints.
    Always falls back cleanly to DEFAULT_WEATHER_FACTOR (1.08) if offline or unavailable.
    """
    waypoints = sample_route_waypoints(coords, max_points=max_points)
    if not waypoints:
        return _fallback_summary(0)

    cache_key = "route:" + "|".join(f"{lat:.1f},{lng:.1f}" for lat, lng in waypoints)
    cached = _cache_get(cache_key)
    if cached:
        cached["source"] = "open-meteo-cache"
        return cached

    if not use_live:
        return _fallback_summary(len(waypoints))

    lats = ",".join(str(lat) for lat, _ in waypoints)
    lngs = ",".join(str(lng) for _, lng in waypoints)

    try:
        m_resp = requests.get(
            MARINE_API_URL,
            params={
                "latitude": lats,
                "longitude": lngs,
                "current": "wave_height,ocean_current_velocity",
            },
            timeout=timeout,
        )
        m_resp.raise_for_status()
        w_resp = requests.get(
            WEATHER_API_URL,
            params={
                "latitude": lats,
                "longitude": lngs,
                "current": "wind_speed_10m",
                "wind_speed_unit": "kn",
            },
            timeout=timeout,
        )
        w_resp.raise_for_status()

        marine_items = _normalize_batch_response(m_resp.json())
        weather_items = _normalize_batch_response(w_resp.json())

        waves = [
            float(item.get("current", {}).get("wave_height"))
            for item in marine_items
            if item.get("current", {}).get("wave_height") is not None
        ]
        currents_kmh = [
            float(item.get("current", {}).get("ocean_current_velocity"))
            for item in marine_items
            if item.get("current", {}).get("ocean_current_velocity") is not None
        ]
        winds = [
            float(item.get("current", {}).get("wind_speed_10m"))
            for item in weather_items
            if item.get("current", {}).get("wind_speed_10m") is not None
        ]

        if not waves and not winds:
            return _fallback_summary(len(waypoints))

        avg_wave = sum(waves) / len(waves) if waves else 1.5
        avg_wind = sum(winds) / len(winds) if winds else 12.0
        avg_curr_kts = ((sum(currents_kmh) / len(currents_kmh)) * 0.539957) if currents_kmh else 0.3
        avg_bft = float(wind_knots_to_beaufort(avg_wind))
        wf = compute_weather_factor(avg_wave, avg_wind)

        result = {
            "weather_factor": wf,
            "avg_wave_height_m": round(avg_wave, 2),
            "avg_wind_knots": round(avg_wind, 1),
            "avg_current_knots": round(avg_curr_kts, 2),
            "avg_beaufort": avg_bft,
            "waypoints_sampled": len(waypoints),
            "source": "open-meteo-live",
        }
        _cache_set(cache_key, result)
        return result
    except Exception:
        return _fallback_summary(len(waypoints))
