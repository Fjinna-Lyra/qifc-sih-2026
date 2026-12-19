"""
Maritime Domain Models & IMO CII Compliance Calculations
"""

import json
import os
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
import numpy as np

_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def _load_json_data(filename: str) -> Dict[str, Any]:
    path = os.path.join(_DATA_DIR, filename)
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


CII_REFERENCE_DATA = _load_json_data("cii_reference_factors.json")
FUEL_BENCHMARKS_DATA = _load_json_data("fuel_benchmarks.json")
GRID_INTENSITY_DATA = _load_json_data("grid_carbon_intensity.json")


def get_grid_carbon_intensity(country_code: Optional[str]) -> float:
    """Returns Ember grid emissions intensity (gCO2e/kWh) for an ISO-2 country code, or world default."""
    default_val = float(GRID_INTENSITY_DATA.get("world_default_gco2_per_kwh", 458.96))
    if not country_code:
        return default_val
    entry = GRID_INTENSITY_DATA.get("countries", {}).get(country_code.strip().upper())
    if entry and entry.get("gco2_per_kwh") is not None:
        return float(entry["gco2_per_kwh"])
    return default_val

# Alternative Fuel Properties (LHV, Energy Density, Emissions, Cost)
FUEL_PROPERTIES = {
    "HFO": {
        "name": "Heavy Fuel Oil (HFO)",
        "energy_density_factor": 1.0,
        "emission_factor_mj": 0.085,      # kg CO2-eq / MJ
        "lhv_mj_per_kg": 40.2,           # MJ / kg
        "emission_factor_ton": 3.114,     # ton CO2 / ton fuel (IMO standard)
        "cost_per_ton": 620.0,            # USD / metric ton
        "storage_temp_c": 40.0,
        "maturity": "Commercial Standard",
        "ghg_reduction_pct": 0.0,
        "bunkering_availability": "Global (100%)"
    },
    "LNG": {
        "name": "Liquefied Natural Gas (LNG)",
        "energy_density_factor": 0.60,
        "emission_factor_mj": 0.065,      # kg CO2-eq / MJ (includes methane slip)
        "lhv_mj_per_kg": 49.0,
        "emission_factor_ton": 2.750,
        "cost_per_ton": 780.0,
        "storage_temp_c": -162.0,
        "maturity": "Established Bridge",
        "ghg_reduction_pct": 23.5,
        "bunkering_availability": "Major Ports (65%)"
    },
    "Methanol": {
        "name": "Green E-Methanol",
        "energy_density_factor": 0.50,
        "emission_factor_mj": 0.015,
        "lhv_mj_per_kg": 19.9,
        "emission_factor_ton": 1.375,
        "cost_per_ton": 950.0,
        "storage_temp_c": 20.0,
        "maturity": "Rapidly Emerging",
        "ghg_reduction_pct": 82.3,
        "bunkering_availability": "Key Hubs (30%)"
    },
    "Ammonia": {
        "name": "Green Ammonia (NH3)",
        "energy_density_factor": 0.40,
        "emission_factor_mj": 0.005,
        "lhv_mj_per_kg": 18.6,
        "emission_factor_ton": 0.0,
        "cost_per_ton": 1100.0,
        "storage_temp_c": -33.0,
        "maturity": "Pilot Testing",
        "ghg_reduction_pct": 94.1,
        "bunkering_availability": "Pilot Corridors (15%)"
    },
    "Hydrogen": {
        "name": "Green Liquid Hydrogen (LH2)",
        "energy_density_factor": 0.25,
        "emission_factor_mj": 0.003,
        "lhv_mj_per_kg": 120.0,
        "emission_factor_ton": 0.0,
        "cost_per_ton": 2800.0,
        "storage_temp_c": -253.0,
        "maturity": "Early Stage / Demo",
        "ghg_reduction_pct": 96.5,
        "bunkering_availability": "Specialized Terminals (5%)"
    }
}

