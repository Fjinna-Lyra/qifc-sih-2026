"""
Free Open-Source Sea & Door-to-Door Routing Engine.
- Sea routing: searoute (Marnet network) with approach-segment snapping,
  shapely path simplification, canal/strait avoidance, and SQLite caching.
- Geocoding: Nominatim (OpenStreetMap) with 1 req/s debounce and caching.
- Road/Rail legs: OSRM public driving router + estimated rail transit.
"""

import json
import os
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import requests
import searoute as sr
from shapely.geometry import LineString

from core.ports_data import haversine_nm

CACHE_DB_PATH = os.path.join("data", "route_cache.db")
NOMINATIM_URL = os.getenv("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
OSRM_URL = os.getenv("OSRM_URL", "https://router.project-osrm.org/route/v1/driving")
USER_AGENT = os.getenv("ROUTING_USER_AGENT", "SchrodingersFleet-GreenOptimizer/1.0")

# Bounding boxes: (min_lng, min_lat, max_lng, max_lat)
STRAIT_BOXES: List[Tuple[str, Tuple[float, float, float, float]]] = [
    ("Suez Canal", (32.0, 29.8, 32.7, 31.4)),
    ("Bab-el-Mandeb", (43.1, 12.3, 43.7, 13.0)),
    # Strait proper only: stops west of the Singapore Strait so a route that reaches
    # Singapore from the south (via Sunda) is not labelled as a Malacca transit.
    ("Strait of Malacca", (98.0, 1.5, 103.0, 6.0)),
    ("Sunda Strait", (105.4, -6.5, 106.3, -5.5)),
    ("Panama Canal", (-80.1, 8.8, -79.4, 9.5)),
    ("Strait of Gibraltar", (-6.0, 35.7, -5.2, 36.2)),
    ("Strait of Hormuz", (55.8, 25.8, 57.0, 26.8)),
    ("English Channel", (-4.5, 49.5, 1.8, 51.2)),
    ("Cape of Good Hope", (17.5, -35.5, 21.0, -33.8)),
    ("Strait of Magellan", (-75.5, -54.5, -68.3, -52.0)),
    ("Cape Horn", (-70.0, -60.0, -63.0, -55.0)),
]


class RouteUnavailableError(ValueError):
    """No sea path exists between the ports with the requested passages closed."""

_db_lock = threading.Lock()
_nominatim_lock = threading.Lock()
_last_nominatim_ts = 0.0

# Bump when routing or strait labelling changes so stale cached routes are not served.
ROUTE_CACHE_VERSION = "v3"


def _get_cache_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(CACHE_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(CACHE_DB_PATH, check_same_thread=False)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS route_cache (cache_key TEXT PRIMARY KEY, payload TEXT, created_at REAL)"
    )
    conn.commit()
    return conn


def _cache_get(key: str) -> Optional[Dict[str, Any]]:
    with _db_lock:
        conn = _get_cache_conn()
        row = conn.execute("SELECT payload FROM route_cache WHERE cache_key = ?", (key,)).fetchone()
        conn.close()
        return json.loads(row[0]) if row else None


def _cache_set(key: str, data: Dict[str, Any]) -> None:
    with _db_lock:
        conn = _get_cache_conn()
        conn.execute(
            "INSERT OR REPLACE INTO route_cache (cache_key, payload, created_at) VALUES (?, ?, ?)",
            (key, json.dumps(data), time.time()),
        )
        conn.commit()
        conn.close()


def _path_distance_nm(coords: List[List[float]]) -> float:
    """Computes total route distance in nautical miles along a [lng, lat] path."""
    total = 0.0
    for i in range(len(coords) - 1):
        lng1, lat1 = coords[i][0], coords[i][1]
        lng2, lat2 = coords[i + 1][0], coords[i + 1][1]
        # Handle antimeridian wrap cleanly
        if abs(lng2 - lng1) > 180.0:
            lng2 = lng2 - 360.0 if lng2 > lng1 else lng2 + 360.0
        total += haversine_nm(lat1, lng1, lat2, lng2)
    return round(total, 1)


def _detect_straits(coords: List[List[float]]) -> List[str]:
    """Detects straits and canals crossed by checking coordinates against bounding boxes."""
    found: List[str] = []
    for name, (min_lng, min_lat, max_lng, max_lat) in STRAIT_BOXES:
        for pt in coords:
            # searoute keeps longitudes continuous across the antimeridian (e.g. 241.9 = -118.1)
            lng, lat = ((pt[0] + 180.0) % 360.0) - 180.0, pt[1]
            if min_lng <= lng <= max_lng and min_lat <= lat <= max_lat:
                found.append(name)
                break
    return found


def _smooth_coords(coords: List[List[float]]) -> List[List[float]]:
    """Simplifies minor graph zigzags using Shapely while keeping start/end intact."""
    if len(coords) <= 4:
        return coords
    # Skip Shapely simplification across antimeridian jumps to avoid distortion
    if any(abs(coords[i + 1][0] - coords[i][0]) > 180.0 for i in range(len(coords) - 1)):
        return coords
    line = LineString(coords)
    simplified = line.simplify(0.04, preserve_topology=True)
    return [[round(c[0], 5), round(c[1], 5)] for c in simplified.coords]


def compute_sea_route(
    origin_port: Dict[str, Any],
    dest_port: Dict[str, Any],
    speed_knots: float = 14.0,
    avoid_suez: bool = False,
    avoid_panama: bool = False,
    avoid_malacca: bool = False,
) -> Dict[str, Any]:
    """Computes sea route GeoJSON, distance (nm & km), transit days, and straits passed."""
    orig_code = origin_port.get("unlocode") or origin_port["id"]
    dest_code = dest_port.get("unlocode") or dest_port["id"]
    cache_key = f"sea:{ROUTE_CACHE_VERSION}:{orig_code}:{dest_code}:{speed_knots}:{avoid_suez}:{avoid_panama}:{avoid_malacca}"

    cached = _cache_get(cache_key)
    if cached:
        return cached

    restrictions = ["northwest"]
    if avoid_suez:
        restrictions.extend(["suez", "babalmandab"])
    if avoid_panama:
        restrictions.append("panama")
    if avoid_malacca:
        restrictions.append("malacca")  # reroutes via the Sunda Strait (needs searoute >= 1.6)

    kwargs: Dict[str, Any] = {
        "origin": [origin_port["lng"], origin_port["lat"]],
        "destination": [dest_port["lng"], dest_port["lat"]],
        "units": "naut",
        "speed_knot": speed_knots,
        "append_orig_dest": True,
        "restrictions": restrictions,
    }

    feature = sr.searoute(**kwargs)
    raw_coords = [[round(c[0], 5), round(c[1], 5)] for c in feature["geometry"]["coordinates"]]

    # With the network cut (e.g. a Red Sea port while Bab-el-Mandeb is closed) searoute finds no
    # graph path and returns just [origin, destination]: a straight line over land. Refuse it.
    if len(raw_coords) <= 2 and haversine_nm(origin_port["lat"], origin_port["lng"], dest_port["lat"], dest_port["lng"]) > 50:
        closed = [n for n, on in (("Suez/Red Sea", avoid_suez), ("Panama", avoid_panama), ("Malacca", avoid_malacca)) if on]
        raise RouteUnavailableError(
            f"No sea route from {origin_port.get('name', orig_code)} to {dest_port.get('name', dest_code)}"
            + (f" with {', '.join(closed)} closed" if closed else "")
        )

    dist_nm = _path_distance_nm(raw_coords)
    if dist_nm <= 0.0:
        dist_nm = round(float(feature["properties"].get("length", 0.0)), 1)
    dist_km = round(dist_nm * 1.852, 1)
    transit_days = round(dist_nm / (max(speed_knots, 1.0) * 24.0), 2)
    straits = _detect_straits(raw_coords)

    result = {
        "origin": origin_port,
        "destination": dest_port,
        "distance_nm": dist_nm,
        "distance_km": dist_km,
        "speed_knots": speed_knots,
        "transit_days": transit_days,
        "straits_passed": straits,
        "restrictions": {
            "avoid_suez": avoid_suez,
            "avoid_panama": avoid_panama,
            "avoid_malacca": avoid_malacca,
        },
        "geojson": {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": raw_coords,
            },
            "properties": {
                "distance_nm": dist_nm,
                "distance_km": dist_km,
                "transit_days": transit_days,
                "straits_passed": straits,
            },
        },
    }
    _cache_set(cache_key, result)
    return result


