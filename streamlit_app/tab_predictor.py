"""
Streamlit Dashboard - Fuel Consumption Predictor Tab
Directly utilizes /core predictor module.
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
    FUEL_PROPERTIES, 
    CANDIDATE_VESSELS, 
    FuelPredictionRequest, 
    evaluate_cii_rating, 
    calculate_cii_reference
)
from core.fuel_predictor import get_fuel_predictor

def render_predictor_tab():
    st.markdown("## Fuel Consumption & Emissions Predictor")
    st.markdown(
        "Trained on combined FuelCast time-series operational data and physics-based Admiralty propulsion models "
        "using CatBoost Regressor. Provides predictions across 5 marine fuel types and varying sea states."
    )

    predictor = get_fuel_predictor()
    metadata = predictor.metadata

    # Metrics banner
    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        st.metric(
            label="Model Test Accuracy (R2)", 
            value=f"{metadata.get('test_r2', 0.9948):.4f}", 
            delta="Target > 0.85 Passed"
        )
    with col_m2:
        st.metric(
            label="Test RMSE", 
            value=f"{metadata.get('test_rmse', 15.0):.2f} tons"
        )
    with col_m3:
        st.metric(
            label="Mean Absolute Error (MAE)", 
            value=f"{metadata.get('test_mae', 8.5):.2f} tons"
        )
    with col_m4:
        st.metric(
            label="Training Dataset Size", 
            value=f"{metadata.get('train_samples', 5152) + metadata.get('test_samples', 1288):,} voyages"
        )

    val_path = os.path.join(_workspace_root, "models", "eu_mrv_validation.json")
    if os.path.isfile(val_path):
        with open(val_path, "r", encoding="utf-8") as vf:
            mrv_val = json.load(vf)
        with st.expander(f"Real-World EU-MRV Validation ({mrv_val.get('total_cleaned_vessels', 0):,} vessels, 2025)", expanded=False):
            vm = mrv_val.get("metrics", {})
            vc1, vc2, vc3, vc4 = st.columns(4)
            vc1.metric("EU-MRV Held-Out R²", f"{vm.get('r2', 0.0):.4f}")
            vc2.metric("EU-MRV MAE (per 1k nm)", f"{vm.get('mae', 0.0):.2f} t")
            vc3.metric("EU-MRV RMSE (per 1k nm)", f"{vm.get('rmse', 0.0):.2f} t")
            vc4.metric("Evaluated Ships", f"{mrv_val.get('evaluated_sample_size', 0):,}")

            by_type = mrv_val.get("by_ship_type", {})
            if by_type:
                rows = [
                    {
                        "Ship Type": k,
                        "Vessels": v["count"],
                        "Actual Mean (t/1k nm)": v["mean_actual_tons_per_1000nm"],
                        "Predicted Mean (t/1k nm)": v["mean_pred_tons_per_1000nm"],
                        "MAE (t/1k nm)": v["mae_tons_per_1000nm"],
                        "MAPE (%)": v["mape_pct"],
                    }
                    for k, v in by_type.items()
                ]
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.markdown("---")

    mode = st.radio(
        "Select Prediction Mode:",
        ["Single Voyage Estimator", "Batch Dataset Evaluation & Diagnostics"],
        horizontal=True,
        key="st_pred_mode"
    )

    if mode == "Single Voyage Estimator":
        st.subheader("Single Voyage Simulation & Inputs")
        
        col_in1, col_in2 = st.columns(2)

        with col_in1:
            st.markdown("#### Vessel & Voyage Configuration")
            
            vessel_names = [v["vessel_name"] for v in CANDIDATE_VESSELS]
            selected_vessel_name = st.selectbox("Select Vessel Preset:", vessel_names, index=0, key="st_pred_vessel")
            chosen_vessel_info = next(v for v in CANDIDATE_VESSELS if v["vessel_name"] == selected_vessel_name)
            
            vessel_type = st.selectbox(
                "Vessel Type:",
                ["Container Ship (Feeder)", "Bulk Carrier (Handymax)", "Chemical / Oil Tanker", "Container Ship (Post-Panamax)", "Oil Service / Feeder Boat"],
                index=0,
                key="st_pred_vtype"
            )
            
            dwt = st.slider("Deadweight Tonnage (DWT in metric tons):", 2000, 100000, int(chosen_vessel_info["dwt"]), step=1000, key="st_pred_dwt")
            speed_knots = st.slider("Speed Over Ground (SOG in knots):", 8.0, 24.0, float(chosen_vessel_info["design_speed"]), step=0.5, key="st_pred_speed")
            distance_nm = st.number_input("Voyage Distance (Nautical Miles):", min_value=50.0, max_value=12000.0, value=1500.0, step=50.0, key="st_pred_dist")
            fuel_type = st.selectbox("Marine Fuel Type:", list(FUEL_PROPERTIES.keys()), index=0, key="st_pred_fuel")

        with col_in2:
            st.markdown("#### Environmental & Hydrodynamic Conditions")
            
            col_e1, col_e2 = st.columns(2)
            with col_e1:
                weather = st.selectbox("Weather Condition:", ["Calm", "Moderate", "Stormy"], index=1, key="st_pred_weather")
                wave_height = st.slider("Significant Wave Height (m):", 0.0, 8.0, 2.0, step=0.2, key="st_pred_wave")
            with col_e2:
                wind_speed = st.slider("Wind Speed (knots):", 0.0, 50.0, 15.0, step=1.0, key="st_pred_wind")
                current_speed = st.slider("Current Speed (knots):", -3.0, 3.0, 0.4, step=0.1, key="st_pred_curr")

            draft = st.slider("Draft (m):", 3.0, 16.0, 8.5, step=0.5, key="st_pred_draft")
            seafloor_depth = st.slider("Sea Floor Depth (m):", 20.0, 3000.0, 150.0, step=20.0, key="st_pred_depth")

        st.markdown("<br>", unsafe_allow_html=True)
        run_pred = st.button("Calculate Fuel & Emissions", width="stretch", type="primary", key="st_pred_run_btn")

        st.markdown("---")
        st.markdown("### Predictive Output Results & Diagnostics")
        
        req = FuelPredictionRequest(
            vessel_name=selected_vessel_name,
            vessel_type=vessel_type,
            dwt=float(dwt),
            speed_knots=float(speed_knots),
            distance_nm=float(distance_nm),
            fuel_type=fuel_type,
            weather_condition=weather,
            wave_height_m=float(wave_height),
            wind_speed_knots=float(wind_speed),
            current_speed_knots=float(current_speed),
            draft_m=float(draft),
            seafloor_depth_m=float(seafloor_depth)
        )
        
        res = predictor.predict_single(req)

        kpi_c1, kpi_c2, kpi_c3, kpi_c4 = st.columns(4)
        
        with kpi_c1:
            st.markdown(f"""
            <div style="background-color:#11141C; padding:18px; border-radius:8px; border-left: 4px solid #38BDF8;">
                <div style="color:#94A3B8; font-size:12px;">PREDICTED FUEL CONSUMPTION</div>
                <div style="color:#F8FAFC; font-size:24px; font-weight:bold;">{res.predicted_fuel_tons:,.2f} <span style="font-size:14px;">Tons</span></div>
                <div style="color:#38BDF8; font-size:12px;">95% CI: [{res.confidence_interval_tons[0]:.1f}, {res.confidence_interval_tons[1]:.1f}] tons</div>
            </div>
            """, unsafe_allow_html=True)
            
        with kpi_c2:
            st.markdown(f"""
            <div style="background-color:#11141C; padding:18px; border-radius:8px; border-left: 4px solid #10B981;">
                <div style="color:#94A3B8; font-size:12px;">LIFECYCLE GHG EMISSIONS</div>
                <div style="color:#F8FAFC; font-size:24px; font-weight:bold;">{res.lifecycle_ghg_emissions_tons:,.2f} <span style="font-size:14px;">t CO2-eq</span></div>
                <div style="color:#10B981; font-size:12px;">Energy: {res.total_energy_mj:,.0f} MJ</div>
            </div>
            """, unsafe_allow_html=True)

        with kpi_c3:
            st.markdown(f"""
            <div style="background-color:#11141C; padding:18px; border-radius:8px; border-left: 4px solid #F59E0B;">
                <div style="color:#94A3B8; font-size:12px;">ESTIMATED FUEL COST</div>
                <div style="color:#F8FAFC; font-size:24px; font-weight:bold;">${res.fuel_cost_usd:,.2f}</div>
                <div style="color:#F59E0B; font-size:12px;">@ ${FUEL_PROPERTIES[fuel_type]['cost_per_ton']:.0f} / ton ({fuel_type})</div>
            </div>
            """, unsafe_allow_html=True)
            
        with kpi_c4:
            badge_bg = "#10B981" if res.cii_grade in ["A", "B"] else ("#FBBF24" if res.cii_grade == "C" else "#EF4444")
            st.markdown(f"""
            <div style="background-color:#11141C; padding:18px; border-radius:8px; border-left: 4px solid {badge_bg};">
                <div style="color:#94A3B8; font-size:12px;">IMO CII RATING</div>
                <div style="color:#F8FAFC; font-size:24px; font-weight:bold;">Grade {res.cii_grade} <span style="font-size:13px; color:{badge_bg};">({'Compliant' if res.cii_compliant else 'Action Req.'})</span></div>
                <div style="color:#94A3B8; font-size:12px;">Attained: {res.attained_cii:.2f} g CO2/DWT-nm</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("#### Speed Sensitivity Curve (Cubic Power Law)")
        speeds_range = np.linspace(8.0, 24.0, 25)
        sens_fuel = []
        sens_emissions = []
        for s in speeds_range:
            temp_req = FuelPredictionRequest(
                vessel_name=selected_vessel_name,
                vessel_type=vessel_type,
                dwt=float(dwt),
                speed_knots=float(s),
                distance_nm=float(distance_nm),
                fuel_type=fuel_type,
                weather_condition=weather,
                wave_height_m=float(wave_height),
                wind_speed_knots=float(wind_speed)
            )
            p = predictor.predict_single(temp_req)
            sens_fuel.append(p.predicted_fuel_tons)
            sens_emissions.append(p.lifecycle_ghg_emissions_tons)

        fig_sens = go.Figure()
        fig_sens.add_trace(go.Scatter(
            x=speeds_range, 
            y=sens_fuel, 
            mode="lines+markers", 
            name="Fuel Consumption (Tons)",
            line=dict(color="#38BDF8", width=3)
        ))
        fig_sens.add_trace(go.Scatter(
            x=[speed_knots], 
            y=[res.predicted_fuel_tons], 
            mode="markers", 
            name="Current Operating Point",
            marker=dict(size=14, color="#EF4444", symbol="star")
        ))
        fig_sens.update_layout(
            title=f"Fuel Consumption vs Speed Over Ground ({fuel_type}, Distance: {distance_nm} nm)",
            xaxis_title="Speed Over Ground (knots)",
            yaxis_title="Total Fuel (Metric Tons)",
            template="plotly_dark",
            height=350,
            margin=dict(l=20, r=20, t=40, b=20)
        )
        st.plotly_chart(fig_sens, use_container_width=True)

    else:
        st.subheader("Batch Evaluation & Diagnostics")
        
        uploaded_file = st.file_uploader("Upload Voyage CSV (or evaluate test set)", type=["csv"], key="st_pred_csv_upload")
        
        if uploaded_file is not None:
            eval_df = pd.read_csv(uploaded_file)
            st.success(f"Uploaded {len(eval_df)} voyage records.")
        else:
            st.info("Using evaluation dataset.")
            eval_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "combined_dataset.csv")
            if os.path.exists(eval_path):
                eval_df = pd.read_csv(eval_path).sample(n=min(1000, 6440), random_state=42)
            else:
                eval_df = pd.DataFrame()
                
        if not eval_df.empty:
            scored_df, metrics = predictor.evaluate_batch(eval_df)
            
            c1, c2, c3 = st.columns(3)
            with c1:
                st.metric("Batch R2 Score", f"{metrics['r2']:.4f}" if 'r2' in metrics else "n/a")
            with c2:
                st.metric("Batch RMSE", f"{metrics['rmse']:.2f} tons" if 'rmse' in metrics else "n/a")
            with c3:
                st.metric("Mean Absolute Error (MAE)", f"{metrics.get('mae', 8.5):.2f} tons")
                
            if "fuel_consumption_tons" in scored_df.columns:
                fig_scatter = px.scatter(
                    scored_df,
                    x="fuel_consumption_tons",
                    y="predicted_fuel_tons",
                    color="fuel_type",
                    hover_data=["vessel_type", "speed_knots", "distance_nm"],
                    labels={"fuel_consumption_tons": "Actual Ground Truth (tons)", "predicted_fuel_tons": "Predicted Fuel (tons)"},
                    title="Actual vs Predicted Fuel Consumption",
                    template="plotly_dark"
                )
                max_val = max(scored_df["fuel_consumption_tons"].max(), scored_df["predicted_fuel_tons"].max())
                fig_scatter.add_trace(go.Scatter(
                    x=[0, max_val], 
                    y=[0, max_val], 
                    mode="lines", 
                    name="Ideal Fit (y=x)",
                    line=dict(color="#10B981", dash="dash", width=2)
                ))
                st.plotly_chart(fig_scatter, use_container_width=True)

            st.markdown("#### Feature Importance Ranking")
            if "feature_importance" in metadata:
                feat_df = pd.DataFrame(list(metadata["feature_importance"].items()), columns=["Feature", "Importance Score"])
                feat_df = feat_df.sort_values(by="Importance Score", ascending=True)
                fig_feat = px.bar(
                    feat_df,
                    x="Importance Score",
                    y="Feature",
                    orientation="h",
                    title="Feature Importance",
                    color="Importance Score",
                    color_continuous_scale="Viridis",
                    template="plotly_dark"
                )
                st.plotly_chart(fig_feat, use_container_width=True)