# Candidate Fleet Profiles
CANDIDATE_VESSELS = [
    {
        "vessel_id": "V-01",
        "vessel_name": "CPS Triton",
        "vessel_type": "Container Ship (Feeder)",
        "dwt": 22000,
        "capacity_teu": 1800,
        "cargo_capacity_tons": 22000,
        "min_speed": 10.0,
        "max_speed": 21.0,
        "design_speed": 16.5,
        "charter_cost_per_day": 14500.0,
        "fixed_daily_maint": 1800.0,
        "fuel_compatibility": ["HFO", "LNG", "Methanol"],
        "shore_power_equipped": True,
        "cii_reference_rating": 8.4
    },
    {
        "vessel_id": "V-02",
        "vessel_name": "CPS Poseidon",
        "vessel_type": "Bulk Carrier (Handymax)",
        "dwt": 45000,
        "capacity_teu": 0,
        "cargo_capacity_tons": 45000,
        "min_speed": 9.0,
        "max_speed": 16.0,
        "design_speed": 13.0,
        "charter_cost_per_day": 19000.0,
        "fixed_daily_maint": 2200.0,
        "fuel_compatibility": ["HFO", "LNG", "Ammonia"],
        "shore_power_equipped": True,
        "cii_reference_rating": 5.2
    },
    {
        "vessel_id": "V-03",
        "vessel_name": "OSS Ceto",
        "vessel_type": "Chemical / Oil Tanker",
        "dwt": 35000,
        "capacity_teu": 0,
        "cargo_capacity_tons": 35000,
        "min_speed": 9.5,
        "max_speed": 17.0,
        "design_speed": 14.0,
        "charter_cost_per_day": 17500.0,
        "fixed_daily_maint": 2100.0,
        "fuel_compatibility": ["HFO", "LNG", "Methanol", "Hydrogen"],
        "shore_power_equipped": False,
        "cii_reference_rating": 6.8
    },
    {
        "vessel_id": "V-04",
        "vessel_name": "Sagar Samrat Green",
        "vessel_type": "Container Ship (Post-Panamax)",
        "dwt": 65000,
        "capacity_teu": 5500,
        "cargo_capacity_tons": 65000,
        "min_speed": 11.0,
        "max_speed": 22.5,
        "design_speed": 18.0,
        "charter_cost_per_day": 28000.0,
        "fixed_daily_maint": 3200.0,
        "fuel_compatibility": ["HFO", "LNG", "Methanol", "Ammonia"],
        "shore_power_equipped": True,
        "cii_reference_rating": 4.5
    },
    {
        "vessel_id": "V-05",
        "vessel_name": "Varuna Coastal Express",
        "vessel_type": "Oil Service / Feeder Boat",
        "dwt": 12000,
        "capacity_teu": 900,
        "cargo_capacity_tons": 12000,
        "min_speed": 8.0,
        "max_speed": 18.0,
        "design_speed": 14.0,
        "charter_cost_per_day": 9500.0,
        "fixed_daily_maint": 1200.0,
        "fuel_compatibility": ["HFO", "Methanol", "Hydrogen"],
        "shore_power_equipped": True,
        "cii_reference_rating": 10.5
    }
]

# Maritime Shipping Corridors
MARITIME_ROUTES = {
    "R-01": {
        "name": "JNPT Mumbai to Port of Singapore",
        "origin": "JNPT (Navi Mumbai)",
        "destination": "Port of Singapore",
        "distance_nm": 2450.0,
        "avg_weather_factor": 1.05,
        "shore_power_avail_origin": True,
        "shore_power_avail_dest": True,
        "grid_carbon_intensity_g_kwh": 710.0
    },
    "R-02": {
        "name": "Chennai to Port of Colombo",
        "origin": "Chennai Port",
        "destination": "Port of Colombo (Sri Lanka)",
        "distance_nm": 620.0,
        "avg_weather_factor": 1.08,
        "shore_power_avail_origin": True,
        "shore_power_avail_dest": True,
        "grid_carbon_intensity_g_kwh": 710.0
    },
    "R-03": {
        "name": "Visakhapatnam to Chittagong",
        "origin": "Visakhapatnam Port",
        "destination": "Port of Chittagong",
        "distance_nm": 780.0,
        "avg_weather_factor": 1.20,
        "shore_power_avail_origin": False,
        "shore_power_avail_dest": False,
        "grid_carbon_intensity_g_kwh": 680.0
    },
    "R-04": {
        "name": "Kochi to Port of Dubai (Jebel Ali)",
        "origin": "Cochin Port",
        "destination": "Jebel Ali Port (UAE)",
        "distance_nm": 1780.0,
        "avg_weather_factor": 1.12,
        "shore_power_avail_origin": True,
        "shore_power_avail_dest": True,
        "grid_carbon_intensity_g_kwh": 620.0
    },
    "R-05": {
        "name": "Kandla (Deendayal) to Salalah",
        "origin": "Deendayal Port (Kandla)",
        "destination": "Port of Salalah (Oman)",
        "distance_nm": 1150.0,
        "avg_weather_factor": 1.10,
        "shore_power_avail_origin": True,
        "shore_power_avail_dest": True,
        "grid_carbon_intensity_g_kwh": 660.0
    }
}

