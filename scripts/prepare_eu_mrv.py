"""
Phase 2: EU MRV Ingestion, Cleaning & CatBoost Real-World Validation.
Reads the latest EU MRV Excel report (datasets/EU-MRV/2025-*.xlsx),
normalizes cargo vessel metrics (Container, Bulk, Tanker, General Cargo),
saves datasets/eu_mrv_cleaned.csv, and benchmarks the CatBoost FuelPredictor
against real-world EU MRV fuel consumption, saving models/eu_mrv_validation.json.
"""

import glob
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, mean_squared_error, r2_score

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.fuel_predictor import get_fuel_predictor
from core.maritime_models import calculate_cii_reference, evaluate_cii_rating

EU_MRV_DIR = os.path.join(ROOT, "datasets", "EU-MRV")
OUT_CSV = os.path.join(ROOT, "datasets", "eu_mrv_cleaned.csv")
OUT_VAL_JSON = os.path.join(ROOT, "models", "eu_mrv_validation.json")

SHIP_TYPE_MAP = {
    "Container ship": "Container Ship (Post-Panamax)",
    "Bulk carrier": "Bulk Carrier (Handymax)",
    "Oil tanker": "Chemical / Oil Tanker",
    "Chemical tanker": "Chemical / Oil Tanker",
    "General cargo ship": "Container Ship (Feeder)",
}

DEFAULT_DWT_BY_TYPE = {
    "Container ship": 55000.0,
    "Bulk carrier": 52000.0,
    "Oil tanker": 75000.0,
    "Chemical tanker": 28000.0,
    "General cargo ship": 12000.0,
}


def find_latest_mrv_excel() -> str:
    files = sorted(glob.glob(os.path.join(EU_MRV_DIR, "*.xlsx")))
    if not files:
        raise FileNotFoundError(f"No EU MRV .xlsx files found in {EU_MRV_DIR}")
    return files[-1]


