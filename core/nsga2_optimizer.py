"""
NSGA-II Classical Evolutionary Optimization Baseline
Used for benchmarking against QIEA.
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

import time
from typing import List, Dict, Tuple, Any, Optional
import numpy as np

from core.maritime_models import (
    FUEL_PROPERTIES, 
    CANDIDATE_VESSELS, 
    MARITIME_ROUTES, 
    FleetSolution,
    OptimizationRequest,
    OptimizationResponse
)
from core.qiea_optimizer import QuantumFleetOptimizer

class NSGA2FleetOptimizer:
    """
    Classical Non-dominated Sorting Genetic Algorithm II (NSGA-II) Baseline.
    Features:
    - Fast non-dominated sorting
    - Crowding distance calculation
    - Binary tournament selection
    - Two-point crossover & bit-flip mutation
    - Elitist (mu + lambda) survival
    """
    def __init__(
        self,
        pop_size: int = 35,
        generations: int = 40,
        crossover_prob: float = 0.85,
        mutation_prob: float = 0.05,
        random_state: int = 42
    ):
        self.pop_size = pop_size
        self.generations = generations
        self.crossover_prob = crossover_prob
        self.mutation_prob = mutation_prob
        self.random_state = random_state
        np.random.seed(random_state)
        # Helper reuse for problem decoding & fitness
        self.qiea_helper = QuantumFleetOptimizer()

    def _crowding_distance_assignment(
        self, 
        costs: np.ndarray, 
        emissions: np.ndarray, 
        front: List[int]
    ) -> Dict[int, float]:
        """
        Calculates crowding distance for a given Pareto front.
        """
        distances = {idx: 0.0 for idx in front}
        l = len(front)
        if l <= 2:
            for idx in front:
                distances[idx] = float("inf")
            return distances

        # Sort along Cost objective
        sorted_by_c = sorted(front, key=lambda idx: costs[idx])
        distances[sorted_by_c[0]] = float("inf")
        distances[sorted_by_c[-1]] = float("inf")
        c_range = max(costs[sorted_by_c[-1]] - costs[sorted_by_c[0]], 1e-6)
        for i in range(1, l - 1):
            distances[sorted_by_c[i]] += (costs[sorted_by_c[i + 1]] - costs[sorted_by_c[i - 1]]) / c_range

        # Sort along Emissions objective
        sorted_by_e = sorted(front, key=lambda idx: emissions[idx])
        distances[sorted_by_e[0]] = float("inf")
        distances[sorted_by_e[-1]] = float("inf")
        e_range = max(emissions[sorted_by_e[-1]] - emissions[sorted_by_e[0]], 1e-6)
        for i in range(1, l - 1):
            distances[sorted_by_e[i]] += (emissions[sorted_by_e[i + 1]] - emissions[sorted_by_e[i - 1]]) / e_range

        return distances

    def _tournament_select(
        self, 
        population: np.ndarray, 
        rank_map: Dict[int, int], 
        dist_map: Dict[int, float]
    ) -> np.ndarray:
        """
        Binary tournament selection based on Pareto rank (lower is better) and crowding distance (higher is better).
        """
        pop_sz = len(population)
        i, j = np.random.randint(0, pop_sz, size=2)
        
        rank_i = rank_map[i]
        rank_j = rank_map[j]
        
        if rank_i < rank_j:
            return population[i].copy()
        elif rank_j < rank_i:
            return population[j].copy()
        else:
            # Tie breaker: crowding distance
            if dist_map.get(i, 0.0) >= dist_map.get(j, 0.0):
                return population[i].copy()
            else:
                return population[j].copy()

    def _crossover_and_mutate(
        self, 
        parent1: np.ndarray, 
        parent2: np.ndarray, 
        n_qubits: int
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Two-point crossover and bit-flip mutation.
        """
        child1 = parent1.copy()
        child2 = parent2.copy()
        
        if np.random.random() < self.crossover_prob:
            pts = np.sort(np.random.choice(range(1, n_qubits), size=2, replace=False))
            child1[pts[0]:pts[1]] = parent2[pts[0]:pts[1]]
            child2[pts[0]:pts[1]] = parent1[pts[0]:pts[1]]
            
        # Mutation
        mut_mask1 = np.random.random(n_qubits) < self.mutation_prob
        mut_mask2 = np.random.random(n_qubits) < self.mutation_prob
        child1[mut_mask1] = 1 - child1[mut_mask1]
        child2[mut_mask2] = 1 - child2[mut_mask2]
        
        return child1, child2

    def optimize(self, req: OptimizationRequest) -> OptimizationResponse:
        """
        Executes NSGA-II classical multi-objective evolutionary search.
        """
        start_time = time.time()
        
        candidate_pool = CANDIDATE_VESSELS
        if req.available_vessels:
            candidate_pool = [v for v in candidate_pool if v["vessel_id"] in req.available_vessels]
        if not candidate_pool:
            candidate_pool = CANDIDATE_VESSELS
            
        allowed_fuels = req.allowed_fuels or list(FUEL_PROPERTIES.keys())
        route = MARITIME_ROUTES.get(req.route_id, MARITIME_ROUTES["R-01"])
        
        n_bits, mapping = self.qiea_helper._encode_problem_structure(candidate_pool, allowed_fuels)
        
        # 1. Random Classical Binary Initialization
        population = np.random.randint(0, 2, size=(req.pop_size, n_bits))
        
        history_best_cost = []
        history_best_emissions = []
        history_hypervolume = []
        
        global_pareto_solutions = {}
        
        for gen in range(req.generations):
            # Evaluate Population
            fitness_costs = np.zeros(req.pop_size)
            fitness_emissions = np.zeros(req.pop_size)
            raw_costs = np.zeros(req.pop_size)
            raw_emissions = np.zeros(req.pop_size)
            decoded_pop = []
            
            for i in range(req.pop_size):
                dec = self.qiea_helper._decode_chromosome(
                    population[i], 
                    mapping, 
                    route, 
                    enable_shore_power=req.enable_shore_power
                )
                fc, fe, rc, re = self.qiea_helper._evaluate_fitness(dec, req.cargo_demand_tons)
                decoded_pop.append(dec)
                fitness_costs[i] = fc
                fitness_emissions[i] = fe
                raw_costs[i] = rc
                raw_emissions[i] = re
                
            # Non-dominated sorting
            fronts = self.qiea_helper._fast_non_dominated_sort(fitness_costs, fitness_emissions)
            
            # Crowding distance assignment
            rank_map = {}
            dist_map = {}
            for rank, front in enumerate(fronts):
                dists = self._crowding_distance_assignment(fitness_costs, fitness_emissions, front)
                for idx in front:
                    rank_map[idx] = rank
                    dist_map[idx] = dists.get(idx, 0.0)
                    
            # Record Pareto solutions
            for p_idx in fronts[0]:
                dec = decoded_pop[p_idx]
                if dec["total_capacity_tons"] >= req.cargo_demand_tons * 0.95 and dec["num_active_vessels"] > 0:
                    sol_key = (round(dec["total_cost_usd"], -2), round(dec["total_ghg_emissions_tons"], 1))
                    if sol_key not in global_pareto_solutions:
                        global_pareto_solutions[sol_key] = dec
                        
            best_c = float(np.min(raw_costs[fitness_costs < 1e8])) if np.any(fitness_costs < 1e8) else float(np.min(raw_costs))
            best_e = float(np.min(raw_emissions[fitness_emissions < 1e8])) if np.any(fitness_emissions < 1e8) else float(np.min(raw_emissions))
            history_best_cost.append(best_c)
            history_best_emissions.append(best_e)
            
            ref_cost = req.cargo_demand_tons * 25.0
            ref_emissions = req.cargo_demand_tons * 0.08
            hv_sample = max(0.0, (ref_cost - best_c) / ref_cost) * max(0.0, (ref_emissions - best_e) / ref_emissions)
            history_hypervolume.append(round(float(hv_sample), 4))
            
            # Offspring generation via Selection + Crossover + Mutation
            offspring = []
            while len(offspring) < req.pop_size:
                p1 = self._tournament_select(population, rank_map, dist_map)
                p2 = self._tournament_select(population, rank_map, dist_map)
                c1, c2 = self._crossover_and_mutate(p1, p2, n_bits)
                offspring.append(c1)
                if len(offspring) < req.pop_size:
                    offspring.append(c2)
            offspring = np.array(offspring)
            
            # Elitist (mu + lambda) Replacement
            combined_pop = np.vstack([population, offspring])
            comb_decoded = []
            comb_fc = np.zeros(len(combined_pop))
            comb_fe = np.zeros(len(combined_pop))
            
            for i in range(len(combined_pop)):
                dec = self.qiea_helper._decode_chromosome(
                    combined_pop[i], 
                    mapping, 
                    route, 
                    enable_shore_power=req.enable_shore_power
                )
                fc, fe, _, _ = self.qiea_helper._evaluate_fitness(dec, req.cargo_demand_tons)
                comb_decoded.append(dec)
                comb_fc[i] = fc
                comb_fe[i] = fe
                
            comb_fronts = self.qiea_helper._fast_non_dominated_sort(comb_fc, comb_fe)
            
            new_pop_indices = []
            for front in comb_fronts:
                if len(new_pop_indices) + len(front) <= req.pop_size:
                    new_pop_indices.extend(front)
                else:
                    # Select remaining individuals with largest crowding distance
                    remaining = req.pop_size - len(new_pop_indices)
                    front_dists = self._crowding_distance_assignment(comb_fc, comb_fe, front)
                    sorted_front = sorted(front, key=lambda idx: front_dists.get(idx, 0.0), reverse=True)
                    new_pop_indices.extend(sorted_front[:remaining])
                    break
                    
            population = combined_pop[new_pop_indices]
            
        # Collect final Pareto front
        all_candidate_solutions = list(global_pareto_solutions.values())
        if not all_candidate_solutions:
            all_candidate_solutions = [comb_decoded[i] for i in new_pop_indices if comb_decoded[i]["num_active_vessels"] > 0]
            if not all_candidate_solutions:
                all_candidate_solutions = [comb_decoded[0]]
                
        costs_all = np.array([s["total_cost_usd"] for s in all_candidate_solutions])
        emissions_all = np.array([s["total_ghg_emissions_tons"] for s in all_candidate_solutions])
        final_fronts = self.qiea_helper._fast_non_dominated_sort(costs_all, emissions_all)
        
        pareto_solutions = [all_candidate_solutions[idx] for idx in final_fronts[0]]
        pareto_solutions.sort(key=lambda x: x["total_cost_usd"])
        
        pydantic_pareto: List[FleetSolution] = []
        for idx, sol in enumerate(pareto_solutions):
            sat_pct = min(100.0, (sol["total_capacity_tons"] / req.cargo_demand_tons) * 100.0)
            ratings = [v["cii_grade"] for v in sol["deployed_vessels"]]
            dominant_grade = "A" if "A" in ratings and "E" not in ratings else ("B" if "B" in ratings else "C")
            shore_used = any(v["shore_power_used"] for v in sol["deployed_vessels"])
            
            pydantic_pareto.append(FleetSolution(
                deployed_vessels=sol["deployed_vessels"],
                total_cost_usd=sol["total_cost_usd"],
                total_ghg_emissions_tons=sol["total_ghg_emissions_tons"],
                total_capacity_tons=sol["total_capacity_tons"],
                demand_satisfied_pct=round(sat_pct, 1),
                fleet_cii_rating=dominant_grade,
                shore_power_utilized=shore_used,
                pareto_rank=idx + 1
            ))
            
        best_compromise = pydantic_pareto[len(pydantic_pareto) // 2] if pydantic_pareto else None
        exec_duration = time.time() - start_time
        
        return OptimizationResponse(
            algorithm_used="NSGA-II (Classical Genetic Algorithm Baseline)",
            execution_time_seconds=round(exec_duration, 3),
            num_pareto_solutions=len(pydantic_pareto),
            pareto_front=pydantic_pareto,
            best_compromise_solution=best_compromise,
            convergence_history={
                "generations": list(range(1, req.generations + 1)),
                "best_cost": [round(c, 2) for c in history_best_cost],
                "best_emissions": [round(e, 2) for e in history_best_emissions],
                "hypervolume": history_hypervolume
            },
            summary_message=f"NSGA-II completed {req.generations} generations in {exec_duration:.2f}s. Discovered {len(pydantic_pareto)} non-dominated Pareto solutions."
        )

# Global singleton
_nsga2_instance = None

def get_nsga2_optimizer() -> NSGA2FleetOptimizer:
    global _nsga2_instance
    if _nsga2_instance is None:
        _nsga2_instance = NSGA2FleetOptimizer()
    return _nsga2_instance

if __name__ == "__main__":
    opt = NSGA2FleetOptimizer(pop_size=30, generations=35)
    req = OptimizationRequest(
        cargo_demand_tons=65000.0,
        route_id="R-01",
        allowed_fuels=["HFO", "LNG", "Methanol", "Ammonia", "Hydrogen"],
        enable_shore_power=True,
        pop_size=30,
        generations=35
    )
    result = opt.optimize(req)
    print("\n--- NSGA-II Baseline Run Output ---")
    print(f"Algorithm: {result.algorithm_used}")
    print(f"Time: {result.execution_time_seconds}s")
    print(f"Pareto Solutions: {result.num_pareto_solutions}")
    print(f"Best Compromise Cost: ${result.best_compromise_solution.total_cost_usd:,.2f}")
