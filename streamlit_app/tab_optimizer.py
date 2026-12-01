"""
Streamlit Dashboard - Quantum Fleet Optimizer Tab
Directly utilizes /core optimization algorithms (QIEA, NSGA-II).
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

from datetime import datetime
import json
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

from core.maritime_models import (
    CANDIDATE_VESSELS, 
    MARITIME_ROUTES, 
    FUEL_PROPERTIES, 
    OptimizationRequest
)
from core.qiea_optimizer import get_quantum_optimizer
from core.nsga2_optimizer import get_nsga2_optimizer
from core.ports_data import GLOBAL_PORTS, PORTS_BY_ID, find_nearest_main_port, haversine_nm
from core.map_renderer import render_port_map
from core.sea_router import (
    clear_optimization_history,
    compute_road_route,
    compute_sea_route,
    geocode_address,
    get_optimization_history,
    save_optimization_history,
)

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

    # Sync 2-tap port selection from URL query params if clicked on the Leaflet Port Map
    qp_origin = st.query_params.get("origin")
    qp_dest = st.query_params.get("dest")
    if qp_origin in PORTS_BY_ID and qp_dest in PORTS_BY_ID and qp_origin != qp_dest:
        st.session_state["st_opt_origin_port"] = qp_origin
        st.session_state["st_opt_dest_port"] = qp_dest
        st.session_state["st_opt_route"] = "CUSTOM_MAP"
        st.session_state["st_opt_show_map"] = True

    if "st_opt_show_map" not in st.session_state:
        st.session_state["st_opt_show_map"] = False
    if "st_opt_origin_port" not in st.session_state:
        st.session_state["st_opt_origin_port"] = "CN-SHA"
    if "st_opt_dest_port" not in st.session_state:
        st.session_state["st_opt_dest_port"] = "NL-RTM"

    def _toggle_map_callback():
        next_state = not st.session_state.get("st_opt_show_map", False)
        st.session_state["st_opt_show_map"] = next_state
        if next_state:
            st.session_state["st_opt_route"] = "CUSTOM_MAP"

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("#### 1. Voyage & Route")
        route_options = ["CUSTOM_MAP"] + list(MARITIME_ROUTES.keys())
        route_labels = {"CUSTOM_MAP": "Open Port Map (500 Ports — 2-Tap Selector)"}
        route_labels.update({k: f"{v['name']} ({v['distance_nm']} nm)" for k, v in MARITIME_ROUTES.items()})

        selected_route_id = st.selectbox(
            "Shipping Route:",
            route_options,
            format_func=lambda x: route_labels[x],
            index=1,
            key="st_opt_route"
        )

        st.button(
            "Close Port Map" if st.session_state["st_opt_show_map"] else "Open Port Map (500 Ports)",
            key="st_opt_toggle_map",
            use_container_width=True,
            on_click=_toggle_map_callback,
        )

        custom_origin_name = None
        custom_dest_name = None
        custom_dist_nm = None

        if selected_route_id == "CUSTOM_MAP":
            st.session_state["st_opt_show_map"] = True
            o_port = PORTS_BY_ID.get(st.session_state["st_opt_origin_port"], GLOBAL_PORTS[0])
            d_port = PORTS_BY_ID.get(st.session_state["st_opt_dest_port"], GLOBAL_PORTS[1])
            custom_origin_name = f"{o_port['name']} ({o_port['country']})"
            custom_dest_name = f"{d_port['name']} ({d_port['country']})"
            custom_dist_nm = max(50.0, haversine_nm(o_port["lat"], o_port["lng"], d_port["lat"], d_port["lng"]))
            st.caption(f"Origin: {o_port['name']} -> Dest: {d_port['name']} ({custom_dist_nm:,.1f} nm)")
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
            ["QIEA (Quantum-Inspired)", "NSGA-II (Classical Baseline)"], 
            index=0,
            key="st_opt_algo"
        )

    with c3:
        st.markdown("#### 3. Hyperparameters")
        pop_size = st.slider("Population Size:", 15, 60, 30, step=5, key="st_opt_pop")
        generations = st.slider("Evolutionary Generations:", 15, 100, 40, step=5, key="st_opt_gens")
        rotation_angle_deg = st.slider("Quantum Rotation Angle (deg):", 1.0, 15.0, 9.0, step=0.5, key="st_opt_rot")
        rotation_angle_rad = np.radians(rotation_angle_deg)

    # Integrated Leaflet Port Map & Door-to-Door Shipment Planner
    if st.session_state.get("st_opt_show_map", False):
        st.markdown("---")
        st.markdown("### Global Seaports Map & Sea Route Planner")

        tier_filter = st.radio(
            "Port Filter:",
            [f"All Seaports ({len(GLOBAL_PORTS):,})", "Main / Large Ports", "Medium Ports"],
            horizontal=True,
            key="st_opt_tier_filter",
        )
        if tier_filter.startswith("Main"):
            filtered_ports = [p for p in GLOBAL_PORTS if p.get("isMainPort")]
        elif tier_filter.startswith("Medium"):
            filtered_ports = [p for p in GLOBAL_PORTS if p.get("tier") == "Medium"]
        else:
            filtered_ports = GLOBAL_PORTS

        filtered_ids = [p["id"] for p in filtered_ports]

        # Door-to-door Plan Shipment Inputs
        d1, d2, d3 = st.columns([2, 2, 1])
        with d1:
            pickup_addr = st.text_input("Pickup Address (optional — auto-selects nearest main port):", key="st_opt_pickup")
        with d2:
            delivery_addr = st.text_input("Delivery Address (optional — auto-selects nearest main port):", key="st_opt_delivery")
        with d3:
            vessel_speed = st.number_input("Vessel Speed (kts):", min_value=8.0, max_value=26.0, value=14.0, step=1.0, key="st_opt_speed")

        r1, r2, r3, r4 = st.columns(4)
        with r1:
            avoid_suez = st.checkbox("Avoid Suez Canal", value=False, key="st_opt_avoid_suez")
        with r2:
            avoid_panama = st.checkbox("Avoid Panama Canal", value=False, key="st_opt_avoid_panama")
        with r3:
            avoid_malacca = st.checkbox("Avoid Strait of Malacca", value=False, key="st_opt_avoid_malacca")
        with r4:
            include_rail = st.checkbox("Include Rail Estimate", value=False, key="st_opt_rail")

        pickup_geo = None
        delivery_geo = None
        if pickup_addr.strip():
            try:
                pickup_geo = geocode_address(pickup_addr.strip())
                if pickup_geo:
                    nearest_orig = find_nearest_main_port(pickup_geo["lat"], pickup_geo["lng"])
                    if nearest_orig and nearest_orig["id"] in filtered_ids:
                        st.session_state["st_opt_origin_port"] = nearest_orig["id"]
                else:
                    st.warning(f"Could not geocode pickup address: '{pickup_addr}'")
            except Exception as e:
                st.warning(f"Pickup geocoding failed: {e}")

        if delivery_addr.strip():
            try:
                delivery_geo = geocode_address(delivery_addr.strip())
                if delivery_geo:
                    nearest_dest = find_nearest_main_port(delivery_geo["lat"], delivery_geo["lng"])
                    if nearest_dest and nearest_dest["id"] in filtered_ids:
                        st.session_state["st_opt_dest_port"] = nearest_dest["id"]
                else:
                    st.warning(f"Could not geocode delivery address: '{delivery_addr}'")
            except Exception as e:
                st.warning(f"Delivery geocoding failed: {e}")

        p_col1, p_col2, p_col3 = st.columns([2, 2, 1])
        with p_col1:
            if st.session_state["st_opt_origin_port"] not in filtered_ids and filtered_ids:
                st.session_state["st_opt_origin_port"] = filtered_ids[0]
            origin_id = st.selectbox(
                "Tap 1 — Origin Port:",
                filtered_ids,
                format_func=lambda pid: f"{PORTS_BY_ID[pid]['name']} ({PORTS_BY_ID[pid].get('unlocode', pid)}) · {PORTS_BY_ID[pid]['country']}",
                key="st_opt_origin_port",
            )
        with p_col2:
            if st.session_state["st_opt_dest_port"] not in filtered_ids and len(filtered_ids) > 1:
                st.session_state["st_opt_dest_port"] = filtered_ids[1]
            dest_id = st.selectbox(
                "Tap 2 — Destination Port:",
                filtered_ids,
                format_func=lambda pid: f"{PORTS_BY_ID[pid]['name']} ({PORTS_BY_ID[pid].get('unlocode', pid)}) · {PORTS_BY_ID[pid]['country']}",
                key="st_opt_dest_port",
            )

        op = PORTS_BY_ID[origin_id]
        dp = PORTS_BY_ID[dest_id]

        sea_res = None
        pickup_road = None
        delivery_road = None
        try:
            sea_res = compute_sea_route(
                op,
                dp,
                speed_knots=float(vessel_speed),
                avoid_suez=avoid_suez,
                avoid_panama=avoid_panama,
                avoid_malacca=avoid_malacca,
            )
        except Exception as e:
            st.error(f"Sea routing failed: {e}")

        if pickup_geo:
            try:
                pickup_road = compute_road_route(pickup_geo["lat"], pickup_geo["lng"], op["lat"], op["lng"], include_rail_estimate=include_rail)
            except Exception as e:
                st.warning(f"Pickup road leg unavailable: {e}")

        if delivery_geo:
            try:
                delivery_road = compute_road_route(dp["lat"], dp["lng"], delivery_geo["lat"], delivery_geo["lng"], include_rail_estimate=include_rail)
            except Exception as e:
                st.warning(f"Delivery road leg unavailable: {e}")

        with p_col3:
            if sea_res:
                st.metric("Sea Route", f"{sea_res['distance_nm']:,.0f} nm", f"{sea_res['transit_days']} days")
            else:
                dist_preview = haversine_nm(op["lat"], op["lng"], dp["lat"], dp["lng"])
                st.metric("Direct", f"{dist_preview:,.0f} nm")

        custom_origin_name = f"{op['name']} ({op['country']})"
        custom_dest_name = f"{dp['name']} ({dp['country']})"
        custom_dist_nm = max(50.0, sea_res["distance_nm"] if sea_res else haversine_nm(op["lat"], op["lng"], dp["lat"], dp["lng"]))

        render_port_map(
            ports=filtered_ports,
            height=580,
            selected_origin_id=origin_id,
            selected_dest_id=dest_id,
            sea_route_coords=sea_res["geojson"]["geometry"]["coordinates"] if sea_res else None,
            pickup_road_coords=pickup_road["geojson"]["geometry"]["coordinates"] if pickup_road else None,
            delivery_road_coords=delivery_road["geojson"]["geometry"]["coordinates"] if delivery_road else None,
            route_summary={
                "origin_id": origin_id,
                "dest_id": dest_id,
                "distance_nm": sea_res["distance_nm"],
                "distance_km": sea_res["distance_km"],
                "transit_days": sea_res["transit_days"],
                "speed_knots": sea_res["speed_knots"],
            } if sea_res else None,
        )

        # Per-Leg Breakdown & Disclaimer
        if sea_res or pickup_road or delivery_road:
            legs = []
            if pickup_road:
                legs.append({"Leg": "Pickup -> Origin Port", "Mode": "Truck (OSRM)", "Distance": f"{pickup_road['distance_km']} km", "Est. Time": f"{pickup_road['duration_hours']} hrs", "Passages": "-"})
                if include_rail and "rail_estimate" in pickup_road:
                    re_leg = pickup_road["rail_estimate"]
                    legs.append({"Leg": "Pickup Rail Alt", "Mode": re_leg["mode"], "Distance": f"{re_leg['distance_km']} km", "Est. Time": f"{re_leg['duration_hours']} hrs", "Passages": "-"})
            if sea_res:
                straits_str = ", ".join(sea_res["straits_passed"]) if sea_res["straits_passed"] else "Open Ocean"
                legs.append({"Leg": f"{op['name']} -> {dp['name']}", "Mode": f"Ocean ({vessel_speed:.0f} kts)", "Distance": f"{sea_res['distance_nm']:,.1f} nm ({sea_res['distance_km']:,.0f} km)", "Est. Time": f"{sea_res['transit_days']} days", "Passages": straits_str})
            if delivery_road:
                legs.append({"Leg": "Dest Port -> Delivery", "Mode": "Truck (OSRM)", "Distance": f"{delivery_road['distance_km']} km", "Est. Time": f"{delivery_road['duration_hours']} hrs", "Passages": "-"})
                if include_rail and "rail_estimate" in delivery_road:
                    re_leg = delivery_road["rail_estimate"]
                    legs.append({"Leg": "Delivery Rail Alt", "Mode": re_leg["mode"], "Distance": f"{re_leg['distance_km']} km", "Est. Time": f"{re_leg['duration_hours']} hrs", "Passages": "-"})
            st.dataframe(pd.DataFrame(legs), use_container_width=True, hide_index=True)
            st.caption("Disclaimer: Estimates only — excludes port handling, customs clearance, and waiting time.")

    st.markdown("<br>", unsafe_allow_html=True)
    run_btn = st.button("Run Fleet Optimization", width="stretch", type="primary", key="st_opt_run_btn")

    # Results Section
    st.markdown("---")
    st.markdown("### Pareto Optimization Results")

    req = OptimizationRequest(
        cargo_demand_tons=float(cargo_demand),
        route_id="R-01" if selected_route_id == "CUSTOM_MAP" else selected_route_id,
        custom_origin=custom_origin_name,
        custom_destination=custom_dest_name,
        custom_distance_nm=custom_dist_nm,
        allowed_fuels=selected_fuels,
        enable_shore_power=enable_shore,
        pop_size=pop_size,
        generations=generations,
        rotation_angle=rotation_angle_rad,
        algorithm="QIEA" if "QIEA" in algo_choice else "NSGA2"
    )
    
    if "QIEA" in algo_choice:
        optimizer = get_quantum_optimizer()
    else:
        optimizer = get_nsga2_optimizer()
        
    with st.spinner("Executing Multi-Objective Optimization..."):
        res = optimizer.optimize(req)

    # Save run to persistent SQLite optimization history (deduped per parameter signature unless button clicked)
    best_cost = min(s.total_cost_usd for s in res.pareto_front) if res.pareto_front else 0.0
    min_emiss = min(s.total_ghg_emissions_tons for s in res.pareto_front) if res.pareto_front else 0.0
    route_label = (
        f"{custom_origin_name} -> {custom_dest_name}"
        if selected_route_id == "CUSTOM_MAP" and custom_origin_name and custom_dest_name
        else MARITIME_ROUTES[selected_route_id]["name"]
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
                name="Recommended Knee-Point Solution",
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
