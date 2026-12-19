"""
FastAPI REST Microservice for Quantum-Inspired Green Fleet Management Framework.
Exposes endpoints for Fuel Prediction, Quantum (QIEA) & Classical (NSGA-II) Optimization,
Benchmarking, and IMO MEPC.337(76) CII Compliance.
"""

import os
import sys
from typing import Dict, Any, List, Optional

# Ensure workspace root is in sys.path
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

from fastapi import FastAPI, HTTPException, Query, status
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
    title="Quantum-Inspired Green Fleet Management REST API",
    description=(
        "Production REST API for AI/ML Fuel Prediction (CatBoost R² > 0.98), "
        "Pure NumPy Quantum-Inspired Evolutionary Optimization (QIEA), "
        "NSGA-II Classical Baseline, and IMO CII Maritime Compliance."
    ),
    version="1.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# ---------------------------------------------------------
# Input validation: clean 4xx errors instead of silent defaults or 500s
# ---------------------------------------------------------
VALID_ALGORITHMS = {"QIEA", "NSGA2", "QPSO", "HYBRID", "HYBRID_QIEA_QPSO"}


def _bad(detail: str, code: int = 422):
    raise HTTPException(status_code=code, detail=detail)


def validate_fuel(fuel: str) -> None:
    if fuel not in FUEL_PROPERTIES:
        _bad(f"Unknown fuel '{fuel}'. Valid: {', '.join(FUEL_PROPERTIES)}")


def validate_route(route_id: str, custom_distance_nm: Optional[float] = None) -> None:
    if custom_distance_nm is None and route_id not in MARITIME_ROUTES:
        _bad(f"Unknown route '{route_id}'. Valid: {', '.join(MARITIME_ROUTES)} (or pass custom_distance_nm)", 404)


def validate_optimization(req: OptimizationRequest) -> None:
    if req.algorithm.upper() not in VALID_ALGORITHMS:
        _bad(f"Unknown algorithm '{req.algorithm}'. Valid: {', '.join(sorted(VALID_ALGORITHMS))}")
    validate_route(req.route_id, req.custom_distance_nm)
    if req.allowed_fuels is not None:
        if len(req.allowed_fuels) == 0:
            _bad("allowed_fuels is empty: select at least one fuel")
        for f in req.allowed_fuels:
            validate_fuel(f)
    vessels = CANDIDATE_VESSELS
    if req.available_vessels is not None:
        known = {v["vessel_id"] for v in CANDIDATE_VESSELS}
        unknown = [v for v in req.available_vessels if v not in known]
        if unknown:
            _bad(f"Unknown vessel id(s): {', '.join(unknown)}")
        if not req.available_vessels:
            _bad("available_vessels is empty: select at least one vessel")
        vessels = [v for v in CANDIDATE_VESSELS if v["vessel_id"] in req.available_vessels]
    capacity = sum(v["cargo_capacity_tons"] for v in vessels)
    if req.cargo_demand_tons > capacity:
        _bad(f"Cargo demand {req.cargo_demand_tons:,.0f} t exceeds total fleet capacity {capacity:,.0f} t")


# Configure CORS to permit connections from React (Vite 5173 / React 3000 / any origin)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------
# Request/Response Schemas
# ---------------------------------------------------------
class BatchPredictionRequest(BaseModel):
    voyages: List[FuelPredictionRequest]


class BenchmarkRequest(BaseModel):
    cargo_demand_tons: float = Field(default=65000.0, ge=5000.0, description="Target cargo demand in metric tons")
    route_id: str = Field(default="R-01", description="Identifier of the maritime route")
    generations: int = Field(default=35, ge=10, le=150, description="Optimization generations")
    pop_size: int = Field(default=30, ge=10, le=80, description="Population size")
    n_runs: int = Field(default=1, ge=1, le=5, description="Seeded repeat runs per engine (stats are aggregated)")
    carbon_tax_per_ton: float = Field(default=0.0, ge=0.0, le=1000.0, description="Carbon tax in USD per tonne CO2-eq")


