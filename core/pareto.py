"""Shared multi-objective Pareto sorting and response assembly helpers."""

from typing import Any, Dict, List
import numpy as np

from core.maritime_models import FleetSolution, MARITIME_ROUTES, OptimizationRequest, OptimizationResponse


def resolve_optimization_route(req: OptimizationRequest) -> Dict[str, Any]:
    """Returns preset route metadata or builds a custom route from 2-tap port map selection."""
    if req.custom_distance_nm is not None and req.custom_distance_nm > 0:
        origin = req.custom_origin or "Custom Origin"
        dest = req.custom_destination or "Custom Destination"
        return {
            "name": f"{origin} to {dest}",
            "origin": origin,
            "destination": dest,
            "distance_nm": float(req.custom_distance_nm),
            "avg_weather_factor": float(req.custom_weather_factor) if req.custom_weather_factor is not None else 1.08,
            "dominant_weather": "Moderate",
            "shore_power_avail_origin": req.enable_shore_power,
            "shore_power_avail_dest": req.enable_shore_power,
            "grid_carbon_intensity": 0.28,
        }
    return MARITIME_ROUTES.get(req.route_id, MARITIME_ROUTES["R-01"])


def fast_non_dominated_sort(costs: np.ndarray, emissions: np.ndarray) -> List[List[int]]:
    """
    Fast non-dominated sorting for two minimization objectives (cost and emissions).
    Returns fronts ordered by dominance rank, where fronts[0] is the Pareto front.
    """
    pop_size = len(costs)
    domination_counts = np.zeros(pop_size, dtype=int)
    dominated_indices: List[List[int]] = [[] for _ in range(pop_size)]
    fronts: List[List[int]] = [[]]

    for p in range(pop_size):
        for q in range(pop_size):
            if p == q:
                continue
            p_dom_q = (costs[p] <= costs[q] and emissions[p] <= emissions[q]) and (
                costs[p] < costs[q] or emissions[p] < emissions[q]
            )
            q_dom_p = (costs[q] <= costs[p] and emissions[q] <= emissions[p]) and (
                costs[q] < costs[p] or emissions[q] < emissions[p]
            )
            if p_dom_q:
                dominated_indices[p].append(q)
            elif q_dom_p:
                domination_counts[p] += 1

        if domination_counts[p] == 0:
            fronts[0].append(p)

    i = 0
    while fronts[i]:
        next_front: List[int] = []
        for p in fronts[i]:
            for q in dominated_indices[p]:
                domination_counts[q] -= 1
                if domination_counts[q] == 0:
                    next_front.append(q)
        i += 1
        fronts.append(next_front)

    if not fronts[-1]:
        fronts.pop()

    return fronts


def build_optimization_response(
    algorithm_used: str,
    req: OptimizationRequest,
    candidates: List[Dict[str, Any]],
    history_best_cost: List[float],
    history_best_emissions: List[float],
    history_hypervolume: List[float],
    exec_duration: float,
    short_name: str,
) -> OptimizationResponse:
    """Extracts the final Pareto front, ranks solutions, and builds OptimizationResponse."""
    costs_all = np.array([s["total_cost_usd"] for s in candidates])
    emissions_all = np.array([s["total_ghg_emissions_tons"] for s in candidates])
    final_fronts = fast_non_dominated_sort(costs_all, emissions_all)

    pareto_solutions = [candidates[idx] for idx in final_fronts[0]]
    pareto_solutions.sort(key=lambda x: x["total_cost_usd"])

    pydantic_pareto: List[FleetSolution] = []
    for idx, sol in enumerate(pareto_solutions):
        sat_pct = min(100.0, (sol["total_capacity_tons"] / req.cargo_demand_tons) * 100.0)
        ratings = [v["cii_grade"] for v in sol["deployed_vessels"]]
        dominant_grade = (
            "A" if "A" in ratings and "E" not in ratings else ("B" if "B" in ratings else "C")
        )
        shore_used = any(v["shore_power_used"] for v in sol["deployed_vessels"])

        pydantic_pareto.append(
            FleetSolution(
                deployed_vessels=sol["deployed_vessels"],
                total_cost_usd=sol["total_cost_usd"],
                total_ghg_emissions_tons=sol["total_ghg_emissions_tons"],
                total_capacity_tons=sol["total_capacity_tons"],
                demand_satisfied_pct=round(sat_pct, 1),
                fleet_cii_rating=dominant_grade,
                shore_power_utilized=shore_used,
                pareto_rank=idx + 1,
            )
        )

    best_compromise = pydantic_pareto[len(pydantic_pareto) // 2] if pydantic_pareto else None

    return OptimizationResponse(
        algorithm_used=algorithm_used,
        execution_time_seconds=round(exec_duration, 3),
        num_pareto_solutions=len(pydantic_pareto),
        pareto_front=pydantic_pareto,
        best_compromise_solution=best_compromise,
        convergence_history={
            "generations": list(range(1, req.generations + 1)),
            "best_cost": [round(c, 2) for c in history_best_cost],
            "best_emissions": [round(e, 2) for e in history_best_emissions],
            "hypervolume": history_hypervolume,
        },
        summary_message=(
            f"{short_name} completed {req.generations} generations in {exec_duration:.2f}s. "
            f"Discovered {len(pydantic_pareto)} non-dominated Pareto solutions."
        ),
    )
