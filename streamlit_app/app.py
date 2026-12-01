"""
Main Streamlit Application Dashboard
Quantum-Inspired Green Fleet Management Framework
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

import random
import numpy as np
import streamlit as st

# Set page configuration
st.set_page_config(
    page_title="Quantum Green Fleet Management Framework",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS styling (Ink Maritime Palette)
st.markdown("""
<style>
    .main, [data-testid="stAppViewContainer"] {
        background-color: #0B0D14;
        color: #EEF0F5;
    }
    [data-testid="stSidebar"] {
        background-color: #07080D;
        border-right: 1px solid rgba(238, 240, 245, 0.08);
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        background-color: #11141C;
        padding: 4px;
        border-radius: 8px;
        border: 1px solid rgba(238, 240, 245, 0.08);
    }
    .stTabs [data-baseweb="tab"] {
        height: 36px;
        background-color: transparent;
        border-radius: 6px;
        color: #A3A9B8;
        font-weight: 500;
        font-size: 13px;
        padding-left: 14px;
        padding-right: 14px;
    }
    .stTabs [aria-selected="true"] {
        background-color: #1A1E28 !important;
        color: #EEF0F5 !important;
        border: 1px solid rgba(238, 240, 245, 0.14) !important;
        box-shadow: inset 0 1px 0 rgba(238, 240, 245, 0.06);
    }
    [data-testid="stMetricValue"] {
        font-size: 26px;
        font-weight: 500;
        font-variant-numeric: tabular-nums;
        color: #EEF0F5;
    }
    .header-box {
        background-color: #11141C;
        padding: 20px 24px;
        border-radius: 12px;
        margin-bottom: 20px;
        border: 1px solid rgba(238, 240, 245, 0.08);
        box-shadow: inset 0 1px 0 rgba(238, 240, 245, 0.06);
    }
    .header-title {
        color: #EEF0F5;
        font-size: 22px;
        font-weight: 500;
        margin-bottom: 4px;
    }
    .header-subtitle {
        color: #A3A9B8;
        font-size: 13px;
    }
</style>
""", unsafe_allow_html=True)

# Import tab renderers directly from streamlit_app package
from streamlit_app.tab_predictor import render_predictor_tab
from streamlit_app.tab_optimizer import render_optimizer_tab
from streamlit_app.tab_scenarios import render_scenarios_tab
from streamlit_app.tab_benchmark import render_benchmark_tab

# Header Banner
st.markdown("""
<div class="header-box">
    <div class="header-title">Green fleet optimization &amp; propulsion</div>
    <div class="header-subtitle">
        Multi-objective fleet deployment and hydrodynamic fuel prediction (Streamlit console)
    </div>
</div>
""", unsafe_allow_html=True)

# Sidebar Navigation & Control
with st.sidebar:
    st.markdown("### Fleet command")
    st.markdown("""
    **Framework:** Green fleet optimizer  
    **Predictor:** CatBoost regressor  
    **Optimizer:** NumPy QIEA engine  
    **Compliance:** IMO MEPC.337(76) CII  
    """)

    st.markdown("---")
    st.markdown("#### Model actions")
    if st.button("Retrain predictor model", width="stretch"):
        from core.fuel_predictor import get_fuel_predictor
        with st.spinner("Retraining model..."):
            p = get_fuel_predictor()
            meta = p.train(random_state=random.randint(100, 99999))
            st.success(f"Retrained model. Test R²: {meta['test_r2']:.4f} (RMSE: {meta['test_rmse']:.2f} t)")
            
    st.markdown("---")
    st.markdown("""
    <div style="font-size: 12px; color: #7A8296;">
        Calculations follow IMO Carbon Intensity Indicator (CII) &amp; WtW emission factors.
    </div>
    """, unsafe_allow_html=True)

# Main Navigation Tabs
tabs = st.tabs([
    "Quantum Fleet Optimizer",
    "Alternative Fuel Scenarios",
    "QIEA vs NSGA-II Benchmark",
    "Fuel Consumption Predictor"
])

with tabs[0]:
    render_optimizer_tab()

with tabs[1]:
    render_scenarios_tab()

with tabs[2]:
    render_benchmark_tab()

with tabs[3]:
    render_predictor_tab()
