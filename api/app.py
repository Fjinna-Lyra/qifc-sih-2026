"""
FastAPI Backend for Quantum-Inspired Green Fleet Management Framework
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

from typing import Dict, Any, List
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from core.maritime_models import (
    FUEL_PROPERTIES, 
    CANDIDATE_VESSELS, 
    MARITIME_ROUTES,
    calculate_cii_reference, 
    evaluate_cii_rating,
    FuelPredictionRequest, 
    FuelPredictionResponse,
    OptimizationRequest, 
    OptimizationResponse
)
from core.fuel_predictor import get_fuel_predictor
from core.qiea_optimizer import get_quantum_optimizer
from core.nsga2_optimizer import get_nsga2_optimizer
from core.benchmark import run_benchmark_suite

app = FastAPI(
    title="Quantum-Inspired Green Fleet Management API",
    description="Backend API for AI/ML Fuel Prediction, Pure NumPy Quantum-Inspired Evolutionary Optimization (QIEA), and IMO CII Compliance for SIH 2026.",
    version="1.0.0"
)

# Enable CORS for Streamlit / React / any frontend clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------
# Health & Metadata Endpoints
# ---------------------------------------------------------
@app.get("/health", tags=["System"])
def health_check() -> Dict[str, Any]:
    predictor = get_fuel_predictor()
    return {
        "status": "online",
        "service": "Quantum Green Fleet Management Framework",
        "hackathon": "Smart India Hackathon 2026 (Problem 26138)",
        "model_version": predictor.metadata.get("version", "1.0.0"),
        "model_test_r2": predictor.metadata.get("test_r2", "N/A"),
        "supported_fuels": list(FUEL_PROPERTIES.keys()),
        "candidate_vessels": len(CANDIDATE_VESSELS),
        "available_corridors": len(MARITIME_ROUTES)
    }

@app.get("/fuels", tags=["Maritime Data"])
def get_fuel_catalog() -> Dict[str, Any]:
    """Returns thermodynamic, economic, and emission properties of all 5 supported marine fuels."""
    return FUEL_PROPERTIES

@app.get("/vessels", tags=["Maritime Data"])
def get_vessel_catalog() -> List[Dict[str, Any]]:
    """Returns candidate fleet specifications including DWT, capacities, and fuel compatibilities."""
    return CANDIDATE_VESSELS

@app.get("/routes", tags=["Maritime Data"])
def get_route_catalog() -> Dict[str, Any]:
    """Returns standard Green Corridors with distances, weather factors, and shore power readiness."""
    return MARITIME_ROUTES

# ---------------------------------------------------------
# Module 1: Fuel Consumption Prediction Endpoints
# ---------------------------------------------------------
@app.post("/predict-fuel", response_model=FuelPredictionResponse, tags=["Predictor"])
def predict_fuel(req: FuelPredictionRequest) -> FuelPredictionResponse:
    """
    ML Fuel Consumption Prediction via CatBoost.
    Accepts vessel parameters, voyage distance, environmental conditions, and fuel type.
    Returns predicted fuel consumption (tons), 95% confidence bounds, lifecycle GHG emissions, and IMO CII rating.
    """
    try:
        predictor = get_fuel_predictor()
        return predictor.predict_single(req)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction error: {str(e)}")

# ---------------------------------------------------------
# Module 2: Quantum Fleet Optimizer Endpoints
# ---------------------------------------------------------
@app.post("/optimize-fleet", response_model=OptimizationResponse, tags=["Optimizer"])
def optimize_fleet(req: OptimizationRequest) -> OptimizationResponse:
    """
    Multi-Objective Fleet Deployment Optimization.
    Supports:
    - 'QIEA': Pure NumPy Quantum-Inspired Evolutionary Algorithm (Probabilistic Superposition & Rotation Gates)
    - 'NSGA2': Classical Non-dominated Sorting Genetic Algorithm II Baseline
    Minimizes Operational Cost ($) and Lifecycle GHG Emissions (tons CO2-eq) subject to cargo demand and CII bounds.
    """
    try:
        if req.algorithm.upper() == "NSGA2":
            optimizer = get_nsga2_optimizer()
        else:
            optimizer = get_quantum_optimizer()
            
        return optimizer.optimize(req)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Optimization error: {str(e)}")

# ---------------------------------------------------------
# Benchmarking Endpoint
# ---------------------------------------------------------
class BenchmarkRequest(BaseModel):
    cargo_demand_tons: float = Field(default=65000.0, ge=5000.0)
    route_id: str = Field(default="R-01")
    generations: int = Field(default=35, ge=10, le=150)
    pop_size: int = Field(default=30, ge=10, le=80)

@app.post("/benchmark", tags=["Benchmarking"])
def run_benchmark(req: BenchmarkRequest) -> Dict[str, Any]:
    """
    Executes simultaneous head-to-head benchmarking between QIEA and NSGA-II.
    Returns Pareto front spreads, Schott's Spacing metric, hypervolume trajectory, and runtime comparison.
    """
    try:
        return run_benchmark_suite(
            cargo_demand=req.cargo_demand_tons,
            route_id=req.route_id,
            generations=req.generations,
            pop_size=req.pop_size
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Benchmarking error: {str(e)}")

# ---------------------------------------------------------
# IMO CII Direct Evaluation Endpoint
# ---------------------------------------------------------
class CIICheckRequest(BaseModel):
    dwt: float = Field(default=22000.0, ge=1000.0)
    vessel_type: str = Field(default="Container")
    distance_nm: float = Field(default=1000.0, ge=1.0)
    fuel_tons: float = Field(default=50.0, ge=0.0)
    fuel_type: str = Field(default="HFO")

@app.post("/cii-evaluate", tags=["Compliance"])
def evaluate_cii(req: CIICheckRequest) -> Dict[str, Any]:
    """
    Calculates IMO MEPC.337(76) Carbon Intensity Indicator (CII) and determines letter rating (A to E).
    """
    fuel_key = req.fuel_type if req.fuel_type in FUEL_PROPERTIES else "HFO"
    fuel_props = FUEL_PROPERTIES[fuel_key]
    
    total_energy_mj = req.fuel_tons * 1000.0 * fuel_props["lhv_mj_per_kg"]
    co2_tons = (total_energy_mj * fuel_props["emission_factor_mj"]) / 1000.0
    
    attained_cii = (co2_tons * 1e6) / (req.dwt * req.distance_nm)
    required_cii = calculate_cii_reference(req.dwt, req.vessel_type)
    rating_eval = evaluate_cii_rating(attained_cii, required_cii)
    
    return {
        "attained_cii": round(attained_cii, 3),
        "required_cii": round(required_cii, 3),
        "cii_grade": rating_eval["grade"],
        "cii_description": rating_eval["description"],
        "is_compliant": rating_eval["is_compliant"],
        "grade_color": rating_eval["color"],
        "lifecycle_co2_tons": round(co2_tons, 3)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
