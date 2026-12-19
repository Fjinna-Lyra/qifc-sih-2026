"""
Reusable Bidirectional Folium Port Map Selector for Streamlit tabs.
Maintains per-tab session_state keys (prefixed by `prefix`) so map clicks and
selectboxes stay 100% synced in both directions without widget instantiation errors.
"""

from typing import Any, Dict, Optional, Tuple
import streamlit as st
from streamlit_folium import st_folium

from core.map_renderer import (
    build_base_map,
    build_map_layers,
    compute_route_view,
    extract_unlocode_from_tooltip,
)
from core.ports_data import GLOBAL_PORTS, PORTS_BY_UNLOCODE, haversine_nm
from core.sea_router import RouteUnavailableError, compute_sea_route


@st.cache_data(show_spinner=False)
def cached_sea_route(origin_unlocode: str, dest_unlocode: str, speed_knots: float = 14.0):
    orig = PORTS_BY_UNLOCODE.get(origin_unlocode)
    dest = PORTS_BY_UNLOCODE.get(dest_unlocode)
    if not orig or not dest or origin_unlocode == dest_unlocode:
        return None
    try:
        return compute_sea_route(orig, dest, speed_knots=speed_knots)
    except RouteUnavailableError:
        return None


def apply_pending_map_state(prefix: str, default_origin: str = "CNSHA", default_dest: str = "NLRTM") -> None:
    """Applies any staged map click updates BEFORE selectboxes/radios are instantiated."""
    o_key, d_key, f_key = f"{prefix}_origin", f"{prefix}_dest", f"{prefix}_filter"
    if o_key not in st.session_state:
        st.session_state[o_key] = default_origin
    if d_key not in st.session_state:
        st.session_state[d_key] = default_dest

    if f"{prefix}_pending_filter" in st.session_state:
        st.session_state[f_key] = st.session_state.pop(f"{prefix}_pending_filter")
    if st.session_state.pop(f"{prefix}_pending_has_update", False):
        st.session_state[o_key] = st.session_state.pop(f"{prefix}_pending_origin", None)
        st.session_state[d_key] = st.session_state.pop(f"{prefix}_pending_dest", None)


def render_port_map_picker(prefix: str, speed_knots: float = 14.0) -> Tuple[Optional[str], Optional[str], Optional[Dict[str, Any]]]:
    """Renders Port Filter, Clear button, Origin/Dest selectboxes, Sea Route metric, and Folium map."""
    o_key, d_key, f_key = f"{prefix}_origin", f"{prefix}_dest", f"{prefix}_filter"

    def _clear():
        st.session_state[o_key] = None
        st.session_state[d_key] = None
        st.session_state[f"{prefix}_fit_once"] = False

    f_col1, f_col2 = st.columns([4, 1])
    with f_col1:
        tier_filter = st.radio(
            "Port Filter:",
            [f"All Seaports ({len(GLOBAL_PORTS):,})", "Main / Large Ports", "Medium Ports"],
            horizontal=True,
            index=1,
            key=f_key,
        )
    with f_col2:
        st.button("Clear selection", on_click=_clear, width='stretch', key=f"{prefix}_clear")

    if tier_filter.startswith("Main"):
        filtered_ports = [p for p in GLOBAL_PORTS if p.get("isMainPort")]
    elif tier_filter.startswith("Medium"):
        filtered_ports = [p for p in GLOBAL_PORTS if p.get("tier") == "Medium"]
    else:
        filtered_ports = GLOBAL_PORTS

    filtered_codes = [p["unlocode"] for p in filtered_ports]
    options = [None] + filtered_codes
    for k in (o_key, d_key):
        val = st.session_state.get(k)
        if val is not None and val not in options and val in PORTS_BY_UNLOCODE:
            options.append(val)

    def _fmt(code):
        if code is None:
            return "— Select port —"
        p = PORTS_BY_UNLOCODE[code]
        return f"{p['name']} ({code}) · {p['country']}"

    s_col, m_col = st.columns([4, 1])
    with s_col:
        c1, c2 = st.columns(2)
        with c1:
            st.selectbox("Tap 1 — Origin Port:", options, format_func=_fmt, key=o_key)
        with c2:
            st.selectbox("Tap 2 — Destination Port:", options, format_func=_fmt, key=d_key)

    origin_code = st.session_state.get(o_key)
    dest_code = st.session_state.get(d_key)

    sea_res = None
    if origin_code and dest_code and origin_code != dest_code:
        try:
            sea_res = cached_sea_route(origin_code, dest_code, speed_knots=float(speed_knots))
        except Exception as e:
            st.error(f"Sea routing failed: {e}")

    with m_col:
        if sea_res:
            st.metric("Sea Route", f"{sea_res['distance_nm']:,.0f} nm", f"{sea_res['transit_days']} days")
        else:
            st.metric("Sea Route", "—", "Select 2 ports")

    st.caption("Tap a port to set origin, tap another to set destination.")
    show_lanes = st.checkbox("Show Global Shipping Lanes", value=False, key=f"{prefix}_show_lanes")

    fit_once = bool(st.session_state.pop(f"{prefix}_fit_once", False))
    route_coords = sea_res["geojson"]["geometry"]["coordinates"] if sea_res else None
    target_center, target_zoom = compute_route_view(route_coords) if fit_once else (None, None)

    base_map = build_base_map()
    layers_fg = build_map_layers(
        ports=filtered_ports,
        origin_unlocode=origin_code,
        dest_unlocode=dest_code,
        sea_route_coords=route_coords,
        show_shipping_lanes=show_lanes,
    )

    map_data = st_folium(
        base_map,
        width=None,
        height=480,
        key=f"{prefix}_folium_map",
        center=target_center,
        zoom=target_zoom,
        feature_group_to_add=layers_fg,
        returned_objects=["last_object_clicked_tooltip", "last_object_clicked"],
    )

    if map_data:
        tooltip = map_data.get("last_object_clicked_tooltip")
        clicked_pt = map_data.get("last_object_clicked")
        click_sig = (tooltip, clicked_pt.get("lat") if clicked_pt else None, clicked_pt.get("lng") if clicked_pt else None)
        if tooltip and click_sig != st.session_state.get(f"{prefix}_last_click"):
            clicked_code = extract_unlocode_from_tooltip(tooltip)
            if clicked_code and clicked_code in PORTS_BY_UNLOCODE:
                st.session_state[f"{prefix}_last_click"] = click_sig
                if clicked_code not in filtered_codes:
                    st.session_state[f"{prefix}_pending_filter"] = f"All Seaports ({len(GLOBAL_PORTS):,})"

                cur_o, cur_d = st.session_state.get(o_key), st.session_state.get(d_key)
                if not cur_o:
                    st.session_state[f"{prefix}_pending_origin"] = clicked_code
                    st.session_state[f"{prefix}_pending_dest"] = None
                    st.session_state[f"{prefix}_pending_has_update"] = True
                    st.rerun()
                elif not cur_d and clicked_code != cur_o:
                    st.session_state[f"{prefix}_pending_origin"] = cur_o
                    st.session_state[f"{prefix}_pending_dest"] = clicked_code
                    st.session_state[f"{prefix}_fit_once"] = True
                    st.session_state[f"{prefix}_pending_has_update"] = True
                    st.rerun()
                elif cur_o and cur_d:
                    st.session_state[f"{prefix}_pending_origin"] = clicked_code
                    st.session_state[f"{prefix}_pending_dest"] = None
                    st.session_state[f"{prefix}_pending_has_update"] = True
                    st.rerun()

    return origin_code, dest_code, sea_res


