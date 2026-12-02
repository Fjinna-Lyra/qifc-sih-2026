"""
Adversarial Benchmarking Engine (QIEA vs NSGA-II)
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

import time
from typing import Dict, Any, List, Tuple
import numpy as np

from core.maritime_models import OptimizationRequest, OptimizationResponse
from core.qiea_optimizer import QuantumFleetOptimizer
from core.nsga2_optimizer import NSGA2FleetOptimizer

def calculate_spacing_metric(solutions: List[Any]) -> float:
    """
    Computes Schott's Spacing Metric (S) to quantify the uniformity of solutions along the Pareto front.
    Lower S indicates a more evenly spaced, high-diversity distribution.
    S = sqrt( 1/(N-1) * sum( (d_bar - d_i)^2 ) )
    """
    if len(solutions) < 2:
        return 0.0
        
    pts = np.array([[s.total_cost_usd, s.total_ghg_emissions_tons] for s in solutions])
    # Normalize points
    c_span = max(np.max(pts[:, 0]) - np.min(pts[:, 0]), 1.0)
    e_span = max(np.max(pts[:, 1]) - np.min(pts[:, 1]), 1.0)
    norm_pts = np.column_stack([(pts[:, 0] - np.min(pts[:, 0])) / c_span, (pts[:, 1] - np.min(pts[:, 1])) / e_span])
    
    n = len(norm_pts)
    min_dists = []
    for i in range(n):
        dists = [np.linalg.norm(norm_pts[i] - norm_pts[j]) for j in range(n) if i != j]
        min_dists.append(min(dists))
        
    d_bar = np.mean(min_dists)
    spacing = np.sqrt(np.sum((np.array(min_dists) - d_bar) ** 2) / (n - 1))
    return round(float(spacing), 4)

def calculate_hypervolume(solutions: List[Any], ref_point: Tuple[float, float] = (1e6, 500.0)) -> float:
    """
    Calculates 2D Hypervolume indicator enclosed between the Pareto front and a reference point.
    """
    if not solutions:
        return 0.0
    pts = sorted([[s.total_cost_usd, s.total_ghg_emissions_tons] for s in solutions], key=lambda p: p[0])
    
    hv = 0.0
    ref_c, ref_e = ref_point
    prev_c = pts[0][0]
    
    # Filter points dominating the reference point
    valid_pts = [p for p in pts if p[0] <= ref_c and p[1] <= ref_e]
    if not valid_pts:
        return 0.0
        
    for i in range(len(valid_pts)):
        c_i, e_i = valid_pts[i]
        c_next = valid_pts[i + 1][0] if i + 1 < len(valid_pts) else ref_c
        delta_c = max(0.0, c_next - c_i)
        delta_e = max(0.0, ref_e - e_i)
        hv += delta_c * delta_e
        
    return round(float(hv), 2)

def _build_verdict(speedup_pct: float, cost_adv: float, emis_adv: float, s_qiea: float, s_nsga2: float) -> str:
    """Plain-language verdict written from this run's numbers (positive advantage = QIEA better)."""
    wins, losses = [], []
    (wins if speedup_pct > 0 else losses).append(f"{'faster' if speedup_pct > 0 else 'slower'} by {abs(speedup_pct):.1f}%")
    if abs(cost_adv) >= 1:
        (wins if cost_adv > 0 else losses).append(f"min cost {'lower' if cost_adv > 0 else 'higher'} by ${abs(cost_adv):,.0f}")
    if abs(emis_adv) >= 0.01:
        (wins if emis_adv > 0 else losses).append(f"min emissions {'lower' if emis_adv > 0 else 'higher'} by {abs(emis_adv):,.2f} t")
    (wins if s_qiea < s_nsga2 else losses).append("more evenly spread front" if s_qiea < s_nsga2 else "less evenly spread front")
    if not losses:
        head = "QIEA led NSGA-II on every metric in this run"
    elif not wins:
        head = "NSGA-II led QIEA on every metric in this run"
    else:
        head = "Mixed result in this run"
    parts = []
    if wins:
        parts.append("QIEA " + ", ".join(wins))
    if losses:
        parts.append("QIEA " + ", ".join(losses))
    return f"{head}: " + "; ".join(parts) + ". Results vary with seed, scenario and generation budget."


