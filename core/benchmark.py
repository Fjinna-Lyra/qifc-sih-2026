"""
Adversarial Benchmarking Engine (QIEA vs NSGA-II vs QPSO vs Hybrid QIEA-QPSO).
Supports multi-run statistical evaluation (best / mean / std / runtime) under identical
evaluation budgets and deterministic seeds.
"""

import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import numpy as np

from core.hybrid_optimizer import HybridQIEAQPSOOptimizer
from core.maritime_models import OptimizationRequest
from core.nsga2_optimizer import NSGA2FleetOptimizer
from core.qiea_optimizer import QuantumFleetOptimizer
from core.qpso_optimizer import QPSOFleetOptimizer


def calculate_spacing_metric(solutions: List[Any]) -> float:
    """Computes Schott's Spacing Metric (S) for Pareto front uniformity (lower is better)."""
    if len(solutions) < 2:
        return 0.0

    pts = np.array([[s.total_cost_usd, s.total_ghg_emissions_tons] for s in solutions])
    c_span = max(np.max(pts[:, 0]) - np.min(pts[:, 0]), 1.0)
    e_span = max(np.max(pts[:, 1]) - np.min(pts[:, 1]), 1.0)
    norm_pts = np.column_stack([
        (pts[:, 0] - np.min(pts[:, 0])) / c_span,
        (pts[:, 1] - np.min(pts[:, 1])) / e_span,
    ])

    n = len(norm_pts)
    min_dists = [
        min(np.linalg.norm(norm_pts[i] - norm_pts[j]) for j in range(n) if i != j)
        for i in range(n)
    ]
    d_bar = np.mean(min_dists)
    spacing = np.sqrt(np.sum((np.array(min_dists) - d_bar) ** 2) / (n - 1))
    return round(float(spacing), 4)


def calculate_hypervolume(solutions: List[Any], ref_point: Tuple[float, float] = (1e6, 500.0)) -> float:
    """Calculates 2D Hypervolume indicator enclosed between the Pareto front and ref_point."""
    if not solutions:
        return 0.0
    pts = sorted([[s.total_cost_usd, s.total_ghg_emissions_tons] for s in solutions], key=lambda p: p[0])

    hv = 0.0
    ref_c, ref_e = ref_point
    valid_pts = [p for p in pts if p[0] <= ref_c and p[1] <= ref_e]
    if not valid_pts:
        return 0.0

    for i, (c_i, e_i) in enumerate(valid_pts):
        c_next = valid_pts[i + 1][0] if i + 1 < len(valid_pts) else ref_c
        hv += max(0.0, c_next - c_i) * max(0.0, ref_e - e_i)
    return round(float(hv), 2)

def _build_verdict(speedup_pct: float, cost_adv: float, emis_adv: float, s_qiea: float, s_nsga2: float) -> str:
    """Plain-language verdict written from this run's numbers (positive advantage = QIEA better)."""
    wins, losses, ties = [], [], []
    (wins if speedup_pct > 0 else losses).append(f"{'faster' if speedup_pct > 0 else 'slower'} by {abs(speedup_pct):.1f}%")
    if abs(cost_adv) >= 1:
        (wins if cost_adv > 0 else losses).append(f"min cost {'lower' if cost_adv > 0 else 'higher'} by ${abs(cost_adv):,.0f}")
    else:
        ties.append("cheapest plan")
    if abs(emis_adv) >= 0.01:
        (wins if emis_adv > 0 else losses).append(f"min emissions {'lower' if emis_adv > 0 else 'higher'} by {abs(emis_adv):,.2f} t")
    else:
        ties.append("cleanest plan")
    if abs(s_qiea - s_nsga2) > 1e-9:  # an exact tie is neither a win nor a loss
        (wins if s_qiea < s_nsga2 else losses).append("more evenly spread front" if s_qiea < s_nsga2 else "less evenly spread front")
    else:
        ties.append("spread")
    if wins and losses:
        head = "Mixed result in this run"
    elif ties:
        head = f"{'QIEA' if wins else 'NSGA-II'} ahead of {'NSGA-II' if wins else 'QIEA'} in this run"
    else:
        head = "QIEA led NSGA-II on every metric in this run" if wins else "NSGA-II led QIEA on every metric in this run"
    parts = []
    if wins:
        parts.append("QIEA " + ", ".join(wins))
    if losses:
        parts.append("QIEA " + ", ".join(losses))
    if ties:
        parts.append("tied on " + (", ".join(ties[:-1]) + " and " + ties[-1] if len(ties) > 1 else ties[0]))
    return f"{head}: " + "; ".join(parts) + ". Results vary with seed, scenario and generation budget."