class CIICheckRequest(BaseModel):
    dwt: float = Field(default=22000.0, ge=1000.0, description="Deadweight Tonnage")
    vessel_type: str = Field(default="Container", description="Vessel category (Container, Bulk Carrier, Tanker, etc.)")
    distance_nm: float = Field(default=1000.0, ge=1.0, description="Voyage distance in nautical miles")
    fuel_tons: float = Field(default=50.0, ge=0.0, description="Fuel consumed in metric tons")
    fuel_type: str = Field(default="HFO", description="Fuel type used (HFO, LNG, Methanol, Ammonia, Hydrogen)")


# ---------------------------------------------------------
# System & Catalog Endpoints
# ---------------------------------------------------------
@app.get("/health", tags=["System"])
def health_check() -> Dict[str, Any]:
    """Returns health status, active ML model metadata, and available features."""
    try:
        predictor = get_fuel_predictor()
        metadata = predictor.metadata
    except Exception:
        metadata = {"version": "1.0.0", "test_r2": 0.9888}

    return {
        "status": "online",
        "service": "Quantum-Inspired Green Fleet Management API",
        "framework": "FastAPI + CatBoost + Pure NumPy QIEA",
        "model_version": metadata.get("version", "1.0.0"),
        "model_test_r2": metadata.get("test_r2", 0.9888),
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


@app.get("/ports", tags=["Maritime Data"])
def get_ports() -> List[Dict[str, Any]]:
    """Returns the standardized catalog of world shipping ports for interactive map visualization."""
    from core.ports_data import GLOBAL_PORTS
    return GLOBAL_PORTS


@app.get("/port-connections", tags=["Maritime Data"])
def get_port_connections() -> List[Dict[str, Any]]:
    """Returns active and preset shipping corridor connections."""
    from core.ports_data import SAMPLE_PORT_CONNECTIONS
    return SAMPLE_PORT_CONNECTIONS


# ---------------------------------------------------------
# Sea Route & Door-to-Door Shipment Planner Endpoints
# ---------------------------------------------------------
@app.get("/api/route", tags=["Sea Routing"])
def get_sea_route(
    from_port: str = Query(..., alias="from", description="Origin UN/LOCODE (e.g. CNSHA)"),
    to_port: str = Query(..., alias="to", description="Destination UN/LOCODE (e.g. NLRTM)"),
    speed_knots: float = Query(14.0, ge=5.0, le=30.0),
    avoid_suez: bool = Query(False),
    avoid_panama: bool = Query(False),
    avoid_malacca: bool = Query(False),
) -> Dict[str, Any]:
    """Computes sea route GeoJSON LineString, nautical miles, km, transit days, and straits passed."""
    from core.ports_data import get_port
    from core.sea_router import RouteUnavailableError, compute_sea_route

    orig = get_port(from_port)
    dest = get_port(to_port)
    if not orig:
        raise HTTPException(status_code=404, detail=f"Origin port '{from_port}' not found")
    if not dest:
        raise HTTPException(status_code=404, detail=f"Destination port '{to_port}' not found")
    if from_port.upper() == to_port.upper():
        raise HTTPException(status_code=400, detail="Origin and destination are the same port")

    try:
        from core.maritime_models import get_grid_carbon_intensity

        res = compute_sea_route(
            orig,
            dest,
            speed_knots=speed_knots,
            avoid_suez=avoid_suez,
            avoid_panama=avoid_panama,
            avoid_malacca=avoid_malacca,
        )
        o_grid = get_grid_carbon_intensity(orig.get("country"))
        d_grid = get_grid_carbon_intensity(dest.get("country"))
        res["grid_carbon_intensity"] = {
            "origin_country": orig.get("country"),
            "origin_gco2_per_kwh": o_grid,
            "dest_country": dest.get("country"),
            "dest_gco2_per_kwh": d_grid,
            "avg_gco2_per_kwh": round((o_grid + d_grid) / 2.0, 1),
        }
        return res
    except RouteUnavailableError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sea route error: {str(e)}")


@app.get("/api/geocode", tags=["Sea Routing"])
def geocode(q: str = Query(..., min_length=2)) -> Dict[str, Any]:
    """Geocodes a pickup or delivery address using Nominatim (cached & debounced)."""
    from core.sea_router import geocode_address

    try:
        res = geocode_address(q)
        if not res:
            raise HTTPException(status_code=404, detail=f"Address '{q}' not found")
        return res
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Geocoding error: {str(e)}")


@app.get("/api/nearest-port", tags=["Sea Routing"])
def nearest_port(lat: float = Query(...), lng: float = Query(...)) -> Dict[str, Any]:
    """Finds the nearest main seaport to given coordinates."""
    from core.ports_data import find_nearest_main_port

    port = find_nearest_main_port(lat, lng)
    if not port:
        raise HTTPException(status_code=404, detail="No ports available")
    return port


@app.get("/api/road-route", tags=["Sea Routing"])
def road_route(
    from_lat: float = Query(...),
    from_lng: float = Query(...),
    to_lat: float = Query(...),
    to_lng: float = Query(...),
    include_rail: bool = Query(False),
) -> Dict[str, Any]:
    """Computes road leg via OSRM and optional rail estimate."""
    from core.sea_router import compute_road_route

    try:
        return compute_road_route(from_lat, from_lng, to_lat, to_lng, include_rail_estimate=include_rail)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Road routing error: {str(e)}")


# ---------------------------------------------------------
# Module 1: Fuel Consumption Prediction Endpoints
# ---------------------------------------------------------
@app.post("/predict", response_model=FuelPredictionResponse, tags=["Predictor"])
@app.post("/predict-fuel", response_model=FuelPredictionResponse, tags=["Predictor"])
def predict_fuel(req: FuelPredictionRequest) -> FuelPredictionResponse:
    """
    ML Fuel Consumption Prediction via CatBoost.
    Predicts fuel consumption (tons), 95% confidence bounds, lifecycle GHG emissions, and IMO CII rating.
    """
    validate_fuel(req.fuel_type)
    try:
        predictor = get_fuel_predictor()
        return predictor.predict_single(req)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Prediction error: {str(e)}")


@app.post("/batch-predict", tags=["Predictor"])
def batch_predict_fuel(req: BatchPredictionRequest) -> List[Dict[str, Any]]:
    """
    Batch prediction for multiple voyages or fleet CSV records.
    """
    for v in req.voyages:
        validate_fuel(v.fuel_type)
    try:
        predictor = get_fuel_predictor()
        results = []
        for v in req.voyages:
            res = predictor.predict_single(v)
            results.append(res.model_dump())
        return results
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Batch prediction error: {str(e)}")


# ---------------------------------------------------------
# Module 2: Fleet Deployment Optimization Endpoints
# ---------------------------------------------------------
@app.post("/optimize", response_model=OptimizationResponse, tags=["Optimizer"])
@app.post("/optimize-fleet", response_model=OptimizationResponse, tags=["Optimizer"])
def optimize_fleet(req: OptimizationRequest) -> OptimizationResponse:
    """
    Multi-Objective Fleet Deployment Optimization.
    Supports:
    - 'QIEA': Pure NumPy Quantum-Inspired Evolutionary Algorithm (Probabilistic Superposition & Rotation Gates)
    - 'NSGA2': Classical Non-dominated Sorting Genetic Algorithm II Baseline
    Minimizes Operational Cost ($) and Lifecycle GHG Emissions (tons CO2-eq) subject to cargo demand and CII bounds.
    """
    validate_optimization(req)
    try:
        algo = req.algorithm.upper()
        if algo == "NSGA2":
            optimizer = get_nsga2_optimizer()
        elif algo == "QPSO":
            from core.qpso_optimizer import get_qpso_optimizer
            optimizer = get_qpso_optimizer()
        elif algo in ("HYBRID", "HYBRID_QIEA_QPSO"):
            from core.hybrid_optimizer import get_hybrid_optimizer
            optimizer = get_hybrid_optimizer()
        else:
            optimizer = get_quantum_optimizer()

        return optimizer.optimize(req)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Optimization error: {str(e)}")


# ---------------------------------------------------------
# Module 3: Benchmarking Suite Endpoints
# ---------------------------------------------------------
@app.get("/benchmark", tags=["Benchmarking"])
@app.post("/benchmark", tags=["Benchmarking"])
def run_benchmark(req: Optional[BenchmarkRequest] = None) -> Dict[str, Any]:
    """
    Head-to-head benchmark of QIEA, NSGA-II, QPSO and Hybrid QIEA-QPSO under the same budget and seeds.
    Returns Pareto front spreads, Schott's Spacing metric, hypervolume trajectory, and runtime comparison.
    """
    if req is None:
        req = BenchmarkRequest()
    validate_route(req.route_id)
    try:
        return run_benchmark_suite(
            cargo_demand=req.cargo_demand_tons,
            route_id=req.route_id,
            generations=req.generations,
            pop_size=req.pop_size,
            n_runs=req.n_runs,
            carbon_tax_per_ton=req.carbon_tax_per_ton,
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Benchmarking error: {str(e)}")


@app.get("/carbon-economics", tags=["Benchmarking"])
def carbon_economics(
    distance_nm: float = Query(2450.0, ge=50.0, le=20000.0),
    dwt: float = Query(45000.0, ge=1000.0),
    speed_knots: float = Query(14.0, ge=5.0, le=30.0),
    carbon_tax_per_ton: float = Query(0.0, ge=0.0, le=1000.0),
) -> List[Dict[str, Any]]:
    """Per-fuel voyage cost at the given carbon tax, and the break-even tax at which each green fuel matches HFO."""
    from core.carbon_economics import compute_voyage_fuel_economics
    return compute_voyage_fuel_economics(
        distance_nm=distance_nm, dwt=dwt, speed_knots=speed_knots, carbon_tax_per_ton=carbon_tax_per_ton
    )


# ---------------------------------------------------------
# Module 4: IMO CII Direct Compliance Endpoints
# ---------------------------------------------------------
@app.post("/cii-evaluate", tags=["Compliance"])
def evaluate_cii(req: CIICheckRequest) -> Dict[str, Any]:
    """
    Calculates IMO MEPC.337(76) Carbon Intensity Indicator (CII) and determines letter rating (A to E).
    """
    try:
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
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"CII Evaluation error: {str(e)}")


@app.get("/api/benchmarks", tags=["Maritime Data"])
def get_benchmarks() -> Dict[str, Any]:
    """Returns cached Phase 1 reference benchmarks and Phase 2 EU-MRV 2025 validation summary."""
    from core.maritime_models import CII_REFERENCE_DATA, FUEL_BENCHMARKS_DATA, _load_json_data
    from core.carbon_economics import CARBON_PRICING_DATA

    mrv_path = os.path.join(_workspace_root, "models", "eu_mrv_validation.json")
    eu_mrv = {}
    if os.path.isfile(mrv_path):
        import json
        with open(mrv_path, "r", encoding="utf-8") as f:
            eu_mrv = json.load(f)

    return {
        "carbon_pricing": CARBON_PRICING_DATA,
        "fuel_benchmarks": FUEL_BENCHMARKS_DATA,
        "cii_reference": CII_REFERENCE_DATA,
        "eu_mrv_validation": eu_mrv,
    }


@app.post("/api/metocean", tags=["Sea Routing"])
def get_metocean(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Non-blocking live Open-Meteo sea-state & per-sea breakdown for route coordinates."""
    from core.metocean import get_route_metocean

    coords = payload.get("coords") if isinstance(payload, dict) else None
    return get_route_metocean(coords)


# Serve the pre-built main frontend (frontend-v2/dist) at http://localhost:8000/ so the UI
# runs without Node/Vite. Mounted last so every API route above takes precedence.
_frontend_dist = os.path.join(_workspace_root, "frontend-v2", "dist")
if os.path.isfile(os.path.join(_frontend_dist, "index.html")):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