def prepare_eu_mrv(excel_path: str) -> pd.DataFrame:
    df = pd.read_excel(excel_path, sheet_name=0, header=2)

    col_fuel = "Total fuel consumption [m tonnes]"
    col_time = "Time spent at sea [hours]"
    col_fpd = "Fuel consumption per distance [kg / n mile]"
    col_tw_dwt = "Fuel consumption per transport work (dwt) [g / dwt carried · n miles]"
    col_tw_mass = "Fuel consumption per transport work (mass) [g / m tonnes · n miles]"
    col_co2 = "CO2 emissions to be reported under Directive 2003/87/EC [m tonnes]"

    df = df[df["Ship type"].isin(SHIP_TYPE_MAP.keys())].copy()
    for c in [col_fuel, col_time, col_fpd, col_tw_dwt, col_tw_mass, col_co2]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.dropna(subset=[col_fuel, col_time, col_fpd])
    df = df[(df[col_fuel] > 50.0) & (df[col_time] > 100.0) & (df[col_fpd] > 5.0)]

    df["distance_nm"] = (df[col_fuel] * 1000.0) / df[col_fpd]
    df["speed_knots"] = df["distance_nm"] / df[col_time]
    df = df[(df["speed_knots"] >= 6.0) & (df["speed_knots"] <= 24.0) & (df["distance_nm"] >= 500.0)]

    # Estimate DWT from reported transport-work intensity where available, else Admiralty inversion
    dwt_vals = []
    dwt_sources = []
    for _, row in df.iterrows():
        fpd = float(row[col_fpd])
        tw_dwt = row.get(col_tw_dwt)
        tw_mass = row.get(col_tw_mass)
        if pd.notna(tw_dwt) and tw_dwt > 0.1:
            dwt_est = (fpd * 1000.0) / float(tw_dwt)
            src = "reported_dwt_work"
        elif pd.notna(tw_mass) and tw_mass > 0.1:
            # Cargo mass carried is typically ~65% of DWT
            dwt_est = ((fpd * 1000.0) / float(tw_mass)) / 0.65
            src = "reported_mass_work"
        else:
            # Admiralty inversion: fuel_per_nm_t = 2.4e-8 * DWT^0.6 * v^3 * 1.08
            spd = max(float(row["speed_knots"]), 6.0)
            fuel_per_nm_t = fpd / 1000.0
            dwt_est = (fuel_per_nm_t / (2.4e-8 * (spd ** 3.0) * 1.08)) ** (1.0 / 0.6)
            src = "admiralty_inferred"
        dwt_est = float(np.clip(dwt_est, 2000.0, 320000.0))
        dwt_vals.append(round(dwt_est, 1))
        dwt_sources.append(src)

    co2_series = df[col_co2].fillna(df[col_fuel] * 3.114)
    co2_series = np.where(co2_series > 0, co2_series, df[col_fuel] * 3.114)

    cleaned = pd.DataFrame({
        "imo_number": df["IMO Number"].astype(str),
        "ship_name": df["Name"].astype(str),
        "eu_mrv_ship_type": df["Ship type"].astype(str),
        "vessel_type": df["Ship type"].map(SHIP_TYPE_MAP),
        "reporting_year": pd.to_numeric(df["Reporting Period"], errors="coerce").fillna(2025).astype(int),
        "dwt": dwt_vals,
        "dwt_source": dwt_sources,
        "distance_nm": df["distance_nm"].round(1),
        "time_at_sea_hours": df[col_time].round(1),
        "speed_knots": df["speed_knots"].round(2),
        "total_fuel_tons": df[col_fuel].round(2),
        "fuel_per_1000nm_tons": df[col_fpd].round(2),  # kg/nm == metric tons per 1,000 nm
        "co2_tons": np.round(co2_series, 2),
        "fuel_type": "HFO",
        "weather_condition": "Moderate",
    })

    # Compute IMO CII grade per vessel
    attained_list = []
    required_list = []
    grades = []
    for _, r in cleaned.iterrows():
        att = (float(r["co2_tons"]) * 1e6) / (max(float(r["dwt"]), 100.0) * max(float(r["distance_nm"]), 10.0))
        req_cii = calculate_cii_reference(float(r["dwt"]), str(r["vessel_type"]), year=int(r["reporting_year"]))
        info = evaluate_cii_rating(att, req_cii, vessel_type=str(r["vessel_type"]))
        attained_list.append(round(att, 3))
        required_list.append(round(req_cii, 3))
        grades.append(info["grade"])

    cleaned["attained_cii"] = attained_list
    cleaned["required_cii"] = required_list
    cleaned["cii_grade"] = grades

    cleaned.to_csv(OUT_CSV, index=False)
    return cleaned


def build_eu_mrv_training_df(mrv_train: pd.DataFrame, seed: int = 42, repeats: int = 3) -> pd.DataFrame:
    """Expands EU-MRV per-1000nm vessel records into voyage-level training rows across distances and fuels."""
    from core.maritime_models import FUEL_PROPERTIES

    rng = np.random.default_rng(seed)
    base = pd.concat([mrv_train] * repeats, ignore_index=True)
    n = len(base)
    distances = rng.uniform(400.0, 3500.0, size=n)
    fuels = rng.choice(list(FUEL_PROPERTIES.keys()), size=n, p=[0.45, 0.25, 0.15, 0.10, 0.05])
    weathers = rng.choice(["Calm", "Moderate", "Stormy"], size=n, p=[0.25, 0.55, 0.20])
    weather_mult = np.where(weathers == "Calm", 0.94, np.where(weathers == "Stormy", 1.16, 1.00))
    wave_h = np.where(weathers == "Calm", 0.6, np.where(weathers == "Stormy", 4.2, 1.8))
    wind_k = np.where(weathers == "Calm", 7.0, np.where(weathers == "Stormy", 28.0, 14.0))

    hfo_lhv = FUEL_PROPERTIES["HFO"]["lhv_mj_per_kg"]
    lhv_scale = np.array([hfo_lhv / FUEL_PROPERTIES[f]["lhv_mj_per_kg"] for f in fuels])
    fuel_tons = base["fuel_per_1000nm_tons"].to_numpy() * (distances / 1000.0) * lhv_scale * weather_mult

    return pd.DataFrame({
        "dwt": base["dwt"].to_numpy(),
        "speed_knots": base["speed_knots"].to_numpy(),
        "distance_nm": np.round(distances, 1),
        "wave_height_m": wave_h,
        "wind_speed_knots": wind_k,
        "current_speed_knots": 0.3,
        "temperature_c": 24.0,
        "draft_m": np.round(5.0 + base["dwt"].to_numpy() / 20000.0, 2),
        "seafloor_depth_m": 150.0,
        "engine_efficiency": 91.5,
        "vessel_type": base["vessel_type"].to_numpy(),
        "fuel_type": fuels,
        "weather_condition": weathers,
        "fuel_consumption_tons": np.round(np.maximum(fuel_tons, 0.5), 3),
    })