def _run_engine_n_times(
    engine_key: str,
    label: str,
    cargo_demand: float,
    route_id: str,
    generations: int,
    pop_size: int,
    carbon_tax_per_ton: float,
    split_ratio: float,
    n_runs: int,
    base_seed: int,
    step_offset: int,
    total_steps: int,
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
    custom_origin: Optional[str] = None,
    custom_destination: Optional[str] = None,
    custom_distance_nm: Optional[float] = None,
    custom_weather_factor: Optional[float] = None,
) -> Dict[str, Any]:
    """Executes one engine for n_runs with deterministic seeds and aggregates stats."""
    costs: List[float] = []
    emissions: List[float] = []
    runtimes: List[float] = []
    spacings: List[float] = []
    last_res = None

    for r in range(n_runs):
        seed = base_seed + r
        req = OptimizationRequest(
            cargo_demand_tons=cargo_demand,
            route_id=route_id,
            custom_origin=custom_origin,
            custom_destination=custom_destination,
            custom_distance_nm=custom_distance_nm,
            custom_weather_factor=custom_weather_factor,
            pop_size=pop_size,
            generations=generations,
            algorithm=engine_key,
            carbon_tax_per_ton=carbon_tax_per_ton,
            split_ratio=split_ratio,
            seed=seed,
        )

        if engine_key == "QIEA":
            np.random.seed(seed)
            opt = QuantumFleetOptimizer(pop_size=pop_size, generations=generations, random_state=seed)
        elif engine_key == "NSGA2":
            np.random.seed(seed)
            opt = NSGA2FleetOptimizer(pop_size=pop_size, generations=generations, random_state=seed)
        elif engine_key == "QPSO":
            opt = QPSOFleetOptimizer(pop_size=pop_size, generations=generations, random_state=seed)
        else:
            opt = HybridQIEAQPSOOptimizer(pop_size=pop_size, generations=generations, random_state=seed)

        t0 = time.perf_counter()
        res = opt.optimize(req)
        dt = time.perf_counter() - t0

        last_res = res
        runtimes.append(dt)
        best_c = min(s.total_cost_usd for s in res.pareto_front) if res.pareto_front else 0.0
        best_e = min(s.total_ghg_emissions_tons for s in res.pareto_front) if res.pareto_front else 0.0
        costs.append(best_c)
        emissions.append(best_e)
        spacings.append(calculate_spacing_metric(res.pareto_front))

        if progress_cb:
            progress_cb(step_offset + r + 1, total_steps, f"{label} (run {r + 1}/{n_runs})")

    return {
        "label": label,
        "runtime_seconds": round(float(np.mean(runtimes)), 4),
        "runtime_std_seconds": round(float(np.std(runtimes)), 4),
        "num_pareto_solutions": last_res.num_pareto_solutions if last_res else 0,
        "min_cost_usd": round(float(np.min(costs)), 2),
        "mean_cost_usd": round(float(np.mean(costs)), 2),
        "std_cost_usd": round(float(np.std(costs)), 2),
        "min_emissions_tons": round(float(np.min(emissions)), 2),
        "mean_emissions_tons": round(float(np.mean(emissions)), 2),
        "std_emissions_tons": round(float(np.std(emissions)), 2),
        "spacing_metric": round(float(np.mean(spacings)), 4),
        "convergence_history": last_res.convergence_history if last_res else {},
        "pareto_solutions": [s.model_dump() for s in last_res.pareto_front] if last_res else [],
    }


def run_benchmark_suite(
    cargo_demand: float = 65000.0,
    route_id: str = "R-01",
    generations: int = 40,
    pop_size: int = 35,
    n_runs: int = 1,
    carbon_tax_per_ton: float = 0.0,
    split_ratio: float = 0.5,
    base_seed: int = 42,
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
    custom_origin: Optional[str] = None,
    custom_destination: Optional[str] = None,
    custom_distance_nm: Optional[float] = None,
    custom_weather_factor: Optional[float] = None,
) -> Dict[str, Any]:
    """Executes head-to-head comparison across QIEA, NSGA-II, QPSO, and Hybrid QIEA-QPSO."""
    engines = [
        ("QIEA", "QIEA", "qiea"),
        ("NSGA2", "NSGA-II", "nsga2"),
        ("QPSO", "QPSO", "qpso"),
        ("HYBRID", "Hybrid QIEA-QPSO", "hybrid"),
    ]
    total_steps = len(engines) * n_runs
    results: Dict[str, Any] = {}

    for idx, (e_key, label, out_key) in enumerate(engines):
        results[out_key] = _run_engine_n_times(
            engine_key=e_key,
            label=label,
            cargo_demand=cargo_demand,
            route_id=route_id,
            generations=generations,
            pop_size=pop_size,
            carbon_tax_per_ton=carbon_tax_per_ton,
            split_ratio=split_ratio,
            n_runs=n_runs,
            base_seed=base_seed,
            step_offset=idx * n_runs,
            total_steps=total_steps,
            progress_cb=progress_cb,
            custom_origin=custom_origin,
            custom_destination=custom_destination,
            custom_distance_nm=custom_distance_nm,
            custom_weather_factor=custom_weather_factor,
        )

    q_data = results["qiea"]
    n_data = results["nsga2"]
    speedup_pct = round(((n_data["runtime_seconds"] - q_data["runtime_seconds"]) / max(n_data["runtime_seconds"], 1e-4)) * 100.0, 1)

    return {
        "scenario": {
            "cargo_demand_tons": cargo_demand,
            "route_id": route_id,
            "generations": generations,
            "population_size": pop_size,
            "n_runs": n_runs,
            "carbon_tax_per_ton": carbon_tax_per_ton,
        },
        **results,
        "comparison": {
            "qiea_speedup_pct": speedup_pct,
            "qiea_cost_advantage_usd": round(n_data["min_cost_usd"] - q_data["min_cost_usd"], 2),
            "qiea_emissions_advantage_tons": round(n_data["min_emissions_tons"] - q_data["min_emissions_tons"], 2),
            "diversity_advantage": "QIEA" if q_data["spacing_metric"] < n_data["spacing_metric"] else "NSGA-II",
            "verdict": _build_verdict(
                speedup_pct,
                n_data["min_cost_usd"] - q_data["min_cost_usd"],
                n_data["min_emissions_tons"] - q_data["min_emissions_tons"],
                q_data["spacing_metric"],
                n_data["spacing_metric"],
            ),
        },
    }
