"""
Hybrid QIEA-QPSO Optimizer.
Phase 1 (Exploration): Runs QIEA for split_ratio * generations.
Phase 2 (Refinement): Seeds QPSO swarm with QIEA's best Pareto chromosomes and runs
remaining generations so total evaluation budget (pop_size * generations) is identical.
"""

import time
from typing import Any, Dict, List, Optional
import numpy as np

from core.carbon_economics import apply_carbon_tax_to_decoded
from core.maritime_models import CANDIDATE_VESSELS, FUEL_PROPERTIES, OptimizationRequest, OptimizationResponse
from core.pareto import build_optimization_response, fast_non_dominated_sort, resolve_optimization_route
from core.qiea_optimizer import QuantumFleetOptimizer
from core.qpso_optimizer import QPSOFleetOptimizer


class HybridQIEAQPSOOptimizer:
    """Two-phase Hybrid Quantum-Inspired Optimizer (QIEA Exploration -> QPSO Refinement)."""

    def __init__(self, pop_size: int = 35, generations: int = 40, random_state: int = 42):
        self.pop_size = pop_size
        self.generations = generations
        self.random_state = random_state
        self.qiea = QuantumFleetOptimizer(pop_size=pop_size, generations=generations, random_state=random_state)
        self.qpso = QPSOFleetOptimizer(pop_size=pop_size, generations=generations, random_state=random_state)

    def optimize(self, req: OptimizationRequest) -> OptimizationResponse:
        start_time = time.time()
        rng = np.random.default_rng(req.seed)

        candidate_pool = CANDIDATE_VESSELS
        if req.available_vessels:
            candidate_pool = [v for v in candidate_pool if v["vessel_id"] in req.available_vessels]
        if not candidate_pool:
            candidate_pool = CANDIDATE_VESSELS

        allowed_fuels = req.allowed_fuels or list(FUEL_PROPERTIES.keys())
        route = resolve_optimization_route(req)
        n_bits, mapping = self.qiea._encode_problem_structure(candidate_pool, allowed_fuels)

        phase1_gens = max(1, min(req.generations - 1, int(round(req.generations * req.split_ratio))))
        phase2_gens = req.generations - phase1_gens

        # --- Phase 1: QIEA Exploration ---
        theta_angles = np.full((req.pop_size, n_bits), np.pi / 4.0)
        history_best_cost: List[float] = []
        history_best_emissions: List[float] = []
        history_hypervolume: List[float] = []
        phase_history: List[str] = []
        phase_improvements = {"QIEA": 0, "QPSO": 0}
        global_pareto_solutions: Dict[tuple, Dict[str, Any]] = {}
        best_seen_cost = np.inf

        elite_chromosomes: List[np.ndarray] = []

        for _ in range(phase1_gens):
            prob_one = np.sin(theta_angles) ** 2
            binary_pop = (rng.random((req.pop_size, n_bits)) < prob_one).astype(int)

            decoded_pop = []
            fc_arr = np.zeros(req.pop_size)
            fe_arr = np.zeros(req.pop_size)
            for i in range(req.pop_size):
                dec = self.qiea._decode_chromosome(
                    binary_pop[i], mapping, route, enable_shore_power=req.enable_shore_power
                )
                apply_carbon_tax_to_decoded(dec, req.carbon_tax_per_ton)
                fc, fe, _, _ = self.qiea._evaluate_fitness(dec, req.cargo_demand_tons)
                decoded_pop.append(dec)
                fc_arr[i] = fc
                fe_arr[i] = fe

            fronts = fast_non_dominated_sort(fc_arr, fe_arr)
            pareto_idx = fronts[0] if fronts else [0]
            elite_chromosomes = [binary_pop[idx].copy() for idx in pareto_idx]

            for idx in pareto_idx:
                sol = decoded_pop[idx]
                if sol["num_active_vessels"] > 0 and sol["total_capacity_tons"] >= req.cargo_demand_tons * 0.85:
                    key = (round(sol["total_cost_usd"], 1), round(sol["total_ghg_emissions_tons"], 2))
                    global_pareto_solutions[key] = dict(sol)

            # Quantum rotation gate toward randomly selected Pareto leader
            leader_bits = binary_pop[rng.choice(pareto_idx)]
            for i in range(req.pop_size):
                for j in range(n_bits):
                    x_j, b_j = binary_pop[i, j], leader_bits[j]
                    s_val = self.qiea.lut.get((x_j, b_j), 0.0)
                    if s_val != 0.0:
                        theta_angles[i, j] += s_val * req.rotation_angle

            cur_best = float(np.min(fc_arr))
            if cur_best < best_seen_cost:
                best_seen_cost = cur_best
                phase_improvements["QIEA"] += 1
            history_best_cost.append(cur_best)
            history_best_emissions.append(float(np.min(fe_arr)))
            history_hypervolume.append(len(pareto_idx))
            phase_history.append("QIEA")

        # --- Phase 2: QPSO Refinement seeded from QIEA Pareto elites ---
        x = rng.uniform(0.0, 1.0, size=(req.pop_size, n_bits))
        for idx, chrom in enumerate(elite_chromosomes[: req.pop_size]):
            x[idx] = np.where(chrom == 1, 0.85, 0.15)

        pbest = x.copy()
        pbest_scores = np.full(req.pop_size, np.inf)
        gbest = x[0].copy()
        gbest_score = np.inf

        for gen in range(phase2_gens):
            alpha = req.alpha_start - (req.alpha_start - req.alpha_end) * (gen / max(phase2_gens - 1, 1))
            binary_pop = (x >= 0.5).astype(int)

            decoded_pop = []
            fc_arr = np.zeros(req.pop_size)
            fe_arr = np.zeros(req.pop_size)
            for i in range(req.pop_size):
                dec = self.qiea._decode_chromosome(
                    binary_pop[i], mapping, route, enable_shore_power=req.enable_shore_power
                )
                apply_carbon_tax_to_decoded(dec, req.carbon_tax_per_ton)
                fc, fe, _, _ = self.qiea._evaluate_fitness(dec, req.cargo_demand_tons)
                decoded_pop.append(dec)
                fc_arr[i] = fc
                fe_arr[i] = fe

                score = QPSOFleetOptimizer._scalar_score(fc, fe)
                if score < pbest_scores[i]:
                    pbest_scores[i] = score
                    pbest[i] = x[i].copy()
                if score < gbest_score:
                    gbest_score = score
                    gbest = x[i].copy()

            fronts = fast_non_dominated_sort(fc_arr, fe_arr)
            pareto_idx = fronts[0] if fronts else [0]
            for idx in pareto_idx:
                sol = decoded_pop[idx]
                if sol["num_active_vessels"] > 0 and sol["total_capacity_tons"] >= req.cargo_demand_tons * 0.85:
                    key = (round(sol["total_cost_usd"], 1), round(sol["total_ghg_emissions_tons"], 2))
                    global_pareto_solutions[key] = dict(sol)

            cur_best = float(np.min(fc_arr))
            if cur_best < best_seen_cost:
                best_seen_cost = cur_best
                phase_improvements["QPSO"] += 1
            history_best_cost.append(cur_best)
            history_best_emissions.append(float(np.min(fe_arr)))
            history_hypervolume.append(len(pareto_idx))
            phase_history.append("QPSO")

            mbest = np.mean(pbest, axis=0)
            phi = rng.uniform(0.0, 1.0, size=(req.pop_size, n_bits))
            p_attr = phi * pbest + (1.0 - phi) * gbest
            u = rng.uniform(1e-12, 1.0, size=(req.pop_size, n_bits))
            sign = rng.choice([-1.0, 1.0], size=(req.pop_size, n_bits))
            x = np.clip(p_attr + sign * alpha * np.abs(mbest - x) * np.log(1.0 / u), 0.0, 1.0)

        candidates = list(global_pareto_solutions.values())
        if not candidates:
            candidates = [d for d in decoded_pop if d["num_active_vessels"] > 0] or [decoded_pop[0]]

        resp = build_optimization_response(
            algorithm_used="Hybrid QIEA-QPSO (Exploration + Refinement)",
            req=req,
            candidates=candidates,
            history_best_cost=history_best_cost,
            history_best_emissions=history_best_emissions,
            history_hypervolume=history_hypervolume,
            exec_duration=time.time() - start_time,
            short_name="Hybrid QIEA-QPSO",
        )
        resp.convergence_history["phase_history"] = phase_history
        resp.convergence_history["phase_switch_gen"] = phase1_gens + 1
        resp.convergence_history["phase_improvements"] = phase_improvements
        return resp


_hybrid_instance: Optional[HybridQIEAQPSOOptimizer] = None


def get_hybrid_optimizer() -> HybridQIEAQPSOOptimizer:
    global _hybrid_instance
    if _hybrid_instance is None:
        _hybrid_instance = HybridQIEAQPSOOptimizer()
    return _hybrid_instance
