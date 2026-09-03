"""
Streamlit Dashboard - Quantum Fleet Optimizer
Quantum-Inspired Green Fleet Management Framework
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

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

def render_optimizer_tab():
    st.markdown("## Quantum-Inspired Multi-Objective Fleet Optimizer")
    st.markdown(
        "Leverages a Quantum-Inspired Evolutionary Algorithm (QIEA) written in NumPy. "
        "Employs Q-bit probability amplitudes [alpha, beta], probabilistic state collapse, and quantum rotation gates "
        "to solve the multi-objective fleet deployment problem: jointly minimizing Operational Cost and Lifecycle GHG Emissions."
    )

    # Clean, Spacious Control Panel
    st.markdown("---")
    st.markdown("### Optimization Controls & Scenario Setup")

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("#### 1. Voyage & Route")
        route_options = list(MARITIME_ROUTES.keys())
        route_labels = {k: f"{v['name']} ({v['distance_nm']} nm)" for k, v in MARITIME_ROUTES.items()}
        selected_route_id = st.selectbox(
            "Shipping Route:",
            route_options,
            format_func=lambda x: route_labels[x],
            index=0
        )
        route_meta = MARITIME_ROUTES[selected_route_id]
        st.caption(f"Origin: {route_meta['origin']} -> Dest: {route_meta['destination']}")

        cargo_demand = st.number_input(
            "Cargo Demand (Metric Tons):", 
            min_value=5000.0, 
            max_value=250000.0, 
            value=65000.0, 
            step=5000.0
        )
        enable_shore = st.checkbox("Enable Port Shore Power (Cold Ironing)", value=True)

    with c2:
        st.markdown("#### 2. Fuels & Engine")
        fuel_choices = list(FUEL_PROPERTIES.keys())
        selected_fuels = st.multiselect(
            "Allowed Fuel Options:",
            fuel_choices,
            default=fuel_choices
        )
        if not selected_fuels:
            selected_fuels = fuel_choices

        algo_choice = st.selectbox(
            "Optimization Engine:", 
            ["QIEA (Quantum-Inspired)", "NSGA-II (Classical Baseline)"], 
            index=0
        )

    with c3:
        st.markdown("#### 3. Hyperparameters")
        pop_size = st.slider("Population Size:", 15, 60, 30, step=5)
        generations = st.slider("Evolutionary Generations:", 15, 100, 40, step=5)
        rotation_angle_deg = st.slider("Quantum Rotation Angle (deg):", 1.0, 15.0, 9.0, step=0.5)
        rotation_angle_rad = np.radians(rotation_angle_deg)

    st.markdown("<br>", unsafe_allow_html=True)
    run_btn = st.button("Run Fleet Optimization", width="stretch", type="primary")

    # Results Section (Full Width Below Control Panel)
    st.markdown("---")
    st.markdown("### Pareto Optimization Results")

    req = OptimizationRequest(
        cargo_demand_tons=float(cargo_demand),
        route_id=selected_route_id,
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

    # Metric Banner (Spacious 4 Columns)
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

    # Pareto Scatter Plot (Full Width, 450px Height)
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
            index=len(sol_options)//2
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
            mime="application/json"
        )
