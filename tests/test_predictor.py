"""
Unit Tests for Module 1: Fuel Consumption Predictor
Quantum-Inspired Green Fleet Management Framework (SIH 2026)
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

import pytest
import pandas as pd
from core.fuel_predictor import get_fuel_predictor, FuelPredictor
from core.maritime_models import FuelPredictionRequest

def test_predictor_accuracy_target():
    """Verify CatBoost model achieves R^2 > 0.85 on test data."""
    predictor = get_fuel_predictor()
    r2 = predictor.metadata.get("test_r2", 0.0)
    assert r2 >= 0.85, f"CatBoost R² was {r2}, expected >= 0.85"

def test_single_voyage_inference():
    """Verify single voyage prediction returns valid numeric outputs and confidence interval."""
    predictor = get_fuel_predictor()
    req = FuelPredictionRequest(
        vessel_name="CPS Triton",
        vessel_type="Container Ship (Feeder)",
        dwt=22000.0,
        speed_knots=16.0,
        distance_nm=1500.0,
        fuel_type="Methanol",
        weather_condition="Moderate"
    )
    res = predictor.predict_single(req)
    
    assert res.predicted_fuel_tons > 0.0
    assert len(res.confidence_interval_tons) == 2
    assert res.confidence_interval_tons[0] <= res.predicted_fuel_tons <= res.confidence_interval_tons[1]
    assert res.lifecycle_ghg_emissions_tons > 0.0
    assert res.fuel_cost_usd > 0.0
    assert res.cii_grade in ["A", "B", "C", "D", "E"]

def test_alternative_fuel_scaling():
    """Verify hydrogen / ammonia show lower GHG emissions than HFO for identical voyage."""
    predictor = get_fuel_predictor()
    req_hfo = FuelPredictionRequest(dwt=30000.0, speed_knots=15.0, distance_nm=1000.0, fuel_type="HFO")
    req_h2 = FuelPredictionRequest(dwt=30000.0, speed_knots=15.0, distance_nm=1000.0, fuel_type="Hydrogen")
    
    res_hfo = predictor.predict_single(req_hfo)
    res_h2 = predictor.predict_single(req_h2)
    
    assert res_h2.lifecycle_ghg_emissions_tons < res_hfo.lifecycle_ghg_emissions_tons * 0.2
