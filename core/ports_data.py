"""
Ports and Connections Data Provider for Interactive Port Map Visualization
"""

import json
import math
import os
from typing import List, Dict, Any, Optional


def haversine_nm(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Computes great-circle distance between two port coordinates in nautical miles."""
    r_nm = 3440.065
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    return round(2.0 * r_nm * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 1)

_PORTS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "ports.json")

def load_ports() -> List[Dict[str, Any]]:
    """Loads the standardized catalog of world shipping ports."""
    if os.path.exists(_PORTS_FILE):
        with open(_PORTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

GLOBAL_PORTS = load_ports()
PORTS_BY_ID = {p["id"]: p for p in GLOBAL_PORTS}
PORTS_BY_UNLOCODE = {p.get("unlocode", p["id"].replace("-", "")): p for p in GLOBAL_PORTS}


def get_port(code: str) -> Optional[Dict[str, Any]]:
    """Looks up a port by UN/LOCODE (e.g. 'CNSHA') or hyphenated ID (e.g. 'CN-SHA')."""
    if not code:
        return None
    norm = code.strip().upper()
    return PORTS_BY_UNLOCODE.get(norm) or PORTS_BY_ID.get(norm) or PORTS_BY_UNLOCODE.get(norm.replace("-", ""))


def find_nearest_main_port(lat: float, lng: float) -> Optional[Dict[str, Any]]:
    """Returns the closest main port (isMainPort=True) to the given coordinates."""
    main_ports = [p for p in GLOBAL_PORTS if p.get("isMainPort")] or GLOBAL_PORTS
    if not main_ports:
        return None
    return min(main_ports, key=lambda p: haversine_nm(lat, lng, p["lat"], p["lng"]))

# Preset connection templates for quick multi-corridor visualization
SAMPLE_PORT_CONNECTIONS = [
    {
        "id": "CONN-01",
        "sourcePort": "CN-SHA",
        "destPort": "NL-RTM",
        "label": "Silk Maritime Green Corridor",
        "fuelType": "Green Methanol",
        "weight": 85000,
        "color": "#10B981", # Emerald
        "status": "Active Route",
        "ghgReductionPct": 82.3
    },
    {
        "id": "CONN-02",
        "sourcePort": "SG-SIN",
        "destPort": "US-LAX",
        "label": "Trans-Pacific Zero-Carbon Express",
        "fuelType": "Green Ammonia",
        "weight": 62000,
        "color": "#0284C7", # Sky
        "status": "Optimization Target",
        "ghgReductionPct": 94.1
    },
    {
        "id": "CONN-03",
        "sourcePort": "IN-NSA",
        "destPort": "AE-JEA",
        "label": "Arabian Sea Energy Bridge",
        "fuelType": "LNG",
        "weight": 48000,
        "color": "#F59E0B", # Amber
        "status": "Transitional",
        "ghgReductionPct": 23.5
    },
    {
        "id": "CONN-04",
        "sourcePort": "US-LAX",
        "destPort": "JP-TYO",
        "label": "North Pacific Hydrogen Highway",
        "fuelType": "Liquid Hydrogen",
        "weight": 35000,
        "color": "#8B5CF6", # Purple
        "status": "Pilot Corridor",
        "ghgReductionPct": 96.5
    },
    {
        "id": "CONN-05",
        "sourcePort": "IN-MUN",
        "destPort": "SG-SIN",
        "label": "Indian Ocean Container Feed",
        "fuelType": "Methanol",
        "weight": 52000,
        "color": "#10B981", # Emerald
        "status": "Active Route",
        "ghgReductionPct": 82.3
    },
    {
        "id": "CONN-06",
        "sourcePort": "NL-RTM",
        "destPort": "US-NYC",
        "label": "North Atlantic Clean Express",
        "fuelType": "LNG",
        "weight": 71000,
        "color": "#0EA5E9",
        "status": "Active Route",
        "ghgReductionPct": 23.5
    }
]

def resolve_arcs_data(ports: List[Dict[str, Any]], connections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Transforms connections list into Globe.GL arcsData format:
    [{ startLat, startLng, endLat, endLng, color, stroke, name, ... }]
    """
    ports_map = {p["id"]: p for p in ports}
    arcs = []
    
    for c in connections:
        src = ports_map.get(c.get("sourcePort"))
        dst = ports_map.get(c.get("destPort"))
        if src and dst:
            color = c.get("color") or "#38BDF8"
            arcs.append({
                "id": c.get("id", f"{src['id']}-{dst['id']}"),
                "startLat": src["lat"],
                "startLng": src["lng"],
                "endLat": dst["lat"],
                "endLng": dst["lng"],
                "srcName": src["name"],
                "srcCity": src.get("city", ""),
                "dstName": dst["name"],
                "dstCity": dst.get("city", ""),
                "label": c.get("label", f"{src['name']} → {dst['name']}"),
                "fuelType": c.get("fuelType", "HFO"),
                "weight": c.get("weight", 50000),
                "color": color,
                "status": c.get("status", "Active")
            })
    return arcs