def run_benchmark_suite(
    cargo_demand: float = 65000.0,
    route_id: str = "R-01",
    generations: int = 40,
    pop_size: int = 35
) -> Dict[str, Any]:
    """
    Executes head-to-head comparison between QIEA and NSGA-II under identical parameters.
    """
    req_qiea = OptimizationRequest(
        cargo_demand_tons=cargo_demand,
        route_id=route_id,
        pop_size=pop_size,
        generations=generations,
        algorithm="QIEA"
    )
    req_nsga2 = OptimizationRequest(
        cargo_demand_tons=cargo_demand,
        route_id=route_id,
        pop_size=pop_size,
        generations=generations,
        algorithm="NSGA2"
    )
    
    opt_qiea = QuantumFleetOptimizer(pop_size=pop_size, generations=generations)
    opt_nsga2 = NSGA2FleetOptimizer(pop_size=pop_size, generations=generations)
    
    # Run QIEA
    t0_q = time.perf_counter()
    res_qiea = opt_qiea.optimize(req_qiea)
    t_qiea = time.perf_counter() - t0_q
    
    # Run NSGA-II
    t0_n = time.perf_counter()
    res_nsga2 = opt_nsga2.optimize(req_nsga2)
    t_nsga2 = time.perf_counter() - t0_n
    
    # Spacing Metrics
    s_qiea = calculate_spacing_metric(res_qiea.pareto_front)
    s_nsga2 = calculate_spacing_metric(res_nsga2.pareto_front)
    
    # Best objective values
    q_best_cost = min(s.total_cost_usd for s in res_qiea.pareto_front) if res_qiea.pareto_front else 0.0
    n_best_cost = min(s.total_cost_usd for s in res_nsga2.pareto_front) if res_nsga2.pareto_front else 0.0
    
    q_best_emissions = min(s.total_ghg_emissions_tons for s in res_qiea.pareto_front) if res_qiea.pareto_front else 0.0
    n_best_emissions = min(s.total_ghg_emissions_tons for s in res_nsga2.pareto_front) if res_nsga2.pareto_front else 0.0
    
    # Statistical significance / convergence speed advantage
    speedup_pct = round(((t_nsga2 - t_qiea) / max(t_nsga2, 1e-4)) * 100.0, 1)
    
    summary = {
        "scenario": {
            "cargo_demand_tons": cargo_demand,
            "route_id": route_id,
            "generations": generations,
            "population_size": pop_size
        },
        "qiea": {
            "runtime_seconds": round(t_qiea, 4),
            "num_pareto_solutions": res_qiea.num_pareto_solutions,
            "min_cost_usd": round(q_best_cost, 2),
            "min_emissions_tons": round(q_best_emissions, 2),
            "spacing_metric": s_qiea,
            "convergence_history": res_qiea.convergence_history,
            "pareto_solutions": [s.model_dump() for s in res_qiea.pareto_front]
        },
        "nsga2": {
            "runtime_seconds": round(t_nsga2, 4),
            "num_pareto_solutions": res_nsga2.num_pareto_solutions,
            "min_cost_usd": round(n_best_cost, 2),
            "min_emissions_tons": round(n_best_emissions, 2),
            "spacing_metric": s_nsga2,
            "convergence_history": res_nsga2.convergence_history,
            "pareto_solutions": [s.model_dump() for s in res_nsga2.pareto_front]
        },
        "comparison": {
            "qiea_speedup_pct": speedup_pct,
            "qiea_cost_advantage_usd": round(n_best_cost - q_best_cost, 2),
            "qiea_emissions_advantage_tons": round(n_best_emissions - q_best_emissions, 2),
            "diversity_advantage": "QIEA" if s_qiea < s_nsga2 else "NSGA-II",
            "verdict": _build_verdict(speedup_pct, n_best_cost - q_best_cost, n_best_emissions - q_best_emissions, s_qiea, s_nsga2)
        }
    }
    return summary

if __name__ == "__main__":
    bench = run_benchmark_suite(cargo_demand=70000.0, generations=30, pop_size=30)
    print("\n--- Benchmarking Results Summary ---")
    print(f"QIEA Runtime: {bench['qiea']['runtime_seconds']}s | NSGA-II: {bench['nsga2']['runtime_seconds']}s")
    print(f"QIEA Pareto Solutions: {bench['qiea']['num_pareto_solutions']} | NSGA-II: {bench['nsga2']['num_pareto_solutions']}")
    print(f"QIEA Spacing (Uniformity): {bench['qiea']['spacing_metric']} | NSGA-II: {bench['nsga2']['spacing_metric']}")
    print(f"Verdict: {bench['comparison']['verdict']}")
