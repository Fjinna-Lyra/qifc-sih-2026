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

# Set page configuration with standard title
st.set_page_config(
    page_title="Quantum Green Fleet Management Framework",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS styling for a clean, human-designed interface
st.markdown("""
<style>
    .main {
        background-color: #0F172A;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        background-color: #1E293B;
        padding: 6px;
        border-radius: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 42px;
        background-color: #0F172A;
        border-radius: 6px;
        color: #94A3B8;
        font-weight: 500;
        font-size: 14px;
        padding-left: 16px;
        padding-right: 16px;
    }
    .stTabs [aria-selected="true"] {
        background-color: #0284C7 !important;
        color: #FFFFFF !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 24px;
        font-weight: 600;
        color: #F8FAFC;
    }
    .header-box {
        background-color: #1E293B;
        padding: 20px 24px;
        border-radius: 8px;
        margin-bottom: 20px;
        border: 1px solid #334155;
    }
    .header-title {
        color: #F8FAFC;
        font-size: 24px;
        font-weight: 700;
        margin-bottom: 4px;
    }
    .header-subtitle {
        color: #94A3B8;
        font-size: 14px;
    }
</style>
""", unsafe_allow_html=True)

# Import tab renderers
from dashboard.tab_predictor import render_predictor_tab
from dashboard.tab_optimizer import render_optimizer_tab
from dashboard.tab_scenarios import render_scenarios_tab
from dashboard.tab_benchmark import render_benchmark_tab

# Header Banner
st.markdown("""
<div class="header-box">
    <div class="header-title">Quantum-Inspired Green Fleet Management Framework</div>
    <div class="header-subtitle">
        Multi-Objective Fleet Optimization & Hydrodynamic Propulsion Fuel Prediction System
    </div>
</div>
""", unsafe_allow_html=True)

# Sidebar Navigation & Control
with st.sidebar:
    st.markdown("### Fleet Command Center")
    st.markdown("""
    **Framework:** Green Fleet Optimizer  
    **Predictor:** CatBoost Regressor  
    **Optimizer:** NumPy QIEA Engine  
    **Compliance:** IMO MEPC.337(76) CII  
    """)

    
    st.markdown("---")
    st.markdown("#### Model Actions")
    if st.button("Retrain Predictor Model", width="stretch"):
        from core.fuel_predictor import get_fuel_predictor
        with st.spinner("Retraining model..."):
            p = get_fuel_predictor()
            meta = p.train(random_state=random.randint(100, 99999))
            st.success(f"Retrained successfully! New R2: {meta['test_r2']:.4f} (RMSE: {meta['test_rmse']:.2f})")
            
    st.markdown("---")
    st.markdown("""
    <div style="font-size: 12px; color: #64748B;">
        Calculations follow IMO Carbon Intensity Indicator (CII) & WtW emission factors.
    </div>
    """, unsafe_allow_html=True)

# Main Navigation Tabs (Fuel Predictor at last)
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