def save_optimization_history(entry: Dict[str, Any]) -> None:
    """Persists an optimization run summary into SQLite optimization_history."""
    with _db_lock:
        conn = _get_cache_conn()
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS optimization_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                route_label TEXT,
                distance_nm REAL,
                algorithm TEXT,
                cargo_tons REAL,
                num_solutions INTEGER,
                min_cost_usd REAL,
                min_ghg_tons REAL,
                knee_cii_grade TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO optimization_history
            (created_at, route_label, distance_nm, algorithm, cargo_tons, num_solutions, min_cost_usd, min_ghg_tons, knee_cii_grade)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry["created_at"],
                entry["route_label"],
                entry["distance_nm"],
                entry["algorithm"],
                entry["cargo_tons"],
                entry["num_solutions"],
                entry["min_cost_usd"],
                entry["min_ghg_tons"],
                entry["knee_cii_grade"],
            ),
        )
        conn.commit()
        conn.close()


def get_optimization_history(limit: int = 15) -> List[Dict[str, Any]]:
    """Returns recent optimization runs from SQLite."""
    with _db_lock:
        conn = _get_cache_conn()
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS optimization_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                route_label TEXT,
                distance_nm REAL,
                algorithm TEXT,
                cargo_tons REAL,
                num_solutions INTEGER,
                min_cost_usd REAL,
                min_ghg_tons REAL,
                knee_cii_grade TEXT
            )
            """
        )
        rows = conn.execute(
            """
            SELECT created_at, route_label, distance_nm, algorithm, cargo_tons,
                   num_solutions, min_cost_usd, min_ghg_tons, knee_cii_grade
            FROM optimization_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        conn.close()
    keys = [
        "Timestamp", "Route", "Distance (nm)", "Algorithm", "Cargo (t)",
        "Pareto Solutions", "Min Cost ($)", "Min GHG (t)", "Knee CII"
    ]
    return [dict(zip(keys, r)) for r in rows]