def _eval_on_mrv_split(predictor, eval_df: pd.DataFrame) -> tuple[dict, dict]:
    eval_input = pd.DataFrame({
        "dwt": eval_df["dwt"],
        "speed_knots": eval_df["speed_knots"],
        "distance_nm": 1000.0,
        "vessel_type": eval_df["vessel_type"],
        "fuel_type": "HFO",
        "weather_condition": "Moderate",
        "fuel_consumption_tons": eval_df["fuel_per_1000nm_tons"],
    })
    pred_df, metrics = predictor.evaluate_batch(eval_input)
    by_type = {}
    for stype, grp in eval_df.groupby("eu_mrv_ship_type"):
        idx = grp.index
        y_t = eval_input.loc[idx, "fuel_consumption_tons"]
        y_p = pred_df.loc[idx, "predicted_fuel_tons"]
        by_type[stype] = {
            "count": int(len(grp)),
            "mean_actual_tons_per_1000nm": round(float(y_t.mean()), 2),
            "mean_pred_tons_per_1000nm": round(float(y_p.mean()), 2),
            "mae_tons_per_1000nm": round(float(mean_absolute_error(y_t, y_p)), 2),
            "mape_pct": round(float(mean_absolute_percentage_error(y_t, y_p)) * 100.0, 2),
        }
    return metrics, by_type


def benchmark_and_calibrate(cleaned: pd.DataFrame) -> dict:
    from sklearn.model_selection import train_test_split

    predictor = get_fuel_predictor()
    mrv_train, mrv_test = train_test_split(cleaned, test_size=0.20, random_state=42, stratify=cleaned["eu_mrv_ship_type"])

    baseline_metrics, _ = _eval_on_mrv_split(predictor, mrv_test)

    # Retrain on EU-MRV-calibrated voyage dataset
    train_df = build_eu_mrv_training_df(mrv_train, seed=42)
    train_meta = predictor.train(df=train_df, random_state=42)
    calibrated_metrics, by_type = _eval_on_mrv_split(predictor, mrv_test)

    summary = {
        "source_file": os.path.basename(find_latest_mrv_excel()),
        "total_cleaned_vessels": int(len(cleaned)),
        "evaluated_sample_size": int(len(mrv_test)),
        "evaluation_unit": "metric tons per 1,000 nm voyage equivalent (held-out 20% EU-MRV test split)",
        "baseline_before_eu_mrv": baseline_metrics,
        "metrics": calibrated_metrics,
        "model_train_test_r2": train_meta.get("test_r2"),
        "cii_grade_distribution": cleaned["cii_grade"].value_counts().to_dict(),
        "by_ship_type": by_type,
    }
    os.makedirs(os.path.dirname(OUT_VAL_JSON), exist_ok=True)
    with open(OUT_VAL_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


if __name__ == "__main__":
    if os.path.isfile(OUT_CSV):
        print(f"Loading cached cleaned EU-MRV dataset from {OUT_CSV}...")
        cleaned_df = pd.read_csv(OUT_CSV)
    else:
        excel_file = find_latest_mrv_excel()
        print(f"Processing {excel_file}...")
        cleaned_df = prepare_eu_mrv(excel_file)
        print(f"Saved {len(cleaned_df)} cleaned EU-MRV vessels to {OUT_CSV}")
    val_summary = benchmark_and_calibrate(cleaned_df)
    print("EU-MRV Validation Summary (Before vs After Calibration):")
    print(json.dumps(val_summary, indent=2))
