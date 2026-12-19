"""
Streamlit Dashboard - Quantum Fleet Optimizer Tab
Directly utilizes /core optimization algorithms (QIEA, NSGA-II).
"""

from datetime import datetime
import json
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from streamlit_folium import st_folium

from core.maritime_models import (
    CANDIDATE_VESSELS, 
    MARITIME_ROUTES, 
    FUEL_PROPERTIES, 
    OptimizationRequest
)
from core.qiea_optimizer import get_quantum_optimizer
from core.nsga2_optimizer import get_nsga2_optimizer
from core.qpso_optimizer import get_qpso_optimizer
from core.hybrid_optimizer import get_hybrid_optimizer
from core.carbon_economics import (
    CARBON_PRICING_PRESETS,
    build_crossover_chart,
    compute_voyage_fuel_economics,
)
from core.ports_data import GLOBAL_PORTS, PORTS_BY_UNLOCODE, haversine_nm
from core.metocean import get_route_metocean
from core.map_renderer import (
    build_base_map,
    build_map_layers,
    compute_route_view,
    extract_unlocode_from_tooltip,
)
from core.sea_router import (
    clear_optimization_history,
    RouteUnavailableError,
    compute_sea_route,
    get_optimization_history,
    save_optimization_history,
)


@st.cache_data(show_spinner=False)
def compute_route(origin_unlocode: str, dest_unlocode: str, speed_knots: float = 14.0):
    """Cached sea route lookup keyed by (origin_unlocode, dest_unlocode, speed_knots)."""
    orig = PORTS_BY_UNLOCODE.get(origin_unlocode)
    dest = PORTS_BY_UNLOCODE.get(dest_unlocode)
    if not orig or not dest or origin_unlocode == dest_unlocode:
        return None
    try:
        return compute_sea_route(orig, dest, speed_knots=speed_knots)
    except RouteUnavailableError:
        return None


def handle_map_click(map_data, ports_by_code, filtered_codes) -> bool:
    """
    Processes a st_folium marker click and updates st.session_state.
    Returns True if state changed and a rerun is needed.
    """
    if not map_data:
        return False

    tooltip = map_data.get("last_object_clicked_tooltip")
    clicked_pt = map_data.get("last_object_clicked")
    if not tooltip:
        return False

    click_sig = (tooltip, clicked_pt.get("lat") if clicked_pt else None, clicked_pt.get("lng") if clicked_pt else None)
    if click_sig == st.session_state.get("last_processed_click"):
        return False

    clicked_code = extract_unlocode_from_tooltip(tooltip)
    if not clicked_code or clicked_code not in ports_by_code:
        return False

    st.session_state["last_processed_click"] = click_sig

    # Switch Port Filter to All Seaports on next rerun if clicked port isn't in active filter
    if clicked_code not in filtered_codes:
        st.session_state["pending_tier_filter"] = f"All Seaports ({len(GLOBAL_PORTS):,})"

    cur_orig = st.session_state.get("origin_unlocode")
    cur_dest = st.session_state.get("dest_unlocode")

    if not cur_orig:
        st.session_state["pending_origin_unlocode"] = clicked_code
        st.session_state["pending_dest_unlocode"] = None
    elif not cur_dest:
        if clicked_code == cur_orig:
            return False
        st.session_state["pending_origin_unlocode"] = cur_orig
        st.session_state["pending_dest_unlocode"] = clicked_code
        st.session_state["fit_route_once"] = True
    else:
        # 3rd click starts over: new origin, clear destination
        st.session_state["pending_origin_unlocode"] = clicked_code
        st.session_state["pending_dest_unlocode"] = None

    st.session_state["pending_has_update"] = True
    return True


def sync_selectboxes(filtered_codes, ports_by_code):
    """Renders Origin & Destination selectboxes bound to st.session_state."""
    options = [None] + list(filtered_codes)
    for key in ("origin_unlocode", "dest_unlocode"):
        val = st.session_state.get(key)
        if val is not None and val not in options and val in ports_by_code:
            options.append(val)

    def _fmt(code):
        if code is None:
            return "— Select port —"
        p = ports_by_code[code]
        return f"{p['name']} ({code}) · {p['country']}"

    col1, col2 = st.columns(2)
    with col1:
        st.selectbox("Tap 1 — Origin Port:", options, format_func=_fmt, key="origin_unlocode")
    with col2:
        st.selectbox("Tap 2 — Destination Port:", options, format_func=_fmt, key="dest_unlocode")

    return st.session_state.get("origin_unlocode"), st.session_state.get("dest_unlocode")