def _resolve_cii_class(vessel_type: str) -> str:
    vt = (vessel_type or "").lower()
    if "container" in vt:
        return "Container"
    if "bulk" in vt:
        return "Bulk"
    if "tanker" in vt:
        return "Tanker"
    return "GeneralCargo"


def calculate_cii_reference(dwt: float, vessel_type: str = "Container", year: Optional[int] = None) -> float:
    """Computes baseline CII_ref = a * (DWT)^(-c) per IMO MEPC.337(76), optionally applying MEPC.338(76) Z% reduction."""
    cls_key = _resolve_cii_class(vessel_type)
    cls_cfg = CII_REFERENCE_DATA.get("vessel_classes", {}).get(cls_key)
    if cls_cfg:
        a, c = float(cls_cfg["a"]), float(cls_cfg["c"])
    elif cls_key == "Container":
        a, c = 1984.0, 0.489
    elif cls_key == "Bulk":
        a, c = 4745.0, 0.622
    elif cls_key == "Tanker":
        a, c = 5247.0, 0.610
    else:
        a, c = 3000.0, 0.550

    cii_ref = float(a * (max(dwt, 1000.0) ** (-c)))
    if year is not None:
        z_pct = float(CII_REFERENCE_DATA.get("z_reduction_factors_pct", {}).get(str(year), 0.0))
        cii_ref *= (1.0 - z_pct / 100.0)
    return cii_ref


def evaluate_cii_rating(attained_cii: float, required_cii: float, vessel_type: str = "Container") -> Dict[str, Any]:
    """Determines IMO CII Grade (A, B, C, D, E) using vessel-class dd vectors from MEPC.339(76)."""
    cls_key = _resolve_cii_class(vessel_type)
    dd = CII_REFERENCE_DATA.get("vessel_classes", {}).get(cls_key, {}).get("dd_vectors", {})
    d1 = float(dd.get("d1", 0.83))
    d2 = float(dd.get("d2", 0.94))
    d3 = float(dd.get("d3", 1.06))
    d4 = float(dd.get("d4", 1.19))

    ratio = attained_cii / max(required_cii, 1e-6)
    if ratio < d1:
        grade = "A"
        desc = "Major Superior Performance (Eco Leader)"
        compliant = True
        color = "#10B981"
    elif ratio < d2:
        grade = "B"
        desc = "Minor Superior Performance"
        compliant = True
        color = "#34D399"
    elif ratio <= d3:
        grade = "C"
        desc = "Moderate / Compliant Performance"
        compliant = True
        color = "#FBBF24"
    elif ratio <= d4:
        grade = "D"
        desc = "Inferior Performance (Warning)"
        compliant = False
        color = "#F97316"
    else:
        grade = "E"
        desc = "Substandard Performance (Critical Action Required)"
        compliant = False
        color = "#EF4444"

    return {
        "grade": grade,
        "ratio": round(ratio, 3),
        "attained_cii": round(attained_cii, 3),
        "required_cii": round(required_cii, 3),
        "description": desc,
        "is_compliant": compliant,
        "color": color
    }