def clear_optimization_history() -> None:
    """Clears stored optimization history."""
    with _db_lock:
        conn = _get_cache_conn()
        conn.execute("DELETE FROM optimization_history")
        conn.commit()
        conn.close()


def geocode_address(query: str) -> Optional[Dict[str, Any]]:
    """Geocodes an address via OpenStreetMap Nominatim with 1s debounce and SQLite cache."""
    q = query.strip()
    if not q:
        return None
    cache_key = f"geo:{q.lower()}"
    cached = _cache_get(cache_key)
    if cached:
        return cached

    global _last_nominatim_ts
    with _nominatim_lock:
        elapsed = time.time() - _last_nominatim_ts
        if elapsed < 1.05:
            time.sleep(1.05 - elapsed)
        resp = requests.get(
            NOMINATIM_URL,
            params={"q": q, "format": "json", "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        _last_nominatim_ts = time.time()

    resp.raise_for_status()
    items = resp.json()
    if not items:
        return None

    top = items[0]
    data = {
        "query": q,
        "display_name": top.get("display_name", q),
        "lat": round(float(top["lat"]), 6),
        "lng": round(float(top["lon"]), 6),
    }
    _cache_set(cache_key, data)
    return data


def compute_road_route(
    from_lat: float,
    from_lng: float,
    to_lat: float,
    to_lng: float,
    include_rail_estimate: bool = False,
) -> Dict[str, Any]:
    """Computes road leg via OSRM free API with optional rail speed estimate."""
    cache_key = f"road:{round(from_lat,4)},{round(from_lng,4)}->{round(to_lat,4)},{round(to_lng,4)}:{include_rail_estimate}"
    cached = _cache_get(cache_key)
    if cached:
        return cached

    url = f"{OSRM_URL}/{from_lng},{from_lat};{to_lng},{to_lat}"
    resp = requests.get(
        url,
        params={"overview": "simplified", "geometries": "geojson"},
        headers={"User-Agent": USER_AGENT},
        timeout=10,
    )
    resp.raise_for_status()
    payload = resp.json()
    routes = payload.get("routes") or []
    if not routes:
        raise ValueError("No road route found between specified coordinates")

    r0 = routes[0]
    dist_km = round(float(r0["distance"]) / 1000.0, 1)
    truck_hours = round(float(r0["duration"]) / 3600.0, 1)
    coords = r0["geometry"]["coordinates"]

    result: Dict[str, Any] = {
        "mode": "truck",
        "distance_km": dist_km,
        "distance_nm": round(dist_km / 1.852, 1),
        "duration_hours": truck_hours,
        "geojson": {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
        },
    }
    if include_rail_estimate:
        # Estimated rail leg from road corridor at 55 km/h average freight speed
        result["rail_estimate"] = {
            "mode": "rail (estimated)",
            "distance_km": round(dist_km * 1.05, 1),
            "duration_hours": round((dist_km * 1.05) / 55.0, 1),
        }

    _cache_set(cache_key, result)
    return result


def save_optimization_history(entry: Dict[str, Any]) -> None:
    """Persists an optimization run summary into SQLite optimization_history."""
    with _db_lock:
        conn = _get_cache_conn()
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS optimization_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                route_label TEXT,
                distance_nm REAL,
                algorithm TEXT,
                cargo_tons REAL,
                num_solutions INTEGER,
                min_cost_usd REAL,
                min_ghg_tons REAL,
                knee_cii_grade TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO optimization_history
            (created_at, route_label, distance_nm, algorithm, cargo_tons, num_solutions, min_cost_usd, min_ghg_tons, knee_cii_grade)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry["created_at"],
                entry["route_label"],
                entry["distance_nm"],
                entry["algorithm"],
                entry["cargo_tons"],
                entry["num_solutions"],
                entry["min_cost_usd"],
                entry["min_ghg_tons"],
                entry["knee_cii_grade"],
            ),
        )
        conn.commit()
        conn.close()


def get_optimization_history(limit: int = 15) -> List[Dict[str, Any]]:
    """Returns recent optimization runs from SQLite."""
    with _db_lock:
        conn = _get_cache_conn()
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS optimization_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                route_label TEXT,
                distance_nm REAL,
                algorithm TEXT,
                cargo_tons REAL,
                num_solutions INTEGER,
                min_cost_usd REAL,
                min_ghg_tons REAL,
                knee_cii_grade TEXT
            )
            """
        )
        rows = conn.execute(
            """
            SELECT created_at, route_label, distance_nm, algorithm, cargo_tons,
                   num_solutions, min_cost_usd, min_ghg_tons, knee_cii_grade
            FROM optimization_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        conn.close()
    keys = [
        "Timestamp", "Route", "Distance (nm)", "Algorithm", "Cargo (t)",
        "Pareto Solutions", "Min Cost ($)", "Min GHG (t)", "Knee CII"
    ]
    return [dict(zip(keys, r)) for r in rows]


def clear_optimization_history() -> None:
    """Clears stored optimization history."""
    with _db_lock:
        conn = _get_cache_conn()
        conn.execute("DELETE FROM optimization_history")
        conn.commit()
        conn.close()
