"""
Streamlit Dashboard - Adversarial Benchmarking (QIEA vs NSGA-II vs QPSO vs Hybrid QIEA-QPSO)
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from core.maritime_models import MARITIME_ROUTES
from core.benchmark import run_benchmark_suite
from core.ports_data import PORTS_BY_UNLOCODE, haversine_nm
from core.metocean import get_route_metocean
from streamlit_app.map_selector import apply_pending_map_state, render_metocean_panel, render_port_map_picker

ENGINE_COLORS = {
    "qiea": ("QIEA", "#0EA5E9"),
    "nsga2": ("NSGA-II", "#EF4444"),
    "qpso": ("QPSO", "#F59E0B"),
    "hybrid": ("Hybrid QIEA-QPSO", "#10B981"),
}


def render_benchmark_tab():
    apply_pending_map_state("bench_map")
    if "st_bench_show_map" not in st.session_state:
        st.session_state["st_bench_show_map"] = False

    def _toggle_bench_map():
        nxt = not st.session_state.get("st_bench_show_map", False)
        st.session_state["st_bench_show_map"] = nxt
        if nxt:
            st.session_state["st_bench_route"] = "CUSTOM_MAP"

    st.markdown("## Adversarial Benchmarking Engine")
    st.markdown(
        "Head-to-head comparison of **QIEA**, **NSGA-II**, **QPSO**, and **Hybrid QIEA-QPSO** "
        "under identical evaluation budgets (`pop_size * generations`) and deterministic seeds."
    )
    st.caption("QIEA, QPSO and the hybrid are quantum-inspired classical algorithms, not quantum hardware.")

    col_b_cfg, col_b_run = st.columns([1, 2])

    with col_b_cfg:
        st.markdown("#### Benchmark Controls")

        bench_route_opts = ["CUSTOM_MAP"] + list(MARITIME_ROUTES.keys())
        bench_route_labels = {"CUSTOM_MAP": "Open Port Map (2-Tap Selector)"}
        bench_route_labels.update({r: f"{MARITIME_ROUTES[r]['name']}" for r in MARITIME_ROUTES})

        bench_route = st.selectbox(
            "Benchmark Route Corridor:",
            bench_route_opts,
            format_func=lambda r: bench_route_labels[r],
            index=1,
            key="st_bench_route",
        )
        st.button(
            "Close Port Map" if st.session_state["st_bench_show_map"] else "Open Port Map",
            key="st_bench_toggle_map",
            width='stretch',
            on_click=_toggle_bench_map,
        )
        if bench_route == "CUSTOM_MAP":
            st.session_state["st_bench_show_map"] = True
        bench_demand = st.number_input(
            "Benchmark Cargo Demand (Tons):",
            min_value=10000.0,
            max_value=200000.0,
            value=70000.0,
            step=5000.0,
            key="st_bench_demand",
        )
        bench_gens = st.slider("Benchmark Generations:", 15, 80, 30, step=5, key="st_bench_gens")
        bench_pop = st.slider("Benchmark Population Size:", 15, 60, 25, step=5, key="st_bench_pop")
        n_runs = st.slider("Number of Seeded Runs (N):", 1, 20, 10, step=1, key="st_bench_n_runs")
        split_ratio = st.slider("Hybrid QIEA Split Ratio:", 0.2, 0.8, 0.5, step=0.1, key="st_bench_split")

        bench_tax_on = st.checkbox(
            "Carbon tax ($/t CO2)",
            value=bool(st.session_state.get("shared_carbon_tax", 0.0) > 0),
            key="st_bench_tax_on",
        )
        if bench_tax_on:
            default_tax = float(st.session_state.get("shared_carbon_tax", 85.0) or 85.0)
            bench_tax = st.number_input("Tax ($/t CO2):", min_value=0.0, max_value=2000.0, value=default_tax, step=5.0, key="st_bench_tax_val")
        else:
            bench_tax = 0.0

        run_bench_btn = st.button("Run 4-Engine Benchmark", width='stretch', type="primary", key="st_bench_run_btn")

    custom_o_name, custom_d_name, custom_d_nm, custom_wf = None, None, None, None
    if st.session_state.get("st_bench_show_map", False):
        st.markdown("---")
        bo_code, bd_code, b_sea = render_port_map_picker("bench_map", speed_knots=14.0)
        bop = PORTS_BY_UNLOCODE.get(bo_code) if bo_code else None
        bdp = PORTS_BY_UNLOCODE.get(bd_code) if bd_code else None
        if bop and bdp:
            custom_o_name = f"{bop['name']} ({bop['country']})"
            custom_d_name = f"{bdp['name']} ({bdp['country']})"
            custom_d_nm = max(50.0, b_sea["distance_nm"] if b_sea else haversine_nm(bop["lat"], bop["lng"], bdp["lat"], bdp["lng"]))
        if b_sea:
            b_metocean = get_route_metocean(b_sea["geojson"]["geometry"]["coordinates"])
            custom_wf = float(b_metocean["weather_factor"])
            render_metocean_panel(b_metocean)

    with col_b_run:
        if run_bench_btn or "st_bench_last_results" not in st.session_state:
            progress_bar = st.progress(0.0, text="Starting 4-engine benchmark...")

            def _on_progress(done: int, total: int, msg: str):
                progress_bar.progress(min(1.0, done / max(total, 1)), text=msg)

            bench_results = run_benchmark_suite(
                cargo_demand=float(bench_demand),
                route_id="R-01" if bench_route == "CUSTOM_MAP" else bench_route,
                generations=bench_gens,
                pop_size=bench_pop,
                n_runs=n_runs,
                carbon_tax_per_ton=float(bench_tax),
                split_ratio=float(split_ratio),
                progress_cb=_on_progress,
                custom_origin=custom_o_name,
                custom_destination=custom_d_name,
                custom_distance_nm=custom_d_nm,
                custom_weather_factor=custom_wf,
            )
            progress_bar.empty()
            st.session_state["st_bench_last_results"] = bench_results
        else:
            bench_results = st.session_state["st_bench_last_results"]

        st.markdown(f"#### Statistical Summary ({bench_results['scenario'].get('n_runs', 1)} runs · Carbon tax: ${bench_results['scenario'].get('carbon_tax_per_ton', 0):,.0f}/t)")

        table_rows = []
        for key, (label, _) in ENGINE_COLORS.items():
            d = bench_results[key]
            table_rows.append({
                "Engine": label,
                "Best Cost ($)": f"${d['min_cost_usd']:,.0f}",
                "Mean Cost ($)": f"${d['mean_cost_usd']:,.0f}",
                "Std Cost ($)": f"${d['std_cost_usd']:,.0f}",
                "Best GHG (t)": f"{d['min_emissions_tons']:,.1f}",
                "Mean GHG (t)": f"{d['mean_emissions_tons']:,.1f}",
                "Std GHG (t)": f"{d['std_emissions_tons']:,.1f}",
                "Mean Runtime (s)": f"{d['runtime_seconds']:.3f}",
            })
        st.dataframe(pd.DataFrame(table_rows), width='stretch', hide_index=True)

        # Convergence Curves with Hybrid Phase Switch Marker
        fig_conv = go.Figure()
        for key, (label, color) in ENGINE_COLORS.items():
            hist = bench_results[key].get("convergence_history", {})
            gens = hist.get("generations", [])
            costs = hist.get("best_cost", [])
            if gens and costs:
                fig_conv.add_trace(go.Scatter(
                    x=gens, y=costs, mode="lines+markers", name=label,
                    line=dict(color=color, width=2.5), marker=dict(size=4),
                ))

        switch_gen = bench_results["hybrid"].get("convergence_history", {}).get("phase_switch_gen")
        if switch_gen:
            fig_conv.add_vline(
                x=switch_gen, line_dash="dash", line_color="#10B981",
                annotation_text=f"Hybrid Switch (Gen {switch_gen}: QIEA → QPSO)",
                annotation_position="top right",
            )

        fig_conv.update_layout(
            title="Convergence Curves (Best Operational Cost vs Generation)",
            xaxis_title="Generation", yaxis_title="Best Cost ($)",
            template="plotly_dark", height=360,
        )
        st.plotly_chart(fig_conv, width='stretch')

        # Pareto Front Comparison
        fig_pf = go.Figure()
        for key, (label, color) in ENGINE_COLORS.items():
            sols = bench_results[key].get("pareto_solutions", [])
            if sols:
                fig_pf.add_trace(go.Scatter(
                    x=[s["total_cost_usd"] for s in sols],
                    y=[s["total_ghg_emissions_tons"] for s in sols],
                    mode="markers", name=label,
                    marker=dict(color=color, size=9, line=dict(width=1, color="#ffffff")),
                ))
        fig_pf.update_layout(
            title="Pareto Front Comparison (Total Cost vs Lifecycle GHG)",
            xaxis_title="Total Cost ($)", yaxis_title="Lifecycle GHG (Tons CO2-eq)",
            template="plotly_dark", height=360,
        )
        st.plotly_chart(fig_pf, width='stretch')
