"""
Bidirectional Folium Seaport Map Builder for Streamlit (streamlit-folium).
Uses canvas rendering (prefer_canvas=True), individual CircleMarkers (no clustering),
UN/LOCODE tooltips for click identification, and antimeridian-safe static route lines.
"""

from functools import lru_cache
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import folium

_UNLOCODE_RE = re.compile(r"\[([A-Z0-9]{5})\]")
_SHIPPING_LANES_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "shipping_lanes.geojson"
)


@lru_cache(maxsize=1)
def load_shipping_lanes() -> Optional[Dict[str, Any]]:
    """Loads Global Shipping Lanes GeoJSON from data/shipping_lanes.geojson if present."""
    if os.path.isfile(_SHIPPING_LANES_PATH):
        with open(_SHIPPING_LANES_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def extract_unlocode_from_tooltip(tooltip: Optional[str]) -> Optional[str]:
    """Extracts the 5-char UN/LOCODE from a clicked marker's tooltip string."""
    if not tooltip:
        return None
    m = _UNLOCODE_RE.search(tooltip)
    return m.group(1) if m else None


def _wrap_lng(lng: float) -> float:
    """Normalizes longitude to [-180.0, 180.0]."""
    wrapped = ((float(lng) + 180.0) % 360.0) - 180.0
    if wrapped == -180.0 and float(lng) > 0:
        return 180.0
    return wrapped


def split_antimeridian(coords: Optional[List[List[float]]]) -> List[List[Tuple[float, float]]]:
    """Splits [lng, lat] path into [(lat, lng), ...] segments, wrapping cleanly across +/-180."""
    if not coords or len(coords) < 2:
        return []
    segments: List[List[Tuple[float, float]]] = [[]]
    for raw_lng, raw_lat in coords:
        lat = float(raw_lat)
        lng = _wrap_lng(float(raw_lng))
        cur = segments[-1]
        if cur:
            prev_lat, prev_lng = cur[-1]
            diff = lng - prev_lng
            if abs(diff) > 180.0:
                # Crossed antimeridian: interpolate exact latitude at +/-180 edge
                if diff > 180.0:
                    # prev_lng near -180, lng near +180 (heading west)
                    adj_lng = lng - 360.0
                    t = (-180.0 - prev_lng) / (adj_lng - prev_lng) if adj_lng != prev_lng else 0.5
                    lat_cross = prev_lat + t * (lat - prev_lat)
                    cur.append((lat_cross, -180.0))
                    segments.append([(lat_cross, 180.0), (lat, lng)])
                else:
                    # prev_lng near +180, lng near -180 (heading east)
                    adj_lng = lng + 360.0
                    t = (180.0 - prev_lng) / (adj_lng - prev_lng) if adj_lng != prev_lng else 0.5
                    lat_cross = prev_lat + t * (lat - prev_lat)
                    cur.append((lat_cross, 180.0))
                    segments.append([(lat_cross, -180.0), (lat, lng)])
                continue
        cur.append((lat, lng))
    return [seg for seg in segments if len(seg) >= 2]


def build_base_map() -> folium.Map:
    """Builds a constant base Folium map clipped at +/-180 so antimeridian routes meet the map edges."""
    m = folium.Map(
        location=[20.0, 0.0],
        zoom_start=2,
        tiles=None,
        prefer_canvas=True,
        min_zoom=2,
        max_bounds=True,
        control_scale=False,
    )
    folium.TileLayer("OpenStreetMap", no_wrap=True).add_to(m)
    return m


def compute_route_view(
    sea_route_coords: Optional[List[List[float]]],
) -> Tuple[Optional[Tuple[float, float]], Optional[int]]:
    """Computes an approximate (center, zoom) tuple for a route without mutating the base map."""
    segments = split_antimeridian(sea_route_coords)
    all_pts = [pt for seg in segments for pt in seg]
    if len(all_pts) < 2:
        return None, None
    lats = [pt[0] for pt in all_pts]
    lngs = [pt[1] for pt in all_pts]
    center = ((min(lats) + max(lats)) / 2.0, (min(lngs) + max(lngs)) / 2.0)
    span = max(max(lats) - min(lats), max(lngs) - min(lngs))
    if span > 120:
        zoom = 2
    elif span > 60:
        zoom = 3
    elif span > 25:
        zoom = 4
    elif span > 10:
        zoom = 5
    else:
        zoom = 6
    return center, zoom


def _add_port_and_route_layers(
    target: Any,
    ports: List[Dict[str, Any]],
    origin_unlocode: Optional[str] = None,
    dest_unlocode: Optional[str] = None,
    sea_route_coords: Optional[List[List[float]]] = None,
    show_shipping_lanes: bool = False,
) -> List[Tuple[float, float]]:
    """Adds optional shipping lanes, ordered port CircleMarkers (Small -> Medium -> Large -> Selected), and route polylines."""
    if show_shipping_lanes:
        lanes = load_shipping_lanes()
        if lanes:
            def _lane_style(feature: Dict[str, Any]) -> Dict[str, Any]:
                ltype = (feature.get("properties") or {}).get("Type", "")
                if ltype == "Major":
                    return {"color": "#0ea5e9", "weight": 1.8, "opacity": 0.45, "interactive": False}
                if ltype == "Middle":
                    return {"color": "#38bdf8", "weight": 1.1, "opacity": 0.30, "interactive": False}
                return {"color": "#64748b", "weight": 0.7, "opacity": 0.20, "interactive": False}

            folium.GeoJson(lanes, name="Global Shipping Lanes", style_function=_lane_style).add_to(target)
    selected_codes = {c for c in (origin_unlocode, dest_unlocode) if c}
    small_ports = []
    medium_ports = []
    main_ports = []
    selected_ports = []
    for p in ports:
        code = p.get("unlocode") or p["id"].replace("-", "")
        if code in selected_codes:
            selected_ports.append(p)
        elif p.get("isMainPort"):
            main_ports.append(p)
        elif p.get("tier") == "Medium":
            medium_ports.append(p)
        else:
            small_ports.append(p)

    for p in small_ports + medium_ports + main_ports + selected_ports:
        code = p.get("unlocode") or p["id"].replace("-", "")
        if code == origin_unlocode:
            radius, fill_color, weight, opacity = 10, "#10b981", 3, 1.0
        elif code == dest_unlocode:
            radius, fill_color, weight, opacity = 10, "#2563eb", 3, 1.0
        elif p.get("isMainPort"):
            radius, fill_color, weight, opacity = 7, "#f4b160", 2, 0.95
        elif p.get("tier") == "Medium":
            radius, fill_color, weight, opacity = 6, "#6f68c3", 2, 0.9
        else:
            radius, fill_color, weight, opacity = 3.5, "#34c6eb", 1, 0.85

        folium.CircleMarker(
            location=[p["lat"], p["lng"]],
            radius=radius,
            color="#ffffff",
            weight=weight,
            fill=True,
            fill_color=fill_color,
            fill_opacity=opacity,
            tooltip=f"{p['name']} [{code}] · {p['country']}",
        ).add_to(target)

    all_pts: List[Tuple[float, float]] = []
    if sea_route_coords and len(sea_route_coords) >= 2:
        segments = split_antimeridian(sea_route_coords)
        for seg in segments:
            all_pts.extend(seg)
            folium.PolyLine(seg, color="#ffffff", weight=6, opacity=0.9).add_to(target)
            folium.PolyLine(seg, color="#2563eb", weight=3.5, opacity=0.95).add_to(target)
    return all_pts


def build_map_layers(
    ports: List[Dict[str, Any]],
    origin_unlocode: Optional[str] = None,
    dest_unlocode: Optional[str] = None,
    sea_route_coords: Optional[List[List[float]]] = None,
    show_shipping_lanes: bool = False,
) -> folium.FeatureGroup:
    """Builds a FeatureGroup containing port markers, optional shipping lanes, and sea route for st_folium."""
    fg = folium.FeatureGroup(name="Ports and Route")
    _add_port_and_route_layers(
        fg,
        ports,
        origin_unlocode,
        dest_unlocode,
        sea_route_coords,
        show_shipping_lanes=show_shipping_lanes,
    )
    return fg


def build_map(
    ports: List[Dict[str, Any]],
    origin_unlocode: Optional[str] = None,
    dest_unlocode: Optional[str] = None,
    sea_route_coords: Optional[List[List[float]]] = None,
    center: Optional[List[float]] = None,
    zoom: int = 2,
    fit_route_bounds: bool = False,
    show_shipping_lanes: bool = False,
) -> folium.Map:
    """Builds a canvas-rendered Folium map with ports and optional static sea route."""
    m = folium.Map(
        location=center or [20.0, 0.0],
        zoom_start=zoom,
        tiles=None,
        prefer_canvas=True,
        min_zoom=2,
        max_bounds=True,
        control_scale=False,
    )
    folium.TileLayer("OpenStreetMap", no_wrap=True).add_to(m)

    all_pts = _add_port_and_route_layers(
        m,
        ports,
        origin_unlocode,
        dest_unlocode,
        sea_route_coords,
        show_shipping_lanes=show_shipping_lanes,
    )
    if fit_route_bounds and len(all_pts) >= 2:
        lats = [pt[0] for pt in all_pts]
        lngs = [pt[1] for pt in all_pts]
        m.fit_bounds([[min(lats), min(lngs)], [max(lats), max(lngs)]], padding=(30, 30))

    return m
