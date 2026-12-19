"""
Streamlit Dashboard - Alternative Fuel Scenarios & Green Corridors Tab
Directly utilizes /core models and specifications.
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

from core.maritime_models import (
    FUEL_PROPERTIES, 
    MARITIME_ROUTES, 
    CANDIDATE_VESSELS, 
    calculate_cii_reference, 
    evaluate_cii_rating,
    get_grid_carbon_intensity,
)
from core.ports_data import PORTS_BY_UNLOCODE, haversine_nm
from core.metocean import get_route_metocean
from streamlit_app.map_selector import apply_pending_map_state, render_port_map_picker

def render_scenarios_tab():
    apply_pending_map_state("scen_map")
    if "st_scen_show_map" not in st.session_state:
        st.session_state["st_scen_show_map"] = False
    st.markdown("## Alternative Fuels, Shore Power & Green Corridors")
    st.markdown(
        "Evaluate the economic, thermodynamic, and environmental trade-offs between conventional marine fuels (HFO) "
        "and zero/low-carbon alternative fuels (LNG, Green Methanol, Green Ammonia, and Green Hydrogen) "
        "alongside Port Shore Power (Cold Ironing) across designated Green Shipping Corridors."
    )

    # 1. Alternative Fuel Comparison Matrix
    st.subheader("Comprehensive Marine Fuel Comparison Matrix")
    
    matrix_rows = []
    for f_key, props in FUEL_PROPERTIES.items():
        matrix_rows.append({
            "Fuel Key": f_key,
            "Common Name": props["name"],
            "Energy Density Factor": props["energy_density_factor"],
            "LHV (MJ/kg)": props["lhv_mj_per_kg"],
            "Lifecycle Emission Factor (kg CO2-eq/MJ)": props["emission_factor_mj"],
            "Bunkering Price ($/ton)": f"${props['cost_per_ton']:,.0f}",
            "Storage Temp (deg C)": f"{props['storage_temp_c']} C",
            "GHG Reduction vs HFO (%)": f"{props['ghg_reduction_pct']}%",
            "Maturity & Readiness": props["maturity"]
        })
        
    df_fuels = pd.DataFrame(matrix_rows)
    st.dataframe(df_fuels, use_container_width=True)

    # 2. Interactive Fuel Scenario Simulation on a Standard Voyage
    st.markdown("---")
    st.subheader("Simulated Single Voyage Trade-off: HFO vs Alternative Fuels")
    
    col_c1, col_c2 = st.columns([1, 1.2])
    
    with col_c1:
        vessel_choice = st.selectbox(
            "Benchmark Vessel:", 
            [v["vessel_name"] for v in CANDIDATE_VESSELS],
            index=0,
            key="st_scen_vessel"
        )
        selected_v = next(v for v in CANDIDATE_VESSELS if v["vessel_name"] == vessel_choice)
        
        def _toggle_scen_map():
            nxt = not st.session_state.get("st_scen_show_map", False)
            st.session_state["st_scen_show_map"] = nxt
            if nxt:
                st.session_state["st_scen_route"] = "CUSTOM_MAP"

        scen_route_opts = ["CUSTOM_MAP"] + list(MARITIME_ROUTES.keys())
        scen_route_labels = {"CUSTOM_MAP": "Open Port Map (2-Tap Selector)"}
        scen_route_labels.update({r: f"{MARITIME_ROUTES[r]['name']} ({MARITIME_ROUTES[r]['distance_nm']} nm)" for r in MARITIME_ROUTES})

        route_choice = st.selectbox(
            "Green Shipping Corridor:",
            scen_route_opts,
            format_func=lambda r: scen_route_labels[r],
            index=1,
            key="st_scen_route",
        )
        st.button(
            "Close Port Map" if st.session_state["st_scen_show_map"] else "Open Port Map",
            key="st_scen_toggle_map",
            use_container_width=True,
            on_click=_toggle_scen_map,
        )
        if route_choice == "CUSTOM_MAP":
            st.session_state["st_scen_show_map"] = True

        voyage_speed = st.slider("Cruising Speed (knots):", 10.0, 22.0, float(selected_v["design_speed"]), step=0.5, key="st_scen_speed")
        include_shore_power = st.checkbox("Include Berth Shore Power Connection", value=True, key="st_scen_shore")

    if st.session_state.get("st_scen_show_map", False):
        st.markdown("---")
        o_code, d_code, sea_res = render_port_map_picker("scen_map", speed_knots=float(voyage_speed))
        op = PORTS_BY_UNLOCODE.get(o_code) if o_code else None
        dp = PORTS_BY_UNLOCODE.get(d_code) if d_code else None
        dist_val = sea_res["distance_nm"] if sea_res else (haversine_nm(op["lat"], op["lng"], dp["lat"], dp["lng"]) if op and dp else 2450.0)
        grid_g_kwh = (
            (get_grid_carbon_intensity(op.get("country")) + get_grid_carbon_intensity(dp.get("country"))) / 2.0
            if op and dp
            else get_grid_carbon_intensity(op.get("country") if op else None)
        )
        metocean = get_route_metocean(sea_res["geojson"]["geometry"]["coordinates"]) if sea_res else None
        route_info = {
            "name": f"{op['name']} -> {dp['name']}" if op and dp else "Custom Map Route",
            "distance_nm": max(50.0, float(dist_val)),
            "avg_weather_factor": float(metocean["weather_factor"]) if metocean else 1.08,
            "shore_power_avail_origin": include_shore_power,
            "grid_carbon_intensity_g_kwh": round(grid_g_kwh, 1),
        }
        if metocean:
            st.caption(
                f"Route Sea-State ({metocean['source']}): Wave Hs={metocean['avg_wave_height_m']}m · "
                f"Wind={metocean['avg_wind_knots']} kts (Bft {int(metocean['avg_beaufort'])}) · "
                f"Weather factor={metocean['weather_factor']}"
            )
    else:
        route_info = MARITIME_ROUTES["R-01" if route_choice == "CUSTOM_MAP" else route_choice]

    with col_c2:
        dist = route_info["distance_nm"]
        dwt = selected_v["dwt"]
        k_base = 2.4e-8
        base_hfo_tons = k_base * (dwt ** 0.6) * (voyage_speed ** 3.0) * dist * route_info["avg_weather_factor"] * 1.05
        
        sim_results = []
        for f_key, f_props in FUEL_PROPERTIES.items():
            lhv_ratio = FUEL_PROPERTIES["HFO"]["lhv_mj_per_kg"] / f_props["lhv_mj_per_kg"]
            fuel_tons = base_hfo_tons * lhv_ratio
            energy_mj = fuel_tons * 1000.0 * f_props["lhv_mj_per_kg"]
            ghg_tons = (energy_mj * f_props["emission_factor_mj"]) / 1000.0
            fuel_cost = fuel_tons * f_props["cost_per_ton"]
            
            # Shore power adjustment
            if include_shore_power and selected_v["shore_power_equipped"] and route_info["shore_power_avail_origin"]:
                aux_saved_tons = (800.0 * 24.0 * 0.22) / 1000.0
                ghg_tons = max(ghg_tons - aux_saved_tons * 2.8 + (800.0 * 24.0 * route_info["grid_carbon_intensity_g_kwh"]) / 1e6, 0.1)
                fuel_cost += (800.0 * 24.0 * 0.15)
                
            attained_cii = (ghg_tons * 1e6) / (dwt * dist)
            req_cii = calculate_cii_reference(dwt, selected_v["vessel_type"])
            cii_res = evaluate_cii_rating(attained_cii, req_cii)
            
            sim_results.append({
                "Fuel": f_key,
                "Fuel Mass Consumed (Tons)": round(fuel_tons, 2),
                "Total Voyage Fuel Cost ($)": round(fuel_cost, 2),
                "Lifecycle GHG Emissions (Tons CO2-eq)": round(ghg_tons, 2),
                "Attained CII": round(attained_cii, 2),
                "IMO CII Grade": cii_res["grade"],
                "GHG Reduction vs HFO (%)": round(f_props["ghg_reduction_pct"], 1)
            })
            
        df_sim = pd.DataFrame(sim_results)

        fig_bar = go.Figure()
        fig_bar.add_trace(go.Bar(
            x=df_sim["Fuel"],
            y=df_sim["Total Voyage Fuel Cost ($)"],
            name="Voyage Fuel Cost ($)",
            marker_color="#38BDF8",
            yaxis="y1"
        ))
        fig_bar.add_trace(go.Bar(
            x=df_sim["Fuel"],
            y=df_sim["Lifecycle GHG Emissions (Tons CO2-eq)"],
            name="GHG Emissions (Tons CO2-eq)",
            marker_color="#10B981",
            yaxis="y2"
        ))
        
        fig_bar.update_layout(
            title=f"Voyage Cost vs Emissions by Fuel Type ({selected_v['vessel_name']})",
            yaxis=dict(title=dict(text="Voyage Cost (USD)", font=dict(color="#38BDF8")), tickfont=dict(color="#38BDF8")),
            yaxis2=dict(title=dict(text="GHG Emissions (Tons CO2)", font=dict(color="#10B981")), tickfont=dict(color="#10B981"), overlaying="y", side="right"),
            barmode="group",
            template="plotly_dark",
            height=300,
            margin=dict(l=20, r=20, t=35, b=20)
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    # Radar Chart
    st.markdown("---")
    st.subheader("Multi-Criteria Green Fuel Decision Matrix")
    
    categories = ["GHG Abatement", "Cost Affordability", "Bunkering Readiness", "Energy Density", "Storage Ease"]
    fuel_scores = {
        "HFO": [0, 95, 100, 85, 95],
        "LNG": [30, 80, 75, 95, 60],
        "Methanol": [85, 65, 50, 60, 85],
        "Ammonia": [95, 45, 25, 50, 50],
        "Hydrogen": [98, 20, 15, 100, 20]
    }
    
    fig_radar = go.Figure()
    colors = ["#94A3B8", "#38BDF8", "#34D399", "#A78BFA", "#F43F5E"]
    for idx, (f_name, scores) in enumerate(fuel_scores.items()):
        fig_radar.add_trace(go.Scatterpolar(
            r=scores + [scores[0]],
            theta=categories + [categories[0]],
            fill="toself",
            name=f_name,
            line=dict(color=colors[idx], width=2),
            opacity=0.5
        ))
        
    fig_radar.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], color="#94A3B8")
        ),
        showlegend=True,
        template="plotly_dark",
        height=380,
        margin=dict(l=20, r=20, t=30, b=20)
    )
    st.plotly_chart(fig_radar, use_container_width=True)

    # 10-Year Decarbonization Roadmap
    st.markdown("---")
    st.subheader("Strategic 10-Year Decarbonization Roadmap (2026 to 2035)")
    st.markdown("Projection of Fleet Transition to achieve IMO 2030 (-30%) and IMO 2040 (-80%) Net-Zero Trajectories.")
    
    years = list(range(2026, 2036))
    hfo_pct = [90, 80, 68, 55, 42, 30, 20, 12, 5, 2]
    lng_pct = [8, 15, 20, 25, 28, 28, 25, 20, 15, 10]
    methanol_pct = [2, 5, 10, 15, 20, 25, 30, 35, 38, 40]
    ammonia_pct = [0, 0, 2, 5, 8, 12, 18, 23, 28, 32]
    hydrogen_pct = [0, 0, 0, 0, 2, 5, 7, 10, 14, 16]
    
    df_roadmap = pd.DataFrame({
        "Year": years,
        "HFO": hfo_pct,
        "LNG": lng_pct,
        "Methanol": methanol_pct,
        "Ammonia": ammonia_pct,
        "Hydrogen": hydrogen_pct
    })
    
    fig_area = px.area(
        df_roadmap,
        x="Year",
        y=["HFO", "LNG", "Methanol", "Ammonia", "Hydrogen"],
        title="Fleet Fuel Mix Transition Share (2026 - 2035)",
        labels={"value": "Fleet Energy Share (%)", "variable": "Fuel Source"},
        color_discrete_sequence=["#64748B", "#38BDF8", "#10B981", "#8B5CF6", "#EC4899"],
        template="plotly_dark"
    )
    st.plotly_chart(fig_area, use_container_width=True)
