"""
Data Synthesizer & Dataset Preprocessing Engine
"""

import os
import sys
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

from typing import Tuple, Dict
import numpy as np
import pandas as pd
from core.maritime_models import FUEL_PROPERTIES, CANDIDATE_VESSELS, calculate_cii_reference

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
REAL_DATASET_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "datasets", "ship_fuel_efficiency.csv")

def generate_synthetic_voyages(num_samples: int = 5000, random_state: int = 42) -> pd.DataFrame:
    """
    Generates realistic voyage records using Admiralty propulsion physics:
      Power ~ Delta^(2/3) * V^3
      Fuel = k * DWT^0.6 * speed^3 * distance * weather_penalty * draft_factor * fuel_energy_density
    
    Includes 5 alternative fuels: HFO, LNG, Methanol, Ammonia, Hydrogen
    Includes environmental conditions: Wind speed, Wave height, Ocean current, Depth, Temp.
    """
    np.random.seed(random_state)
    
    vessels = CANDIDATE_VESSELS
    fuel_keys = list(FUEL_PROPERTIES.keys())
    weather_states = ["Calm", "Moderate", "Stormy"]
    
    records = []
    
    # Base proportionality constant for maritime fuel calculation (metric tons fuel per nm / knot^3 / DWT^0.6)
    k_base = 2.4e-8
    
    for i in range(num_samples):
        vessel = np.random.choice(vessels)
        vessel_id = vessel["vessel_id"]
        vessel_name = vessel["vessel_name"]
        vessel_type = vessel["vessel_type"]
        dwt = vessel["dwt"]
        
        # Operational parameters
        min_spd = vessel["min_speed"]
        max_spd = vessel["max_speed"]
        # Speeds cluster around design speed with variance
        speed = np.clip(np.random.normal(loc=vessel["design_speed"], scale=2.5), min_spd, max_spd)
        
        # Distance (nm) between 200 and 3500 nm
        distance = np.random.uniform(200.0, 3500.0)
        
        # Fuel selection (constrained by vessel compatibility or weighted choice)
        fuel_type = np.random.choice(fuel_keys, p=[0.35, 0.25, 0.20, 0.12, 0.08])
        fuel_props = FUEL_PROPERTIES[fuel_type]
        energy_factor = fuel_props["energy_density_factor"]
        emission_factor_mj = fuel_props["emission_factor_mj"]
        lhv_mj_kg = fuel_props["lhv_mj_per_kg"]
        
        # Environmental conditions
        weather = np.random.choice(weather_states, p=[0.45, 0.40, 0.15])
        if weather == "Calm":
            wind_speed = np.random.uniform(2.0, 12.0)    # knots
            wave_height = np.random.uniform(0.3, 1.5)   # meters
            weather_penalty = 1.0 + np.random.uniform(0.00, 0.05)
        elif weather == "Moderate":
            wind_speed = np.random.uniform(12.0, 25.0)
            wave_height = np.random.uniform(1.5, 3.2)
            weather_penalty = 1.08 + np.random.uniform(0.02, 0.10)
        else: # Stormy
            wind_speed = np.random.uniform(25.0, 48.0)
            wave_height = np.random.uniform(3.2, 7.5)
            weather_penalty = 1.25 + np.random.uniform(0.08, 0.25)
            
        current_speed = np.random.normal(loc=0.3, scale=0.8) # positive means opposing current
        seafloor_depth = np.random.uniform(25.0, 3000.0)    # meters
        # Shallow water effect (Squat and increased resistance when depth < 4 * draft)
        max_draft = 6.0 + (dwt / 10000.0) * 1.5
        draft = np.random.uniform(0.6 * max_draft, max_draft)
        draft_factor = 0.75 + 0.25 * (draft / max_draft)
        
        shallow_water_penalty = 1.0
        if seafloor_depth < (4.0 * draft):
            shallow_water_penalty += 0.08 * (1.0 - seafloor_depth / (4.0 * draft))
            
        temperature_c = np.random.uniform(8.0, 36.0)
        # Cold air/water slightly increases air/water density and viscosity
        temp_factor = 1.0 + (25.0 - temperature_c) * 0.0015
        
        # Effective propulsion resistance
        effective_speed = max(speed + current_speed * 0.3, 2.0)
        
        # Total fuel consumption (tons) = k * DWT^0.6 * v^3 * distance * penalties * energy_factor
        # Plus engine thermal efficiency variance
        engine_eff = np.random.uniform(88.0, 95.5)
        eff_modifier = 92.0 / engine_eff
        
        base_hfo_fuel_tons = (
            k_base 
            * (dwt ** 0.60) 
            * (effective_speed ** 3.0) 
            * distance 
            * weather_penalty 
            * draft_factor 
            * shallow_water_penalty 
            * temp_factor 
            * eff_modifier
        )
        
        # Adjust for fuel gravimetric consumption:
        # Lower energy density requires proportionally more fuel mass to produce equivalent MJ
        # e.g., HFO LHV is ~40.2 MJ/kg, Methanol is ~19.9 MJ/kg (needs ~2x mass for same energy)
        lhv_ratio = FUEL_PROPERTIES["HFO"]["lhv_mj_per_kg"] / lhv_mj_kg
        actual_fuel_consumed_tons = base_hfo_fuel_tons * lhv_ratio * (1.0 + np.random.normal(0, 0.025))
        actual_fuel_consumed_tons = max(actual_fuel_consumed_tons, 0.5)
        
        # Total energy delivered (MegaJoules)
        total_energy_mj = actual_fuel_consumed_tons * 1000.0 * lhv_mj_kg
        
        # Lifecycle GHG Emissions (metric tons CO2-eq)
        # emission_factor_mj is kg CO2-eq per MJ -> (total_energy_mj * emission_factor_mj) / 1000 tons
        co2_emissions_tons = (total_energy_mj * emission_factor_mj) / 1000.0
        
        # Fuel Cost
        fuel_cost_usd = actual_fuel_consumed_tons * fuel_props["cost_per_ton"]
        
        # CII Calculation (g CO2 / (DWT * nm))
        # co2_emissions_tons * 1e6 g / (DWT * distance)
        attained_cii = (co2_emissions_tons * 1e6) / (dwt * distance)
        required_cii = calculate_cii_reference(dwt, vessel_type)
        
        records.append({
            "voyage_id": f"SYN-{i+1:05d}",
            "vessel_id": vessel_id,
            "vessel_name": vessel_name,
            "vessel_type": vessel_type,
            "dwt": round(dwt, 1),
            "speed_knots": round(speed, 2),
            "distance_nm": round(distance, 1),
            "fuel_type": fuel_type,
            "weather_condition": weather,
            "wave_height_m": round(wave_height, 2),
            "wind_speed_knots": round(wind_speed, 1),
            "current_speed_knots": round(current_speed, 2),
            "temperature_c": round(temperature_c, 1),
            "draft_m": round(draft, 2),
            "seafloor_depth_m": round(seafloor_depth, 1),
            "engine_efficiency": round(engine_eff, 2),
            "total_energy_mj": round(total_energy_mj, 1),
            "fuel_consumption_tons": round(actual_fuel_consumed_tons, 3),
            "co2_emissions_tons": round(co2_emissions_tons, 3),
            "fuel_cost_usd": round(fuel_cost_usd, 2),
            "attained_cii": round(attained_cii, 3),
            "required_cii": round(required_cii, 3),
            "source": "synthetic_physics"
        })
        
    df_synthetic = pd.DataFrame(records)
    return df_synthetic

