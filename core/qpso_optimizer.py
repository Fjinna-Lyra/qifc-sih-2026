"""
Quantum-Behaved Particle Swarm Optimization (QPSO) Engine in pure NumPy.
Uses positions-only quantum delta-potential well dynamics:
  p = phi * pbest + (1 - phi) * gbest
  x = p +/- alpha * |mbest - x| * ln(1 / u)
with random-key binary decoding into the shared fleet chromosome evaluator.
"""

import time
from typing import Any, Dict, List, Optional
import numpy as np

from core.carbon_economics import apply_carbon_tax_to_decoded
from core.maritime_models import CANDIDATE_VESSELS, FUEL_PROPERTIES, OptimizationRequest, OptimizationResponse
from core.pareto import build_optimization_response, fast_non_dominated_sort, resolve_optimization_route
from core.qiea_optimizer import QuantumFleetOptimizer


class QPSOFleetOptimizer:
    """Pure NumPy Quantum-Behaved Particle Swarm Optimizer for Green Fleet Deployment."""

    def __init__(
        self,
        pop_size: int = 35,
        generations: int = 40,
        alpha_start: float = 1.0,
        alpha_end: float = 0.5,
        random_state: int = 42,
    ):
        self.pop_size = pop_size
        self.generations = generations
        self.alpha_start = alpha_start
        self.alpha_end = alpha_end
        self.random_state = random_state
        self.qiea_helper = QuantumFleetOptimizer(pop_size=pop_size, generations=generations, random_state=random_state)

    @staticmethod
    def _scalar_score(fc: float, fe: float) -> float:
        """Normalized scalarization for pbest/gbest selection (Cost + weighted GHG)."""
        return fc + (fe * 300.0)

    def optimize(
        self,
        req: OptimizationRequest,
        initial_positions: Optional[np.ndarray] = None,
        n_generations_override: Optional[int] = None,
    ) -> OptimizationResponse:
        """Executes QPSO search and returns Pareto-optimal fleet deployment solutions."""
        start_time = time.time()
        rng = np.random.default_rng(req.seed)

        candidate_pool = CANDIDATE_VESSELS
        if req.available_vessels:
            candidate_pool = [v for v in candidate_pool if v["vessel_id"] in req.available_vessels]
        if not candidate_pool:
            candidate_pool = CANDIDATE_VESSELS

        allowed_fuels = req.allowed_fuels or list(FUEL_PROPERTIES.keys())
        route = resolve_optimization_route(req)
        n_bits, mapping = self.qiea_helper._encode_problem_structure(candidate_pool, allowed_fuels)

        gens = n_generations_override if n_generations_override is not None else req.generations
        alpha_start = req.alpha_start
        alpha_end = req.alpha_end

        if initial_positions is not None and initial_positions.shape == (req.pop_size, n_bits):
            x = np.clip(initial_positions.astype(float), 0.0, 1.0)
        else:
            x = rng.uniform(0.0, 1.0, size=(req.pop_size, n_bits))

        pbest = x.copy()
        pbest_scores = np.full(req.pop_size, np.inf)
        gbest = x[0].copy()
        gbest_score = np.inf

        history_best_cost: List[float] = []
        history_best_emissions: List[float] = []
        history_hypervolume: List[float] = []
        global_pareto_solutions: Dict[tuple, Dict[str, Any]] = {}

        for gen in range(gens):
            alpha = alpha_start - (alpha_start - alpha_end) * (gen / max(gens - 1, 1))
            binary_pop = (x >= 0.5).astype(int)

            decoded_pop = []
            fitness_costs = np.zeros(req.pop_size)
            fitness_emissions = np.zeros(req.pop_size)

            for i in range(req.pop_size):
                dec = self.qiea_helper._decode_chromosome(
                    binary_pop[i], mapping, route, enable_shore_power=req.enable_shore_power
                )
                apply_carbon_tax_to_decoded(dec, req.carbon_tax_per_ton)
                fc, fe, _, _ = self.qiea_helper._evaluate_fitness(dec, req.cargo_demand_tons)
                decoded_pop.append(dec)
                fitness_costs[i] = fc
                fitness_emissions[i] = fe

                score = self._scalar_score(fc, fe)
                if score < pbest_scores[i]:
                    pbest_scores[i] = score
                    pbest[i] = x[i].copy()
                if score < gbest_score:
                    gbest_score = score
                    gbest = x[i].copy()

            fronts = fast_non_dominated_sort(fitness_costs, fitness_emissions)
            pareto_indices = fronts[0] if fronts else [0]
            for idx in pareto_indices:
                sol = decoded_pop[idx]
                if sol["num_active_vessels"] > 0 and sol["total_capacity_tons"] >= req.cargo_demand_tons * 0.85:
                    key = (round(sol["total_cost_usd"], 1), round(sol["total_ghg_emissions_tons"], 2))
                    sol_copy = dict(sol)
                    sol_copy["chromosome"] = binary_pop[idx].copy()
                    global_pareto_solutions[key] = sol_copy

            valid_fc = [fitness_costs[i] for i in range(req.pop_size) if fitness_costs[i] < 1e8]
            valid_fe = [fitness_emissions[i] for i in range(req.pop_size) if fitness_emissions[i] < 1e8]
            history_best_cost.append(min(valid_fc) if valid_fc else float(np.min(fitness_costs)))
            history_best_emissions.append(min(valid_fe) if valid_fe else float(np.min(fitness_emissions)))
            history_hypervolume.append(len(pareto_indices))

            # QPSO quantum delta-potential well position update
            mbest = np.mean(pbest, axis=0)
            phi = rng.uniform(0.0, 1.0, size=(req.pop_size, n_bits))
            p_attractor = phi * pbest + (1.0 - phi) * gbest
            u = rng.uniform(1e-12, 1.0, size=(req.pop_size, n_bits))
            sign = rng.choice([-1.0, 1.0], size=(req.pop_size, n_bits))
            x = np.clip(p_attractor + sign * alpha * np.abs(mbest - x) * np.log(1.0 / u), 0.0, 1.0)

        candidates = list(global_pareto_solutions.values())
        if not candidates:
            candidates = [d for d in decoded_pop if d["num_active_vessels"] > 0] or [decoded_pop[0]]

        return build_optimization_response(
            algorithm_used="QPSO (Quantum-Behaved Particle Swarm Optimization)",
            req=req,
            candidates=candidates,
            history_best_cost=history_best_cost,
            history_best_emissions=history_best_emissions,
            history_hypervolume=history_hypervolume,
            exec_duration=time.time() - start_time,
            short_name="QPSO",
        )


_qpso_instance: Optional[QPSOFleetOptimizer] = None


def get_qpso_optimizer() -> QPSOFleetOptimizer:
    global _qpso_instance
    if _qpso_instance is None:
        _qpso_instance = QPSOFleetOptimizer()
    return _qpso_instance
