"""
Reusable Bidirectional Folium Port Map Selector for Streamlit tabs.
Maintains per-tab session_state keys (prefixed by `prefix`) so map clicks and
selectboxes stay 100% synced in both directions without widget instantiation errors.
"""

from typing import Any, Dict, Optional, Tuple
import streamlit as st
from streamlit_folium import st_folium

from core.map_renderer import build_map, extract_unlocode_from_tooltip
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
    if f"{prefix}_center" not in st.session_state:
        st.session_state[f"{prefix}_center"] = [20.0, 15.0]
    if f"{prefix}_zoom" not in st.session_state:
        st.session_state[f"{prefix}_zoom"] = 2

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
        st.button("Clear selection", on_click=_clear, use_container_width=True, key=f"{prefix}_clear")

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

    fit_once = bool(st.session_state.pop(f"{prefix}_fit_once", False))
    fmap = build_map(
        ports=filtered_ports,
        origin_unlocode=origin_code,
        dest_unlocode=dest_code,
        sea_route_coords=sea_res["geojson"]["geometry"]["coordinates"] if sea_res else None,
        center=st.session_state.get(f"{prefix}_center", [20.0, 15.0]),
        zoom=st.session_state.get(f"{prefix}_zoom", 2),
        fit_route_bounds=fit_once,
    )

    map_data = st_folium(
        fmap,
        width=None,
        height=480,
        key=f"{prefix}_folium_map",
        returned_objects=["last_object_clicked_tooltip", "last_object_clicked", "center", "zoom"],
    )

    if map_data:
        if map_data.get("center"):
            c = map_data["center"]
            st.session_state[f"{prefix}_center"] = [c["lat"], c["lng"]]
        if map_data.get("zoom") is not None:
            st.session_state[f"{prefix}_zoom"] = int(map_data["zoom"])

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
