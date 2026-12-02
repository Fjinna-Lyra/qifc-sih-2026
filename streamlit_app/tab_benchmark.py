"""
Streamlit Dashboard - Adversarial Benchmarking (QIEA vs NSGA-II) Tab
Directly utilizes /core benchmark engine.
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

from core.maritime_models import MARITIME_ROUTES
from core.benchmark import run_benchmark_suite

def render_benchmark_tab():
    st.markdown("## Adversarial Benchmarking Engine")
    st.markdown(
        "Demonstrates the mathematical and empirical performance of the Quantum-Inspired Evolutionary Algorithm (QIEA) "
        "against the classical multi-objective baseline (NSGA-II). "
        "Evaluates Convergence Velocity, Pareto Hypervolume, Solution Spacing Uniformity (Schott Metric), and Computational Runtime."
    )

    col_b_cfg, col_b_run = st.columns([1, 2])

    with col_b_cfg:
        st.markdown("#### Benchmark Controls")
        
        bench_route = st.selectbox(
            "Benchmark Route Corridor:",
            list(MARITIME_ROUTES.keys()),
            format_func=lambda r: f"{MARITIME_ROUTES[r]['name']}",
            index=0,
            key="st_bench_route"
        )
        
        bench_demand = st.number_input(
            "Benchmark Cargo Demand (Tons):",
            min_value=10000.0,
            max_value=200000.0,
            value=70000.0,
            step=5000.0,
            key="st_bench_demand"
        )
        
        bench_gens = st.slider("Benchmark Generations:", 15, 80, 35, step=5, key="st_bench_gens")
        bench_pop = st.slider("Benchmark Population Size:", 15, 60, 30, step=5, key="st_bench_pop")

        run_bench_btn = st.button("Run Head-to-Head Benchmark", width="stretch", type="primary", key="st_bench_run_btn")

    with col_b_run:
        with st.spinner("Executing parallel optimization runs for QIEA and NSGA-II..."):
            bench_results = run_benchmark_suite(
                cargo_demand=float(bench_demand),
                route_id=bench_route,
                generations=bench_gens,
                pop_size=bench_pop
            )

        q_data = bench_results["qiea"]
        n_data = bench_results["nsga2"]
        comp = bench_results["comparison"]

        st.markdown("#### Performance Scorecard")
        
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric(
                label="QIEA Execution Time",
                value=f"{q_data['runtime_seconds']:.3f} s",
                delta=f"{comp['qiea_speedup_pct']}% faster than NSGA-II" if comp['qiea_speedup_pct'] > 0 else "Comparable"
            )
        with m2:
            st.metric(
                label="QIEA Pareto Solutions",
                value=f"{q_data['num_pareto_solutions']}",
                delta=f"{q_data['num_pareto_solutions'] - n_data['num_pareto_solutions']:+d} vs NSGA-II"
            )
        with m3:
            st.metric(
                label="QIEA Best Cost",
                value=f"${q_data['min_cost_usd']:,.0f}",
                delta=f"${comp['qiea_cost_advantage_usd']:+,.0f}" if comp['qiea_cost_advantage_usd'] != 0 else "Identical"
            )
        with m4:
            st.metric(
                label="QIEA Spacing (Uniformity)",
                value=f"{q_data['spacing_metric']:.4f}",
                delta="Better Spacing" if q_data['spacing_metric'] <= n_data['spacing_metric'] else "NSGA-II ahead"
            )

    st.markdown("---")

    # 1. Generational Convergence Curves
    st.subheader("Generational Convergence Trajectories")
    
    col_c1, col_c2 = st.columns(2)
    
    with col_c1:
        gens_list = q_data["convergence_history"]["generations"]
        fig_conv_cost = go.Figure()
        fig_conv_cost.add_trace(go.Scatter(
            x=gens_list,
            y=q_data["convergence_history"]["best_cost"],
            mode="lines+markers",
            name="QIEA (Quantum-Inspired)",
            line=dict(color="#38BDF8", width=3)
        ))
        fig_conv_cost.add_trace(go.Scatter(
            x=gens_list,
            y=n_data["convergence_history"]["best_cost"],
            mode="lines+markers",
            name="NSGA-II (Classical Baseline)",
            line=dict(color="#F43F5E", width=2, dash="dash")
        ))
        fig_conv_cost.update_layout(
            title="Best Operational Cost ($) vs Generation",
            xaxis_title="Evolutionary Generation",
            yaxis_title="Minimum Operational Cost (USD)",
            template="plotly_dark",
            height=300,
            margin=dict(l=20, r=20, t=35, b=20)
        )
        st.plotly_chart(fig_conv_cost, use_container_width=True)

    with col_c2:
        fig_conv_emiss = go.Figure()
        fig_conv_emiss.add_trace(go.Scatter(
            x=gens_list,
            y=q_data["convergence_history"]["best_emissions"],
            mode="lines+markers",
            name="QIEA (Quantum-Inspired)",
            line=dict(color="#10B981", width=3)
        ))
        fig_conv_emiss.add_trace(go.Scatter(
            x=gens_list,
            y=n_data["convergence_history"]["best_emissions"],
            mode="lines+markers",
            name="NSGA-II (Classical Baseline)",
            line=dict(color="#F59E0B", width=2, dash="dash")
        ))
        fig_conv_emiss.update_layout(
            title="Best GHG Emissions (Tons CO2) vs Generation",
            xaxis_title="Evolutionary Generation",
            yaxis_title="Minimum Lifecycle Emissions (t CO2-eq)",
            template="plotly_dark",
            height=300,
            margin=dict(l=20, r=20, t=35, b=20)
        )
        st.plotly_chart(fig_conv_emiss, use_container_width=True)

    # 2. Pareto Front Overlay: QIEA vs NSGA-II
    st.markdown("---")
    st.subheader("Dual Pareto Optimal Front Overlay")
    
    df_q_pareto = pd.DataFrame(q_data["pareto_solutions"])
    df_n_pareto = pd.DataFrame(n_data["pareto_solutions"])
    
    fig_overlay = go.Figure()
    if not df_q_pareto.empty:
        df_q_sorted = df_q_pareto.sort_values(by="total_cost_usd")
        fig_overlay.add_trace(go.Scatter(
            x=df_q_sorted["total_cost_usd"],
            y=df_q_sorted["total_ghg_emissions_tons"],
            mode="lines+markers",
            name="QIEA Pareto Front",
            marker=dict(size=12, color="#38BDF8", symbol="circle"),
            line=dict(color="#38BDF8", width=2)
        ))
        
    if not df_n_pareto.empty:
        df_n_sorted = df_n_pareto.sort_values(by="total_cost_usd")
        fig_overlay.add_trace(go.Scatter(
            x=df_n_sorted["total_cost_usd"],
            y=df_n_sorted["total_ghg_emissions_tons"],
            mode="lines+markers",
            name="NSGA-II Pareto Front",
            marker=dict(size=10, color="#F43F5E", symbol="triangle-up"),
            line=dict(color="#F43F5E", width=2, dash="dot")
        ))

    fig_overlay.update_layout(
        title="Pareto Exploration Coverage: QIEA vs NSGA-II",
        xaxis_title="Total Operational Cost (USD)",
        yaxis_title="Lifecycle GHG Emissions (Metric Tons CO2-eq)",
        template="plotly_dark",
        height=360,
        margin=dict(l=20, r=20, t=35, b=20)
    )
    st.plotly_chart(fig_overlay, use_container_width=True)

    st.markdown("---")
    st.markdown("### Mathematical Insights: Quantum-Inspired vs Classical Genetic Search")
    
    col_x1, col_x2 = st.columns(2)
    with col_x1:
        st.markdown("""
        **Superposition-Driven Population Diversity**
        * Classical GAs (NSGA-II) track fixed discrete binary states (0 or 1), which can lead to premature convergence in high-dimensional fleet assignment problems.
        * QIEA represents decision variables using **Q-bit probability amplitude pairs [alpha, beta]**, evaluating multiple combinatorial fleet configurations in quantum superposition simultaneously.
        """)
    with col_x2:
        st.markdown("""
        **Directed Quantum Rotation Gate Dynamics**
        * Rotation gates U(delta theta) dynamically adjust amplitude phases toward non-dominated Pareto leaders without destroying unexplored state probabilities.
        * Aim: keep exploring trade-offs between bunker cost and zero-carbon fuels instead of converging early. The benchmark above shows how it actually compares in each run.
        """)
