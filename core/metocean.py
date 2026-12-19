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


def _wrap_lng(lng: float) -> float:
    """Normalizes longitude into [-180.0, 180.0] for Open-Meteo and basin lookup."""
    return ((float(lng) + 180.0) % 360.0) - 180.0


def sample_route_waypoints(
    coords: Optional[List[List[float]]], max_points: int = 6
) -> List[Tuple[float, float]]:
    """Samples up to `max_points` evenly spaced (lat, lng) waypoints from [lng, lat] route coords."""
    if not coords:
        return []
    n = len(coords)
    if n <= max_points:
        return [(round(float(pt[1]), 2), round(_wrap_lng(float(pt[0])), 2)) for pt in coords]
    indices = [round(i * (n - 1) / (max_points - 1)) for i in range(max_points)]
    return [(round(float(coords[idx][1]), 2), round(_wrap_lng(float(coords[idx][0])), 2)) for idx in indices]


def _normalize_batch_response(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return [data]
    return []


def classify_sea_region(lat: float, lng: float) -> str:
    """Maps (lat, lng) coordinates to the major maritime sea or ocean basin."""
    # Enclosed & regional seas first (ordered most specific -> broadest)
    if 12.0 <= lat <= 30.0 and 32.0 <= lng <= 44.0:
        return "Red Sea"
    if 23.5 <= lat <= 30.5 and 47.5 <= lng <= 57.0:
        return "Persian Gulf"
    if 30.0 <= lat <= 46.0 and -6.0 <= lng <= 36.5:
        return "Mediterranean Sea"
    if 40.5 <= lat <= 47.5 and 27.0 <= lng <= 42.0:
        return "Black Sea"
    if 53.5 <= lat <= 66.0 and 9.5 <= lng <= 30.5:
        return "Baltic Sea"
    if 48.5 <= lat <= 51.5 and -5.5 <= lng <= 2.5:
        return "English Channel"
    if 51.0 <= lat <= 61.5 and -4.0 <= lng <= 9.5:
        return "North Sea"
    if 18.0 <= lat <= 30.5 and -98.0 <= lng <= -80.5:
        return "Gulf of Mexico"
    if 9.0 <= lat <= 23.0 and -89.0 <= lng <= -59.0:
        return "Caribbean Sea"
    if 5.0 <= lat <= 25.5 and 45.0 <= lng <= 78.0:
        return "Arabian Sea"
    if 5.0 <= lat <= 23.0 and 78.0 < lng <= 99.0:
        return "Bay of Bengal"
    if 0.0 <= lat <= 25.0 and 99.0 < lng <= 122.0:
        return "South China Sea"
    if 24.0 <= lat <= 35.0 and 118.0 <= lng <= 131.0:
        return "East China Sea"
    if 34.0 <= lat <= 52.0 and 127.0 <= lng <= 143.0:
        return "Sea of Japan"
    if -11.0 <= lat < 0.0 and 104.0 <= lng <= 135.0:
        return "Java / Banda Sea"
    if -2.0 <= lat <= 7.0 and -8.0 <= lng <= 12.0:
        return "Gulf of Guinea"
    if -38.0 <= lat <= -31.5 and 14.0 <= lng <= 28.0:
        return "Cape of Good Hope / Agulhas"

    # Polar & major ocean basins
    if lat >= 66.5:
        return "Arctic Ocean"
    if lat <= -58.0:
        return "Southern Ocean"
    if 20.0 <= lng <= 147.0 and lat < 30.0:
        return "Indian Ocean"
    if -70.0 <= lng < 20.0:
        return "North Atlantic Ocean" if lat >= 0 else "South Atlantic Ocean"
    return "North Pacific Ocean" if lat >= 0 else "South Pacific Ocean"


def _sea_state_label(beaufort: float) -> str:
    if beaufort <= 2:
        return "Calm"
    if beaufort <= 5:
        return "Moderate"
    return "Rough / Stormy"


def _fallback_summary(waypoints_count: int = 0) -> Dict[str, Any]:
    return {
        "weather_factor": DEFAULT_WEATHER_FACTOR,
        "fuel_penalty_pct": round((DEFAULT_WEATHER_FACTOR - 1.0) * 100.0, 1),
        "sea_state_label": "Moderate",
        "avg_wave_height_m": 1.5,
        "avg_wind_knots": 12.0,
        "avg_current_knots": 0.3,
        "avg_sea_level_m": 0.0,
        "avg_beaufort": 3.0,
        "waypoints_sampled": waypoints_count,
        "sea_regions": [],
        "waypoints": [],
        "source": "fallback",
    }


def get_route_metocean(
    coords: Optional[List[List[float]]],
    max_points: int = 8,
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

    cache_key = "route_v3:" + "|".join(f"{lat:.1f},{lng:.1f}" for lat, lng in waypoints)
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
                "current": "wave_height,ocean_current_velocity,sea_level_height_msl",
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

        wp_rows = []
        waves, currents_kmh, sea_levels, winds = [], [], [], []
        by_region: Dict[str, List[Dict[str, Any]]] = {}

        for idx, (lat, lng) in enumerate(waypoints):
            m_cur = marine_items[idx].get("current", {}) if idx < len(marine_items) else {}
            w_cur = weather_items[idx].get("current", {}) if idx < len(weather_items) else {}
            wh = m_cur.get("wave_height")
            oc = m_cur.get("ocean_current_velocity")
            sl = m_cur.get("sea_level_height_msl")
            ws = w_cur.get("wind_speed_10m")
            if wh is not None:
                waves.append(float(wh))
            if oc is not None:
                currents_kmh.append(float(oc))
            if sl is not None:
                sea_levels.append(float(sl))
            if ws is not None:
                winds.append(float(ws))

            ws_val = float(ws) if ws is not None else 12.0
            region = classify_sea_region(lat, lng)
            wp_entry = {
                "waypoint": idx + 1,
                "sea_region": region,
                "lat": lat,
                "lng": lng,
                "wave_height_m": round(float(wh), 2) if wh is not None else None,
                "wind_knots": round(ws_val, 1) if ws is not None else None,
                "beaufort": wind_knots_to_beaufort(ws_val) if ws is not None else None,
                "current_knots": round(float(oc) * 0.539957, 2) if oc is not None else None,
                "sea_level_m": round(float(sl), 2) if sl is not None else None,
            }
            wp_rows.append(wp_entry)
            by_region.setdefault(region, []).append(wp_entry)

        if not waves and not winds:
            return _fallback_summary(len(waypoints))

        avg_wave = sum(waves) / len(waves) if waves else 1.5
        avg_wind = sum(winds) / len(winds) if winds else 12.0
        avg_curr_kts = ((sum(currents_kmh) / len(currents_kmh)) * 0.539957) if currents_kmh else 0.3
        avg_sea_level = (sum(sea_levels) / len(sea_levels)) if sea_levels else 0.0
        avg_bft = float(wind_knots_to_beaufort(avg_wind))
        wf = compute_weather_factor(avg_wave, avg_wind)

        sea_regions = []
        for region_name, items in by_region.items():
            r_waves = [x["wave_height_m"] for x in items if x["wave_height_m"] is not None]
            r_winds = [x["wind_knots"] for x in items if x["wind_knots"] is not None]
            r_currs = [x["current_knots"] for x in items if x["current_knots"] is not None]
            r_levels = [x["sea_level_m"] for x in items if x["sea_level_m"] is not None]
            rw = sum(r_waves) / len(r_waves) if r_waves else avg_wave
            rws = sum(r_winds) / len(r_winds) if r_winds else avg_wind
            rbft = float(wind_knots_to_beaufort(rws))
            rwf = compute_weather_factor(rw, rws)
            sea_regions.append({
                "sea_region": region_name,
                "waypoints": len(items),
                "sea_state": _sea_state_label(rbft),
                "avg_wave_height_m": round(rw, 2),
                "max_wave_height_m": round(max(r_waves), 2) if r_waves else round(rw, 2),
                "avg_wind_knots": round(rws, 1),
                "avg_beaufort": int(rbft),
                "avg_current_knots": round(sum(r_currs) / len(r_currs), 2) if r_currs else None,
                "avg_sea_level_m": round(sum(r_levels) / len(r_levels), 2) if r_levels else None,
                "weather_factor": rwf,
            })

        result = {
            "weather_factor": wf,
            "fuel_penalty_pct": round((wf - 1.0) * 100.0, 1),
            "sea_state_label": _sea_state_label(avg_bft),
            "avg_wave_height_m": round(avg_wave, 2),
            "avg_wind_knots": round(avg_wind, 1),
            "avg_current_knots": round(avg_curr_kts, 2),
            "avg_sea_level_m": round(avg_sea_level, 2),
            "avg_beaufort": avg_bft,
            "waypoints_sampled": len(waypoints),
            "sea_regions": sea_regions,
            "waypoints": wp_rows,
            "source": "open-meteo-live",
        }
        _cache_set(cache_key, result)
        return result
    except Exception:
        return _fallback_summary(len(waypoints))