def render_metocean_panel(metocean: Optional[Dict[str, Any]]) -> None:
    """Renders live route sea-state metrics and waypoint breakdown from Open-Meteo."""
    if not metocean:
        return
    import pandas as pd

    source_labels = {
        "open-meteo-live": "Open-Meteo Live",
        "open-meteo-cache": "Open-Meteo Cached (3h TTL)",
        "fallback": "Offline Fallback (Static 1.08×)",
    }
    src_text = source_labels.get(metocean.get("source", ""), metocean.get("source", ""))
    bft = int(round(float(metocean.get("avg_beaufort", 3.0))))
    label = metocean.get("sea_state_label", "Moderate")
    wf = float(metocean.get("weather_factor", 1.08))
    penalty_pct = float(metocean.get("fuel_penalty_pct", round((wf - 1.0) * 100.0, 1)))

    st.markdown(f"**Live Route Sea Conditions** · `{src_text}`")
    mc1, mc2, mc3, mc4 = st.columns(4)
    mc1.metric("Sea State", label, f"Beaufort {bft}")
    mc2.metric("Avg Wave Height (Hs)", f"{metocean.get('avg_wave_height_m', 1.5):.2f} m")
    mc3.metric(
        "Avg Wind / Current",
        f"{metocean.get('avg_wind_knots', 12.0):.1f} kts",
        f"Current {metocean.get('avg_current_knots', 0.3):.2f} kts",
    )
    mc4.metric("Weather Factor", f"{wf:.2f}×", f"+{penalty_pct:.1f}% fuel vs calm")

    sea_regions = metocean.get("sea_regions") or []
    if sea_regions:
        st.caption("Live Conditions Across Seas / Oceans Traversed")
        df_regions = pd.DataFrame([
            {
                "Sea / Ocean": r["sea_region"],
                "Sea State": r["sea_state"],
                "Avg Hs (m)": r["avg_wave_height_m"],
                "Max Hs (m)": r["max_wave_height_m"],
                "Wind (kts)": r["avg_wind_knots"],
                "Beaufort": r["avg_beaufort"],
                "Current (kts)": r.get("avg_current_knots"),
                "Sea Level (m)": r.get("avg_sea_level_m"),
                "Weather Factor": f"{r['weather_factor']:.2f}×",
            }
            for r in sea_regions
        ])
        st.dataframe(df_regions, width='stretch', hide_index=True)

    wps = metocean.get("waypoints") or []
    if wps:
        with st.expander(f"Waypoint Sea-State Breakdown ({len(wps)} sampled points along route)", expanded=False):
            df_wp = pd.DataFrame([
                {
                    "Waypoint": f"WP-{w['waypoint']}",
                    "Sea / Ocean": w.get("sea_region", "—"),
                    "Lat": w["lat"],
                    "Lng": w["lng"],
                    "Wave Hs (m)": w.get("wave_height_m"),
                    "Wind (kts)": w.get("wind_knots"),
                    "Beaufort": w.get("beaufort"),
                    "Current (kts)": w.get("current_knots"),
                    "Sea Level (m)": w.get("sea_level_m"),
                }
                for w in wps
            ])
            st.dataframe(df_wp, width='stretch', hide_index=True)