def render_optimizer_tab():
    st.markdown("## Quantum-Inspired Multi-Objective Fleet Optimizer")
    st.markdown(
        "Leverages a Quantum-Inspired Evolutionary Algorithm (QIEA) written in NumPy. "
        "Employs Q-bit probability amplitudes [alpha, beta], probabilistic state collapse, and quantum rotation gates "
        "to solve the multi-objective fleet deployment problem: jointly minimizing Operational Cost and Lifecycle GHG Emissions."
    )

    # Control Panel
    st.markdown("---")
    st.markdown("### Optimization Controls & Scenario Setup")

    if "st_opt_show_map" not in st.session_state:
        st.session_state["st_opt_show_map"] = False
    if "pending_tier_filter" in st.session_state:
        st.session_state["st_opt_tier_filter"] = st.session_state.pop("pending_tier_filter")
    if st.session_state.pop("pending_has_update", False):
        st.session_state["origin_unlocode"] = st.session_state.pop("pending_origin_unlocode", None)
        st.session_state["dest_unlocode"] = st.session_state.pop("pending_dest_unlocode", None)
    if "origin_unlocode" not in st.session_state:
        st.session_state["origin_unlocode"] = "CNSHA"
    if "dest_unlocode" not in st.session_state:
        st.session_state["dest_unlocode"] = "NLRTM"

    def _toggle_map_callback():
        next_state = not st.session_state.get("st_opt_show_map", False)
        st.session_state["st_opt_show_map"] = next_state
        if next_state:
            st.session_state["st_opt_route"] = "CUSTOM_MAP"

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("#### 1. Voyage & Route")
        route_options = ["CUSTOM_MAP"] + list(MARITIME_ROUTES.keys())
        route_labels = {"CUSTOM_MAP": "Open Port Map (2-Tap Selector)"}
        route_labels.update({k: f"{v['name']} ({v['distance_nm']} nm)" for k, v in MARITIME_ROUTES.items()})

        selected_route_id = st.selectbox(
            "Shipping Route:",
            route_options,
            format_func=lambda x: route_labels[x],
            index=1,
            key="st_opt_route"
        )

        st.button(
            "Close Port Map" if st.session_state["st_opt_show_map"] else "Open Port Map",
            key="st_opt_toggle_map",
            use_container_width=True,
            on_click=_toggle_map_callback,
        )

        custom_origin_name = None
        custom_dest_name = None
        custom_dist_nm = None
        custom_weather_factor = None

        if selected_route_id == "CUSTOM_MAP":
            st.session_state["st_opt_show_map"] = True
            o_port = PORTS_BY_UNLOCODE.get(st.session_state.get("origin_unlocode") or "")
            d_port = PORTS_BY_UNLOCODE.get(st.session_state.get("dest_unlocode") or "")
            if o_port and d_port:
                custom_origin_name = f"{o_port['name']} ({o_port['country']})"
                custom_dest_name = f"{d_port['name']} ({d_port['country']})"
                custom_dist_nm = max(50.0, haversine_nm(o_port["lat"], o_port["lng"], d_port["lat"], d_port["lng"]))
                st.caption(f"Origin: {o_port['name']} -> Dest: {d_port['name']} ({custom_dist_nm:,.1f} nm)")
            else:
                st.caption("Select Origin & Destination ports on the map below.")
        else:
            route_meta = MARITIME_ROUTES[selected_route_id]
            st.caption(f"Origin: {route_meta['origin']} -> Dest: {route_meta['destination']}")

        cargo_demand = st.number_input(
            "Cargo Demand (Metric Tons):", 
            min_value=5000.0, 
            max_value=250000.0, 
            value=65000.0, 
            step=5000.0,
            key="st_opt_cargo"
        )
        enable_shore = st.checkbox("Enable Port Shore Power (Cold Ironing)", value=True, key="st_opt_shore")

    with c2:
        st.markdown("#### 2. Fuels & Engine")
        fuel_choices = list(FUEL_PROPERTIES.keys())
        selected_fuels = st.multiselect(
            "Allowed Fuel Options:",
            fuel_choices,
            default=fuel_choices,
            key="st_opt_fuels"
        )
        if not selected_fuels:
            selected_fuels = fuel_choices

        algo_choice = st.selectbox(
            "Optimization Engine:", 
            [
                "QIEA (Quantum-Inspired)",
                "QPSO (Quantum-Behaved PSO)",
                "Hybrid QIEA-QPSO",
                "NSGA-II (Classical Baseline)",
            ], 
            index=0,
            key="st_opt_algo"
        )

        # Carbon Tax Toggle + Preset + Slider + Number Box
        carbon_tax_on = st.checkbox("Carbon tax ($/t CO2)", value=False, key="st_opt_carbon_on")
        if carbon_tax_on:
            preset_labels = ["Custom"] + [p["label"] for p in CARBON_PRICING_PRESETS if p["usd_per_ton_co2"] > 0]
            preset_map = {p["label"]: float(p["usd_per_ton_co2"]) for p in CARBON_PRICING_PRESETS if p["usd_per_ton_co2"] > 0}
            preset_choice = st.selectbox("Carbon Pricing Benchmark:", preset_labels, index=0, key="st_opt_tax_preset")
            default_slider = preset_map.get(preset_choice, 85.0)
            ct1, ct2 = st.columns([2, 1])
            with ct1:
                tax_slider = st.slider("Tax ($/t CO2):", 0.0, 400.0, default_slider, step=5.0, key="st_opt_tax_slider")
            with ct2:
                carbon_tax_val = st.number_input("Exact $/t:", min_value=0.0, max_value=2000.0, value=float(preset_map[preset_choice] if preset_choice != "Custom" else tax_slider), step=5.0, key="st_opt_tax_num")
        else:
            carbon_tax_val = 0.0
        st.session_state["shared_carbon_tax"] = float(carbon_tax_val)

    with c3:
        st.markdown("#### 3. Hyperparameters")
        pop_size = st.slider("Population Size:", 15, 60, 30, step=5, key="st_opt_pop")
        generations = st.slider("Evolutionary Generations:", 15, 100, 40, step=5, key="st_opt_gens")
        rotation_angle_deg = st.slider("Quantum Rotation Angle (deg):", 1.0, 15.0, 9.0, step=0.5, key="st_opt_rot")
        rotation_angle_rad = np.radians(rotation_angle_deg)
        alpha_start = 1.0
        alpha_end = 0.5
        split_ratio = 0.5
        if "QPSO" in algo_choice or "Hybrid" in algo_choice:
            alpha_start = st.slider("QPSO Alpha Start:", 0.6, 1.5, 1.0, step=0.1, key="st_opt_alpha_s")
            alpha_end = st.slider("QPSO Alpha End:", 0.2, 0.9, 0.5, step=0.1, key="st_opt_alpha_e")
        if "Hybrid" in algo_choice:
            split_ratio = st.slider("Hybrid QIEA Split Ratio:", 0.2, 0.8, 0.5, step=0.1, key="st_opt_split")

    st.caption("QIEA, QPSO and the hybrid are quantum-inspired classical algorithms, not quantum hardware.")

    # Bidirectional Folium Seaports Map & Sea Route Planner
    if st.session_state.get("st_opt_show_map", False):
        st.markdown("---")
        st.markdown("### Global Seaports Map & Sea Route Planner")

        def _clear_selection_callback():
            st.session_state["origin_unlocode"] = None
            st.session_state["dest_unlocode"] = None
            st.session_state["fit_route_once"] = False

        f_col1, f_col2 = st.columns([4, 1])
        with f_col1:
            tier_filter = st.radio(
                "Port Filter:",
                [f"All Seaports ({len(GLOBAL_PORTS):,})", "Main / Large Ports", "Medium Ports"],
                horizontal=True,
                index=1,
                key="st_opt_tier_filter",
            )
        with f_col2:
            st.button("Clear selection", on_click=_clear_selection_callback, use_container_width=True, key="st_opt_clear_ports")

        if tier_filter.startswith("Main"):
            filtered_ports = [p for p in GLOBAL_PORTS if p.get("isMainPort")]
        elif tier_filter.startswith("Medium"):
            filtered_ports = [p for p in GLOBAL_PORTS if p.get("tier") == "Medium"]
        else:
            filtered_ports = GLOBAL_PORTS

        filtered_codes = [p["unlocode"] for p in filtered_ports]
        vessel_speed = 14.0

        s_col, m_col = st.columns([4, 1])
        with s_col:
            origin_code, dest_code = sync_selectboxes(filtered_codes, PORTS_BY_UNLOCODE)

        sea_res = None
        if origin_code and dest_code and origin_code != dest_code:
            try:
                sea_res = compute_route(origin_code, dest_code, speed_knots=float(vessel_speed))
            except Exception as e:
                st.error(f"Sea routing failed: {e}")

        with m_col:
            if sea_res:
                st.metric("Sea Route", f"{sea_res['distance_nm']:,.0f} nm", f"{sea_res['transit_days']} days")
            else:
                st.metric("Sea Route", "—", "Select 2 ports")

        op = PORTS_BY_UNLOCODE.get(origin_code) if origin_code else None
        dp = PORTS_BY_UNLOCODE.get(dest_code) if dest_code else None
        if op and dp:
            custom_origin_name = f"{op['name']} ({op['country']})"
            custom_dest_name = f"{dp['name']} ({dp['country']})"
            custom_dist_nm = max(50.0, sea_res["distance_nm"] if sea_res else haversine_nm(op["lat"], op["lng"], dp["lat"], dp["lng"]))

        st.caption("Tap a port to set origin, tap another to set destination.")
        show_lanes = st.checkbox("Show Global Shipping Lanes", value=False, key="st_opt_show_lanes")

        fit_once = bool(st.session_state.pop("fit_route_once", False))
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
            height=540,
            key="seaport_folium_map",
            center=target_center,
            zoom=target_zoom,
            feature_group_to_add=layers_fg,
            returned_objects=["last_object_clicked_tooltip", "last_object_clicked"],
        )

        if handle_map_click(map_data, PORTS_BY_UNLOCODE, filtered_codes):
            st.rerun()

        if sea_res and op and dp:
            metocean = get_route_metocean(sea_res["geojson"]["geometry"]["coordinates"])
            custom_weather_factor = float(metocean["weather_factor"])
            straits_str = ", ".join(sea_res["straits_passed"]) if sea_res["straits_passed"] else "Open Ocean"
            st.dataframe(
                pd.DataFrame([{
                    "Leg": f"{op['name']} -> {dp['name']}",
                    "Mode": f"Ocean ({vessel_speed:.0f} kts)",
                    "Distance": f"{sea_res['distance_nm']:,.1f} nm ({sea_res['distance_km']:,.0f} km)",
                    "Est. Time": f"{sea_res['transit_days']} days",
                    "Passages": straits_str,
                    "Sea-State": f"Hs {metocean['avg_wave_height_m']}m · {metocean['avg_wind_knots']}kt (wf={custom_weather_factor})",
                }]),
                use_container_width=True,
                hide_index=True,
            )
            st.caption(f"Sea-state source: {metocean['source']}. Disclaimer: Estimates only — excludes port handling, customs clearance, and waiting time.")

    st.markdown("<br>", unsafe_allow_html=True)
    run_btn = st.button("Run Fleet Optimization", width="stretch", type="primary", key="st_opt_run_btn")

    # Results Section
    st.markdown("---")
    st.markdown("### Pareto Optimization Results")

    algo_key = (
        "HYBRID" if "Hybrid" in algo_choice
        else "QPSO" if "QPSO" in algo_choice
        else "QIEA" if "QIEA" in algo_choice
        else "NSGA2"
    )

    req = OptimizationRequest(
        cargo_demand_tons=float(cargo_demand),
        route_id="R-01" if selected_route_id == "CUSTOM_MAP" else selected_route_id,
        custom_origin=custom_origin_name,
        custom_destination=custom_dest_name,
        custom_distance_nm=custom_dist_nm,
        custom_weather_factor=custom_weather_factor,
        allowed_fuels=selected_fuels,
        enable_shore_power=enable_shore,
        pop_size=pop_size,
        generations=generations,
        rotation_angle=rotation_angle_rad,
        carbon_tax_per_ton=float(carbon_tax_val),
        alpha_start=float(alpha_start),
        alpha_end=float(alpha_end),
        split_ratio=float(split_ratio),
        algorithm=algo_key,
    )

    opt_cache_key = req.model_dump_json()
    if run_btn or st.session_state.get("st_opt_cached_key") != opt_cache_key:
        if algo_key == "HYBRID":
            optimizer = get_hybrid_optimizer()
        elif algo_key == "QPSO":
            optimizer = get_qpso_optimizer()
        elif algo_key == "QIEA":
            optimizer = get_quantum_optimizer()
        else:
            optimizer = get_nsga2_optimizer()

        with st.spinner("Executing Multi-Objective Optimization..."):
            res = optimizer.optimize(req)
        st.session_state["st_opt_cached_key"] = opt_cache_key
        st.session_state["st_opt_cached_res"] = res
    else:
        res = st.session_state["st_opt_cached_res"]

    # Save run to persistent SQLite optimization history (deduped per parameter signature unless button clicked)
    best_cost = min(s.total_cost_usd for s in res.pareto_front) if res.pareto_front else 0.0
    min_emiss = min(s.total_ghg_emissions_tons for s in res.pareto_front) if res.pareto_front else 0.0
    route_label = (
        f"{custom_origin_name} -> {custom_dest_name}"
        if selected_route_id == "CUSTOM_MAP" and custom_origin_name and custom_dest_name
        else (
            "Custom Map Route"
            if selected_route_id == "CUSTOM_MAP"
            else MARITIME_ROUTES.get(selected_route_id, MARITIME_ROUTES["R-01"])["name"]
        )
    )
    dist_val = float(custom_dist_nm or MARITIME_ROUTES.get(selected_route_id, {}).get("distance_nm", 0.0))
    run_sig = f"{route_label}|{dist_val:.1f}|{req.algorithm}|{cargo_demand}|{pop_size}|{generations}"
    if run_btn or st.session_state.get("st_opt_last_saved_sig") != run_sig:
        save_optimization_history({
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "route_label": route_label,
            "distance_nm": round(dist_val, 1),
            "algorithm": req.algorithm,
            "cargo_tons": float(cargo_demand),
            "num_solutions": res.num_pareto_solutions,
            "min_cost_usd": round(best_cost, 2),
            "min_ghg_tons": round(min_emiss, 2),
            "knee_cii_grade": res.best_compromise_solution.fleet_cii_rating if res.best_compromise_solution else "-",
        })
        st.session_state["st_opt_last_saved_sig"] = run_sig

    # Metric Banner
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Execution Time", f"{res.execution_time_seconds:.3f} s")
    with m2:
        st.metric("Pareto Solutions Found", f"{res.num_pareto_solutions}")
    with m3:
        best_cost = min(s.total_cost_usd for s in res.pareto_front) if res.pareto_front else 0.0
        st.metric("Min Fleet Cost", f"${best_cost:,.0f}")
    with m4:
        min_emiss = min(s.total_ghg_emissions_tons for s in res.pareto_front) if res.pareto_front else 0.0
        st.metric("Min GHG Emissions", f"{min_emiss:,.1f} t CO2")

    # Pareto Scatter Plot
    pareto_data = []
    for s in res.pareto_front:
        fuels_str = ", ".join(list(set(v["fuel_type"] for v in s.deployed_vessels)))
        vessels_str = ", ".join([v["vessel_name"] for v in s.deployed_vessels])
        pareto_data.append({
            "Rank": s.pareto_rank,
            "Total Cost ($)": s.total_cost_usd,
            "GHG Emissions (Tons CO2-eq)": s.total_ghg_emissions_tons,
            "Capacity (Tons)": s.total_capacity_tons,
            "Demand Fulfilled (%)": s.demand_satisfied_pct,
            "Fleet CII Rating": s.fleet_cii_rating,
            "Vessels Deployed": vessels_str,
            "Fuel Mix": fuels_str,
            "Shore Power": "Active" if s.shore_power_utilized else "None"
        })
        
    df_pareto = pd.DataFrame(pareto_data)

    if not df_pareto.empty:
        fig_pareto = px.scatter(
            df_pareto,
            x="Total Cost ($)",
            y="GHG Emissions (Tons CO2-eq)",
            color="Fleet CII Rating",
            color_discrete_map={"A": "#10B981", "B": "#34D399", "C": "#FBBF24", "D": "#F97316", "E": "#EF4444"},
            hover_data=["Rank", "Capacity (Tons)", "Vessels Deployed", "Fuel Mix", "Shore Power"],
            title=f"Pareto Optimal Frontier (Cost vs Emissions) - {res.algorithm_used}",
            template="plotly_dark"
        )
        
        df_sorted = df_pareto.sort_values(by="Total Cost ($)")
        fig_pareto.add_trace(go.Scatter(
            x=df_sorted["Total Cost ($)"],
            y=df_sorted["GHG Emissions (Tons CO2-eq)"],
            mode="lines",
            name="Pareto Frontier Line",
            line=dict(color="#38BDF8", dash="dash", width=2)
        ))
        
        if res.best_compromise_solution:
            fig_pareto.add_trace(go.Scatter(
                x=[res.best_compromise_solution.total_cost_usd],
                y=[res.best_compromise_solution.total_ghg_emissions_tons],
                mode="markers",
                name="Recommended Balanced Plan",
                marker=dict(size=18, color="#F59E0B", symbol="diamond")
            ))

        fig_pareto.update_layout(
            xaxis_title="Total Voyage Cost (USD)",
            yaxis_title="Total Lifecycle GHG Emissions (Metric Tons CO2-eq)",
            height=450,
            margin=dict(l=20, r=20, t=40, b=20)
        )
        st.plotly_chart(fig_pareto, use_container_width=True)

    st.markdown("---")
    st.subheader("Optimal Fleet Composition & Vessel Assignment Details")
    
    if res.pareto_front:
        sol_options = [f"Solution #{s.pareto_rank} - Cost: ${s.total_cost_usd:,.0f} | Emissions: {s.total_ghg_emissions_tons:.1f} t CO2 | CII: Grade {s.fleet_cii_rating}" for s in res.pareto_front]
        selected_sol_idx = st.selectbox(
            "Select Pareto Solution to Inspect:", 
            range(len(sol_options)), 
            format_func=lambda i: sol_options[i], 
            index=len(sol_options)//2,
            key="st_opt_inspect_sol"
        )
        
        active_sol = res.pareto_front[selected_sol_idx]

        st.markdown(f"**Demand Fulfillment:** `{active_sol.total_capacity_tons:,.0f} / {cargo_demand:,.0f} Tons` ({active_sol.demand_satisfied_pct:.1f}%) | **Fleet Overall CII:** `Grade {active_sol.fleet_cii_rating}`")
        
        vessels_table = []
        for v in active_sol.deployed_vessels:
            vessels_table.append({
                "Vessel Name": v["vessel_name"],
                "Vessel Type": v["vessel_type"],
                "DWT (t)": f"{v['dwt']:,}",
                "Assigned SOG (kts)": v["speed_knots"],
                "Fuel Selected": v["fuel_type"],
                "Fuel Used (tons)": f"{v['fuel_consumption_tons']:,.2f}",
                "Fuel Cost ($)": f"${v['fuel_cost_usd']:,.2f}",
                "Charter/Maint Cost ($)": f"${v['charter_cost_usd']:,.2f}",
                "Shore Power": "Connected" if v["shore_power_used"] else "Off",
                "GHG (t CO2)": f"{v['ghg_emissions_tons']:,.2f}",
                "Attained CII": v["attained_cii"],
                "CII Grade": v["cii_grade"]
            })
            
        st.dataframe(pd.DataFrame(vessels_table), use_container_width=True)

        st.download_button(
            label="Download Selected Fleet Plan (JSON)",
            data=json.dumps(active_sol.model_dump(), indent=2),
            file_name=f"fleet_optimization_plan_sol{active_sol.pareto_rank}.json",
            mime="application/json",
            key="st_opt_download_json"
        )

    st.markdown("---")
    st.subheader(f"Green-Fuel Carbon Tax Crossover ({dist_val:,.0f} nm Route)")
    st.plotly_chart(
        build_crossover_chart(distance_nm=dist_val, carbon_tax_per_ton=float(carbon_tax_val)),
        use_container_width=True,
    )
    econ_rows = compute_voyage_fuel_economics(distance_nm=dist_val, carbon_tax_per_ton=float(carbon_tax_val))
    econ_table = [
        {
            "Fuel": r["fuel"],
            "Cost at Current Tax ($)": f"${r['cost_at_tax_usd']:,.0f}",
            "CO2 Emissions (t, WtW)": f"{r['co2_tons']:,.1f}",
            "Crossover Tax vs HFO ($/t CO2)": (
                "Baseline" if r["fuel"] == "HFO"
                else (f"${r['crossover_tax_usd_per_t']:,.1f}/t" if r["crossover_tax_usd_per_t"] is not None else "No crossover")
            ),
        }
        for r in econ_rows
    ]
    st.dataframe(pd.DataFrame(econ_table), use_container_width=True, hide_index=True)

    st.markdown("---")
    h_col1, h_col2 = st.columns([4, 1])
    with h_col1:
        st.subheader("Optimization Run History")
    with h_col2:
        if st.button("Clear History", key="st_opt_clear_history"):
            clear_optimization_history()
            st.rerun()

    history_rows = get_optimization_history(limit=15)
    if history_rows:
        st.dataframe(pd.DataFrame(history_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("No optimization runs recorded yet.")
