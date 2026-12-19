"""
Carbon Economics & Green-Fuel Crossover Analysis.
Centralizes fuel price, energy density, and CO2 emission factors (well-to-wake vs tank-to-wake)
from core.maritime_models.FUEL_PROPERTIES, and computes carbon-tax crossover points.
"""

from typing import Any, Dict, List, Optional

from core.maritime_models import (
    FUEL_BENCHMARKS_DATA,
    FUEL_PROPERTIES,
    _load_json_data,
)

CARBON_PRICING_DATA = _load_json_data("carbon_pricing_benchmarks.json")
CARBON_PRICING_PRESETS: List[Dict[str, Any]] = CARBON_PRICING_DATA.get("presets", [])
EU_ETS_PHASE_IN: Dict[str, float] = CARBON_PRICING_DATA.get(
    "eu_ets_maritime_phase_in", {"2024": 0.40, "2025": 0.70, "2026": 1.00}
)

_BENCH_FUELS = FUEL_BENCHMARKS_DATA.get("fuels", {})

# Emission accounting scope for each fuel in FUEL_PROPERTIES + FuelEU / Ship & Bunker benchmarks:
# - Well-to-Wake (WtW): wtw_kg_co2_per_mj (kg CO2-eq / MJ) * lhv_mj_per_kg (MJ / kg)
# - Tank-to-Wake (TtW): ttw_t_co2_per_ton (t CO2 / t fuel, IMO MEPC)
FUEL_ECONOMICS_CONFIG: Dict[str, Dict[str, Any]] = {
    k: {
        "name": v["name"],
        "price_per_ton_usd": _BENCH_FUELS.get(k, {}).get("price_usd_per_ton", {}).get("base", v["cost_per_ton"]),
        "price_band_usd": _BENCH_FUELS.get(k, {}).get(
            "price_usd_per_ton",
            {"low": v["cost_per_ton"], "base": v["cost_per_ton"], "high": v["cost_per_ton"]},
        ),
        "lhv_mj_per_kg": _BENCH_FUELS.get(k, {}).get("lhv_mj_per_kg", v["lhv_mj_per_kg"]),
        "wtw_kg_co2_per_mj": _BENCH_FUELS.get(k, {}).get("wtw_kg_co2e_per_mj", v["emission_factor_mj"]),
        "wtt_g_co2e_per_mj": _BENCH_FUELS.get(k, {}).get("wtt_g_co2e_per_mj", 0.0),
        "ttw_g_co2e_per_mj": _BENCH_FUELS.get(k, {}).get("ttw_g_co2e_per_mj", 0.0),
        "ttw_t_co2_per_ton": _BENCH_FUELS.get(k, {}).get("ttw_t_co2_per_ton", v["emission_factor_ton"]),
        "emission_scope": "Well-to-Wake (WtW)",
    }
    for k, v in FUEL_PROPERTIES.items()
}


def total_cost(
    fuel_cost: float,
    other_costs: float,
    co2_tonnes: float,
    carbon_tax_per_ton: float = 0.0,
) -> float:
    """Computes total voyage cost including carbon tax: fuel_cost + other_costs + tax * CO2."""
    carbon_cost = max(0.0, float(carbon_tax_per_ton)) * max(0.0, float(co2_tonnes))
    return round(float(fuel_cost) + float(other_costs) + carbon_cost, 2)


def apply_carbon_tax_to_decoded(decoded: Dict[str, Any], carbon_tax_per_ton: float) -> Dict[str, Any]:
    """Adds carbon_cost = tax * CO2_emitted_tonnes to a decoded fleet solution when tax > 0."""
    if carbon_tax_per_ton <= 0.0 or decoded.get("num_active_vessels", 0) == 0:
        return decoded
    co2 = float(decoded["total_ghg_emissions_tons"])
    carbon_cost = carbon_tax_per_ton * co2
    decoded["carbon_cost_usd"] = round(carbon_cost, 2)
    decoded["total_cost_usd"] = round(float(decoded["total_cost_usd"]) + carbon_cost, 2)
    return decoded


def crossover_tax(
    cost_green: float,
    co2_green: float,
    cost_conv: float,
    co2_conv: float,
) -> Optional[float]:
    """
    Computes carbon tax ($/t CO2) where green fuel total cost equals conventional fuel:
      tax* = (Cost_green - Cost_conv) / (CO2_conv - CO2_green)
    Returns None if no valid positive crossover exists (already cheaper at $0 or emissions not lower).
    """
    co2_diff = co2_conv - co2_green
    if co2_diff <= 1e-6:
        return None
    if cost_green <= cost_conv:
        return 0.0
    return round((cost_green - cost_conv) / co2_diff, 2)


