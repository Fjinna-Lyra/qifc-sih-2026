"""
Bidirectional Folium Seaport Map Builder for Streamlit (streamlit-folium).
Uses canvas rendering (prefer_canvas=True), individual CircleMarkers (no clustering),
UN/LOCODE tooltips for click identification, and antimeridian-safe static route lines.
"""

import re
from typing import Any, Dict, List, Optional, Tuple
import folium

_UNLOCODE_RE = re.compile(r"\[([A-Z0-9]{5})\]")


def extract_unlocode_from_tooltip(tooltip: Optional[str]) -> Optional[str]:
    """Extracts the 5-char UN/LOCODE from a clicked marker's tooltip string."""
    if not tooltip:
        return None
    m = _UNLOCODE_RE.search(tooltip)
    return m.group(1) if m else None


def split_antimeridian(coords: Optional[List[List[float]]]) -> List[List[Tuple[float, float]]]:
    """Splits [lng, lat] path into [(lat, lng), ...] segments without crossing the date line."""
    if not coords or len(coords) < 2:
        return []
    segments: List[List[Tuple[float, float]]] = [[]]
    for lng, lat in coords:
        pt = (float(lat), float(lng))
        cur = segments[-1]
        if cur and abs(pt[1] - cur[-1][1]) > 180.0:
            segments.append([pt])
        else:
            cur.append(pt)
    return [seg for seg in segments if len(seg) >= 2]


def build_map(
    ports: List[Dict[str, Any]],
    origin_unlocode: Optional[str] = None,
    dest_unlocode: Optional[str] = None,
    sea_route_coords: Optional[List[List[float]]] = None,
    center: Optional[List[float]] = None,
    zoom: int = 2,
    fit_route_bounds: bool = False,
) -> folium.Map:
    """Builds a canvas-rendered Folium map with ports and optional static sea route."""
    m = folium.Map(
        location=center or [20.0, 15.0],
        zoom_start=zoom,
        tiles="OpenStreetMap",
        prefer_canvas=True,
        min_zoom=2,
        max_bounds=True,
        control_scale=False,
    )

    # Draw regular ports first, then main ports, then selected origin/dest on top
    selected_codes = {c for c in (origin_unlocode, dest_unlocode) if c}
    ordered_ports = (
        [p for p in ports if not p.get("isMainPort") and p.get("unlocode") not in selected_codes]
        + [p for p in ports if p.get("isMainPort") and p.get("unlocode") not in selected_codes]
        + [p for p in ports if p.get("unlocode") in selected_codes]
    )

    for p in ordered_ports:
        code = p.get("unlocode") or p["id"].replace("-", "")
        if code == origin_unlocode:
            radius, fill_color, weight, opacity = 10, "#10b981", 3, 1.0
        elif code == dest_unlocode:
            radius, fill_color, weight, opacity = 10, "#2563eb", 3, 1.0
        elif p.get("isMainPort"):
            radius, fill_color, weight, opacity = 7, "#f4b160", 2, 0.95
        else:
            radius, fill_color, weight, opacity = 6, "#6f68c3", 2, 0.9

        folium.CircleMarker(
            location=[p["lat"], p["lng"]],
            radius=radius,
            color="#ffffff",
            weight=weight,
            fill=True,
            fill_color=fill_color,
            fill_opacity=opacity,
            tooltip=f"{p['name']} [{code}] · {p['country']}",
        ).add_to(m)

    if sea_route_coords and len(sea_route_coords) >= 2:
        segments = split_antimeridian(sea_route_coords)
        all_pts: List[Tuple[float, float]] = []
        for seg in segments:
            all_pts.extend(seg)
            folium.PolyLine(seg, color="#ffffff", weight=6, opacity=0.9).add_to(m)
            folium.PolyLine(seg, color="#2563eb", weight=3.5, opacity=0.95).add_to(m)
        if fit_route_bounds and len(all_pts) >= 2:
            lats = [pt[0] for pt in all_pts]
            lngs = [pt[1] for pt in all_pts]
            m.fit_bounds([[min(lats), min(lngs)], [max(lats), max(lngs)]], padding=(30, 30))

    return m