def load_and_preprocess_real_dataset() -> pd.DataFrame:
    """
    Loads `ship_fuel_efficiency.csv` and standardizes schema to align with feature pipeline.
    """
    if not os.path.exists(REAL_DATASET_PATH):
        return pd.DataFrame()
    
    df_real = pd.read_csv(REAL_DATASET_PATH)
    
    # Map vessel names / types to realistic DWTs
    dwt_type_map = {
        "Oil Service Boat": 12000.0,
        "Fishing Trawler": 8000.0,
        "Surfer Boat": 4000.0,
        "Tanker Ship": 45000.0
    }
    
    records = []
    for idx, row in df_real.iterrows():
        stype = row.get("ship_type", "Oil Service Boat")
        dwt = dwt_type_map.get(stype, 15000.0)
        fuel_t = row.get("fuel_type", "HFO")
        if fuel_t not in FUEL_PROPERTIES:
            fuel_t = "HFO"
            
        dist = float(row.get("distance", 100.0))
        # Real dataset fuel is in kg or liters per trip -> convert to tons
        raw_fuel = float(row.get("fuel_consumption", 2000.0))
        # If in kg/liters:
        fuel_tons = raw_fuel / 1000.0 if raw_fuel > 200.0 else raw_fuel
        
        weather = str(row.get("weather_conditions", "Moderate"))
        engine_eff = float(row.get("engine_efficiency", 88.0))
        
        # Synthesize realistic environmental features mapped to weather
        if weather == "Calm":
            wind = 8.0
            wave = 0.8
        elif weather == "Moderate":
            wind = 18.0
            wave = 2.2
        else:
            wind = 32.0
            wave = 4.5
            
        speed = 14.0 + np.random.normal(0, 1.5)
        speed = np.clip(speed, 8.0, 20.0)
        
        lhv = FUEL_PROPERTIES[fuel_t]["lhv_mj_per_kg"]
        energy_mj = fuel_tons * 1000.0 * lhv
        co2_tons = float(row.get("CO2_emissions", 5000.0)) / 1000.0
        
        attained_cii = (co2_tons * 1e6) / (dwt * dist)
        req_cii = calculate_cii_reference(dwt, stype)
        
        records.append({
            "voyage_id": f"REAL-{idx+1:05d}",
            "vessel_id": row.get("ship_id", f"NG{idx:03d}"),
            "vessel_name": f"{stype} {row.get('ship_id', '')}",
            "vessel_type": stype,
            "dwt": dwt,
            "speed_knots": round(speed, 2),
            "distance_nm": round(dist, 1),
            "fuel_type": fuel_t,
            "weather_condition": weather,
            "wave_height_m": wave,
            "wind_speed_knots": wind,
            "current_speed_knots": 0.2,
            "temperature_c": 26.0,
            "draft_m": round(4.5 + dwt / 20000.0, 2),
            "seafloor_depth_m": 150.0,
            "engine_efficiency": engine_eff,
            "total_energy_mj": round(energy_mj, 1),
            "fuel_consumption_tons": round(fuel_tons, 3),
            "co2_emissions_tons": round(co2_tons, 3),
            "fuel_cost_usd": round(fuel_tons * FUEL_PROPERTIES[fuel_t]["cost_per_ton"], 2),
            "attained_cii": round(attained_cii, 3),
            "required_cii": round(req_cii, 3),
            "source": "nigerian_waterways_real"
        })
        
    return pd.DataFrame(records)

def create_and_save_full_dataset(random_state: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Builds the combined dataset:
      - 5,000 synthetic physics-based voyages
      - 1,440 real voyage records
    Saves outputs to data/ directory.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    
    df_synthetic = generate_synthetic_voyages(num_samples=5000, random_state=random_state)
    df_real = load_and_preprocess_real_dataset()
    
    combined_df = pd.concat([df_synthetic, df_real], ignore_index=True)
    
    synth_path = os.path.join(DATA_DIR, "synthetic_voyages.csv")
    comb_path = os.path.join(DATA_DIR, "combined_dataset.csv")
    
    try:
        df_synthetic.to_csv(synth_path, index=False)
        combined_df.to_csv(comb_path, index=False)
        print(f"[DataSynthesizer] Generated {len(df_synthetic)} synthetic records -> {synth_path}")
        print(f"[DataSynthesizer] Combined total {len(combined_df)} records -> {comb_path}")
    except PermissionError:
        print(f"[DataSynthesizer] Notice: CSV files are open in another application. Dataset generated in-memory successfully.")
    
    return df_synthetic, df_real, combined_df

if __name__ == "__main__":
    create_and_save_full_dataset()