class FuelPredictionRequest(BaseModel):
    vessel_name: Optional[str] = Field(default="CPS Triton", description="Vessel identifier or name")
    vessel_type: Optional[str] = Field(default="Container Ship (Feeder)", description="Vessel category")
    dwt: float = Field(default=22000.0, description="Deadweight tonnage in metric tons", ge=1000.0)
    speed_knots: float = Field(default=15.0, description="Speed Over Ground in knots", ge=1.0, le=35.0)
    distance_nm: float = Field(default=1000.0, description="Voyage distance in nautical miles", ge=1.0)
    fuel_type: str = Field(default="HFO", description="Fuel type: HFO, LNG, Methanol, Ammonia, Hydrogen")
    weather_condition: Optional[str] = Field(default="Moderate", description="Calm, Moderate, or Stormy")
    wave_height_m: Optional[float] = Field(default=2.0, description="Significant wave height in meters", ge=0.0)
    wind_speed_knots: Optional[float] = Field(default=15.0, description="True wind speed in knots", ge=0.0)
    current_speed_knots: Optional[float] = Field(default=0.5, description="Ocean current speed in knots")
    temperature_c: Optional[float] = Field(default=25.0, description="Ambient temperature in Celsius")
    draft_m: Optional[float] = Field(default=8.5, description="Vessel draft in meters", ge=1.0)
    seafloor_depth_m: Optional[float] = Field(default=120.0, description="Bathymetric sea floor depth in meters")

class FuelPredictionResponse(BaseModel):
    predicted_fuel_tons: float
    confidence_interval_tons: List[float]
    total_energy_mj: float
    lifecycle_ghg_emissions_tons: float
    fuel_cost_usd: float
    attained_cii: float
    cii_grade: str
    cii_compliant: bool
    model_version: str

class FleetSolution(BaseModel):
    deployed_vessels: List[Dict[str, Any]]
    total_cost_usd: float
    total_ghg_emissions_tons: float
    total_capacity_tons: float
    demand_satisfied_pct: float
    fleet_cii_rating: str
    shore_power_utilized: bool
    pareto_rank: int

class OptimizationRequest(BaseModel):
    cargo_demand_tons: float = Field(default=75000.0, description="Total cargo demand to transport in tons", ge=1000.0)
    route_id: str = Field(default="R-01", description="Route key (e.g. R-01 for JNPT to Singapore)")
    custom_origin: Optional[str] = Field(default=None, description="Custom origin port name from port map selection")
    custom_destination: Optional[str] = Field(default=None, description="Custom destination port name from port map selection")
    custom_distance_nm: Optional[float] = Field(default=None, ge=50.0, description="Custom great-circle distance in nautical miles")
    custom_weather_factor: Optional[float] = Field(default=None, ge=0.8, le=2.5, description="Live route sea-state weather factor")
    available_vessels: Optional[List[str]] = Field(default=None, description="Subset of vessel IDs to consider")
    allowed_fuels: Optional[List[str]] = Field(default=["HFO", "LNG", "Methanol", "Ammonia", "Hydrogen"])
    enable_shore_power: bool = Field(default=True, description="Allow shore power connection at origin/destination")
    algorithm: str = Field(default="QIEA", description="Optimization algorithm: 'QIEA', 'NSGA2', 'QPSO' or 'HYBRID'")
    pop_size: int = Field(default=30, ge=10, le=100)
    generations: int = Field(default=40, ge=5, le=200)
    rotation_angle: float = Field(default=0.05 * np.pi, description="QIEA rotation gate step angle")
    carbon_tax_per_ton: float = Field(default=0.0, ge=0.0, description="Carbon tax in USD per metric ton CO2-eq")
    alpha_start: float = Field(default=1.0, ge=0.1, le=2.0, description="QPSO initial contraction-expansion coefficient")
    alpha_end: float = Field(default=0.5, ge=0.1, le=2.0, description="QPSO final contraction-expansion coefficient")
    split_ratio: float = Field(default=0.5, ge=0.1, le=0.9, description="Hybrid Phase 1 (QIEA) budget share")
    seed: int = Field(default=42, description="Deterministic RNG seed")

class OptimizationResponse(BaseModel):
    algorithm_used: str
    execution_time_seconds: float
    num_pareto_solutions: int
    pareto_front: List[FleetSolution]
    best_compromise_solution: FleetSolution
    convergence_history: Dict[str, Any]  # numeric series, plus hybrid phase markers
    summary_message: str