def compute_voyage_fuel_economics(
    distance_nm: float,
    dwt: float = 45000.0,
    speed_knots: float = 14.0,
    weather_factor: float = 1.08,
    carbon_tax_per_ton: float = 0.0,
    price_scenario: str = "base",
) -> List[Dict[str, Any]]:
    """
    Computes energy-equivalent fuel mass, emissions (WtW), base cost, cost at current tax,
    and break-even crossover tax vs HFO for a voyage of given distance_nm.
    """
    k_base = 2.4e-8
    hfo_lhv = FUEL_ECONOMICS_CONFIG["HFO"]["lhv_mj_per_kg"]
    base_hfo_tons = k_base * (dwt ** 0.6) * (speed_knots ** 3.0) * float(distance_nm) * weather_factor

    rows: List[Dict[str, Any]] = []
    conv_base_cost = None
    conv_co2 = None
    scen_key = price_scenario if price_scenario in ("low", "base", "high") else "base"

    # First pass for HFO baseline
    for fuel_key in ["HFO", "LNG", "Methanol", "Ammonia", "Hydrogen"]:
        cfg = FUEL_ECONOMICS_CONFIG[fuel_key]
        unit_price = cfg.get("price_band_usd", {}).get(scen_key, cfg["price_per_ton_usd"])
        fuel_tons = base_hfo_tons * (hfo_lhv / cfg["lhv_mj_per_kg"])
        energy_mj = fuel_tons * 1000.0 * cfg["lhv_mj_per_kg"]
        co2_tons = (energy_mj * cfg["wtw_kg_co2_per_mj"]) / 1000.0
        base_cost = fuel_tons * unit_price
        cur_total = total_cost(base_cost, 0.0, co2_tons, carbon_tax_per_ton)

        if fuel_key == "HFO":
            conv_base_cost = base_cost
            conv_co2 = co2_tons

        rows.append({
            "fuel": fuel_key,
            "name": cfg["name"],
            "fuel_tons": round(fuel_tons, 1),
            "base_cost_usd": round(base_cost, 2),
            "cost_at_tax_usd": cur_total,
            "co2_tons": round(co2_tons, 2),
            "crossover_tax_usd_per_t": None,
        })

    for r in rows:
        if r["fuel"] != "HFO" and conv_base_cost is not None and conv_co2 is not None:
            r["crossover_tax_usd_per_t"] = crossover_tax(
                r["base_cost_usd"], r["co2_tons"], conv_base_cost, conv_co2
            )

    return rows


def build_crossover_chart(
    distance_nm: float,
    carbon_tax_per_ton: float = 0.0,
    dwt: float = 45000.0,
    speed_knots: float = 14.0,
):
    """Builds Plotly chart of total voyage cost vs carbon tax ($/t CO2) with crossover markers."""
    import plotly.graph_objects as go
    rows = compute_voyage_fuel_economics(
        distance_nm=distance_nm,
        dwt=dwt,
        speed_knots=speed_knots,
        carbon_tax_per_ton=carbon_tax_per_ton,
    )
    valid_crossovers = [r["crossover_tax_usd_per_t"] for r in rows if r["crossover_tax_usd_per_t"] and r["crossover_tax_usd_per_t"] > 0]
    max_x = max([300.0, carbon_tax_per_ton * 1.25] + ([min(max(valid_crossovers) * 1.15, 1200.0)] if valid_crossovers else []))
    tax_grid = [round(i * max_x / 40.0, 1) for i in range(41)]

    colors = {
        "HFO": "#ef4444",
        "LNG": "#f59e0b",
        "Methanol": "#10b981",
        "Ammonia": "#0ea5e9",
        "Hydrogen": "#a855f7",
    }

    fig = go.Figure()
    for r in rows:
        y_vals = [total_cost(r["base_cost_usd"], 0.0, r["co2_tons"], t) for t in tax_grid]
        fig.add_trace(go.Scatter(
            x=tax_grid,
            y=y_vals,
            mode="lines",
            name=r["fuel"],
            line=dict(color=colors.get(r["fuel"], "#94a3b8"), width=2.5),
            hovertemplate=f"{r['fuel']}<br>Tax: $%{{x:,.0f}}/t<br>Cost: $%{{y:,.0f}}<extra></extra>",
        ))

        ct = r["crossover_tax_usd_per_t"]
        if ct is not None and 0 < ct <= max_x:
            fig.add_vline(
                x=ct,
                line_dash="dot",
                line_color=colors.get(r["fuel"], "#94a3b8"),
                annotation_text=f"{r['fuel']} breaks even at ${ct:,.0f}/t",
                annotation_position="top right",
                annotation_font_size=10,
            )

    fig.add_vline(
        x=carbon_tax_per_ton,
        line_dash="solid",
        line_color="#ffffff",
        line_width=2,
        annotation_text=f"Current: ${carbon_tax_per_ton:,.0f}/t",
        annotation_position="bottom right",
    )

    fig.update_layout(
        title=f"Green-Fuel Carbon Tax Crossover ({distance_nm:,.0f} nm voyage, {speed_knots:.0f} kts)",
        xaxis_title="Carbon Tax ($ / t CO2-eq)",
        yaxis_title="Total Voyage Fuel + Carbon Cost ($)",
        template="plotly_dark",
        height=400,
        margin=dict(l=40, r=20, t=50, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig
