"""
Quantum-Inspired Evolutionary Algorithm (QIEA) Engine
Multi-objective fleet optimization implemented in NumPy.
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
    calculate_cii_reference, 
    evaluate_cii_rating,
    FleetSolution,
    OptimizationRequest,
    OptimizationResponse
)

class QuantumFleetOptimizer:
    """
    Quantum-Inspired Evolutionary Algorithm (QIEA) for Multi-Objective Maritime Fleet Optimization.
    
    Principles:
    - Q-bit Chromosome: Population of individuals where each chromosome gene is a Q-bit [alpha, beta]
      with |alpha|^2 + |beta|^2 = 1.
    - Superposition & Collapse: Probabilistic observation collapse into classical binary strings.
    - Multi-Objective Pareto Evaluation: Minimizes Cost (Z1) and Lifecycle GHG Emissions (Z2) 
      while enforcing Cargo Demand, Speed Limits, and IMO CII compliance.
    - Quantum Rotation Gate: Rotates probability amplitudes toward non-dominated Pareto leaders.
    """
    def __init__(
        self,
        pop_size: int = 35,
        generations: int = 40,
        rotation_angle: float = 0.05 * np.pi,
        random_state: int = 42
    ):
        self.pop_size = pop_size
        self.generations = generations
        self.base_theta = rotation_angle
        self.random_state = random_state
        np.random.seed(random_state)
        
        # Standard Q-bit lookup table for rotation gate sign s(alpha, beta)
        # Key: (x_j, b_j, sign(alpha * beta)) -> s(alpha, beta)
        # x_j: current collapsed bit, b_j: best collapsed bit
        self.lut = {
            (0, 0): 0.0,
            (0, 1): 1.0,    # rotate towards 1
            (1, 0): -1.0,   # rotate towards 0
            (1, 1): 0.0
        }

    def _encode_problem_structure(
        self, 
        vessels: List[Dict[str, Any]], 
        fuels: List[str]
    ) -> Tuple[int, Dict[str, Any]]:
        """
        Defines chromosome bit mapping per vessel:
        - 1 bit: Activation (0 = idle, 1 = deployed)
        - 4 bits: Speed discretization (16 speed levels in [min_speed, max_speed])
        - 3 bits: Fuel selection (supports up to 8 fuel types, mapped modulo available fuels)
        - 1 bit: Shore power connection (0 = off, 1 = on)
        Total per vessel = 9 bits.
        Total chromosome length = N_vessels * 9
        """
        bits_per_vessel = 9
        total_qubits = len(vessels) * bits_per_vessel
        
        mapping = {
            "bits_per_vessel": bits_per_vessel,
            "total_qubits": total_qubits,
            "num_vessels": len(vessels),
            "vessels": vessels,
            "fuels": fuels
        }
        return total_qubits, mapping

    def _decode_chromosome(
        self, 
        binary_string: np.ndarray, 
        mapping: Dict[str, Any], 
        route: Dict[str, Any],
        enable_shore_power: bool = True
    ) -> Dict[str, Any]:
        """
        Decodes classical binary vector into concrete fleet deployment decision.
        """
        vessels = mapping["vessels"]
        fuels = mapping["fuels"]
        bpv = mapping["bits_per_vessel"]
        
        deployed_vessels = []
        total_capacity = 0.0
        total_fuel_cost = 0.0
        total_charter_maint_cost = 0.0
        total_shore_power_cost = 0.0
        total_ghg_emissions_tons = 0.0
        total_fuel_tons = 0.0
        
        dist_nm = route["distance_nm"]
        weather_fac = route.get("avg_weather_factor", 1.12)
        grid_co2_g_kwh = route.get("grid_carbon_intensity_g_kwh", 650.0)
        
        for v_idx, v in enumerate(vessels):
            offset = v_idx * bpv
            v_bits = binary_string[offset : offset + bpv]
            
            is_active = bool(v_bits[0] == 1)
            if not is_active:
                continue
                
            # Decode speed from 4 bits (0 to 15)
            spd_val = int("".join(map(str, v_bits[1:5])), 2)
            spd_min, spd_max = v["min_speed"], v["max_speed"]
            speed_knots = spd_min + (spd_val / 15.0) * (spd_max - spd_min)
            
            # Decode fuel choice from 3 bits
            fuel_val = int("".join(map(str, v_bits[5:8])), 2)
            # Filter by vessel compatibility if available
            compatible_fuels = [f for f in fuels if f in v.get("fuel_compatibility", fuels)]
            if not compatible_fuels:
                compatible_fuels = fuels
            chosen_fuel = compatible_fuels[fuel_val % len(compatible_fuels)]
            fuel_props = FUEL_PROPERTIES[chosen_fuel]
            
            # Decode shore power from 1 bit
            wants_shore_power = bool(v_bits[8] == 1 and v.get("shore_power_equipped", False) and enable_shore_power)
            
            # Voyage duration (hours and days)
            voyage_hours = dist_nm / max(speed_knots, 1.0)
            voyage_days = max(voyage_hours / 24.0, 0.5)
            
            # Fuel Consumption via Admiralty propulsion physics
            # k_base = 2.4e-8
            k_base = 2.4e-8
            dwt = v["dwt"]
            base_hfo_tons = (
                k_base 
                * (dwt ** 0.60) 
                * (speed_knots ** 3.0) 
                * dist_nm 
                * weather_fac 
                * 1.05 # draft factor average
            )
            
            # LHV adjustment for chosen fuel
            lhv_ratio = FUEL_PROPERTIES["HFO"]["lhv_mj_per_kg"] / fuel_props["lhv_mj_per_kg"]
            vessel_fuel_tons = base_hfo_tons * lhv_ratio
            
            # Energy in MJ
            energy_mj = vessel_fuel_tons * 1000.0 * fuel_props["lhv_mj_per_kg"]
            
            # GHG emissions (tons)
            # emission_factor_mj is in kg CO2-eq/MJ -> / 1000 for tons
            vessel_ghg_tons = (energy_mj * fuel_props["emission_factor_mj"]) / 1000.0
            
            # Shore power reduction (assumes ~12 hours hotelling at ports)
            port_hours = 12.0
            aux_power_kw = 800.0 if dwt > 30000 else 400.0 # Aux engine electrical load
            shore_power_used_kwh = (aux_power_kw * port_hours * 2) if wants_shore_power else 0.0
            
            # If using shore power, auxiliary fuel in port is saved (~0.22 kg/kWh HFO saved)
            if wants_shore_power and (route.get("shore_power_avail_origin", True) or route.get("shore_power_avail_dest", True)):
                aux_saved_fuel_tons = (shore_power_used_kwh * 0.220) / 1000.0
                aux_ghg_saved_tons = aux_saved_fuel_tons * 3.114
                # Grid emissions added:
                grid_ghg_tons = (shore_power_used_kwh * grid_co2_g_kwh) / 1e6
                net_emissions_delta = grid_ghg_tons - aux_ghg_saved_tons
                vessel_ghg_tons = max(vessel_ghg_tons + net_emissions_delta, 0.1)
                
                # Shore electricity cost ($0.15 / kWh average industrial green tariff)
                shore_cost = shore_power_used_kwh * 0.15
            else:
                shore_cost = 0.0
                
            # Costs
            fuel_cost = vessel_fuel_tons * fuel_props["cost_per_ton"]
            charter_cost = voyage_days * v["charter_cost_per_day"]
            maint_cost = voyage_days * v["fixed_daily_maint"]
            
            # CII Calculation for this vessel
            attained_cii = (vessel_ghg_tons * 1e6) / (max(dwt, 100.0) * dist_nm)
            required_cii = calculate_cii_reference(dwt, v["vessel_type"])
            cii_eval = evaluate_cii_rating(attained_cii, required_cii)
            
            vessel_info = {
                "vessel_id": v["vessel_id"],
                "vessel_name": v["vessel_name"],
                "vessel_type": v["vessel_type"],
                "dwt": dwt,
                "cargo_capacity_tons": v["cargo_capacity_tons"],
                "speed_knots": round(speed_knots, 2),
                "fuel_type": chosen_fuel,
                "fuel_consumption_tons": round(vessel_fuel_tons, 2),
                "fuel_cost_usd": round(fuel_cost, 2),
                "charter_cost_usd": round(charter_cost, 2),
                "shore_power_used": wants_shore_power,
                "shore_cost_usd": round(shore_cost, 2),
                "voyage_days": round(voyage_days, 1),
                "ghg_emissions_tons": round(vessel_ghg_tons, 2),
                "attained_cii": round(attained_cii, 3),
                "required_cii": round(required_cii, 3),
                "cii_grade": cii_eval["grade"],
                "cii_compliant": cii_eval["is_compliant"]
            }
            
            deployed_vessels.append(vessel_info)
            total_capacity += v["cargo_capacity_tons"]
            total_fuel_cost += fuel_cost
            total_charter_maint_cost += (charter_cost + maint_cost)
            total_shore_power_cost += shore_cost
            total_ghg_emissions_tons += vessel_ghg_tons
            total_fuel_tons += vessel_fuel_tons

        total_cost_usd = total_fuel_cost + total_charter_maint_cost + total_shore_power_cost
        
        return {
            "deployed_vessels": deployed_vessels,
            "total_cost_usd": round(total_cost_usd, 2),
            "total_fuel_cost_usd": round(total_fuel_cost, 2),
            "total_charter_cost_usd": round(total_charter_maint_cost, 2),
            "total_shore_cost_usd": round(total_shore_power_cost, 2),
            "total_ghg_emissions_tons": round(total_ghg_emissions_tons, 3),
            "total_fuel_tons": round(total_fuel_tons, 2),
            "total_capacity_tons": round(total_capacity, 1),
            "num_active_vessels": len(deployed_vessels)
        }

    def _evaluate_fitness(
        self,
        decoded: Dict[str, Any],
        cargo_demand: float
    ) -> Tuple[float, float, float, float]:
        """
        Computes the multi-objective fitness values:
          Z1: Total Operational Cost + Demand Deficit Penalty
          Z2: Lifecycle GHG Emissions + Penalty
          raw_cost: unpenalized cost
          raw_emissions: unpenalized emissions
        """
        raw_cost = decoded["total_cost_usd"]
        raw_emissions = decoded["total_ghg_emissions_tons"]
        cap = decoded["total_capacity_tons"]
        
        # Demand deficit penalty (Heavy quadratic penalty if cargo cannot be fulfilled)
        deficit = max(0.0, cargo_demand - cap)
        # CII violation penalty (if fleet average CII is non-compliant)
        cii_penalty = 0.0
        for v in decoded["deployed_vessels"]:
            if not v["cii_compliant"]:
                cii_penalty += 8000.0  # regulatory penalty per non-compliant vessel
                
        # Empty fleet penalty
        if decoded["num_active_vessels"] == 0:
            return 1e9, 1e9, 0.0, 0.0
            
        penalty_cost = (deficit * 180.0) + cii_penalty
        penalty_emissions = (deficit * 0.15) # hypothetical shadow carbon for unfulfilled cargo
        
        fitness_cost = raw_cost + penalty_cost
        fitness_emissions = raw_emissions + penalty_emissions
        
        return fitness_cost, fitness_emissions, raw_cost, raw_emissions

    def _fast_non_dominated_sort(
        self, 
        costs: np.ndarray, 
        emissions: np.ndarray
    ) -> List[List[int]]:
        """
        Fast Pareto Non-Dominated Sorting for 2 objectives (Min Cost, Min Emissions).
        Returns list of fronts, where front[0] is the Pareto Optimal front.
        """
        pop_sz = len(costs)
        domination_counts = np.zeros(pop_sz, dtype=int)
        dominated_indices = [[] for _ in range(pop_sz)]
        fronts = [[]]
        
        for p in range(pop_sz):
            for q in range(pop_sz):
                if p == q:
                    continue
                # p dominates q if p <= q on all objectives and p < q on at least one
                if (costs[p] <= costs[q] and emissions[p] <= emissions[q]) and \
                   (costs[p] < costs[q] or emissions[p] < emissions[q]):
                    dominated_indices[p].append(q)
                elif (costs[q] <= costs[p] and emissions[q] <= emissions[p]) and \
                     (costs[q] < costs[p] or emissions[q] < emissions[p]):
                    domination_counts[p] += 1
                    
            if domination_counts[p] == 0:
                fronts[0].append(p)
                
        i = 0
        while len(fronts[i]) > 0:
            next_front = []
            for p in fronts[i]:
                for q in dominated_indices[p]:
                    domination_counts[q] -= 1
                    if domination_counts[q] == 0:
                        next_front.append(q)
            i += 1
            fronts.append(next_front)
            
        if len(fronts[-1]) == 0:
            fronts.pop()
            
        return fronts

    def optimize(self, req: OptimizationRequest) -> OptimizationResponse:
        """
        Executes Quantum-Inspired Evolutionary Algorithm (QIEA).
        """
        start_time = time.time()
        
        # Filter vessels
        candidate_pool = CANDIDATE_VESSELS
        if req.available_vessels:
            candidate_pool = [v for v in candidate_pool if v["vessel_id"] in req.available_vessels]
        if not candidate_pool:
            candidate_pool = CANDIDATE_VESSELS
            
        allowed_fuels = req.allowed_fuels or list(FUEL_PROPERTIES.keys())
        route = MARITIME_ROUTES.get(req.route_id, MARITIME_ROUTES["R-01"])
        
        # Structure
        n_qubits, mapping = self._encode_problem_structure(candidate_pool, allowed_fuels)
        
        # 1. Initialize Q-bit population: [pop_size, n_qubits, 2] with alpha = 1/sqrt(2), beta = 1/sqrt(2)
        # Represented in polar coordinates: theta_j = pi / 4
        # so alpha = cos(theta), beta = sin(theta), |alpha|^2 + |beta|^2 = 1 identically
        theta_angles = np.full((req.pop_size, n_qubits), np.pi / 4.0)
        
        # Tracking convergence
        history_best_cost = []
        history_best_emissions = []
        history_hypervolume = []
        
        # Global best solutions archive
        global_pareto_solutions = {}
        
        for gen in range(req.generations):
            # 2. Probabilistic Observe / State Collapse Step
            # Probability of observing |1> is P(1) = |beta|^2 = sin^2(theta)
            prob_one = np.sin(theta_angles) ** 2
            random_draws = np.random.random((req.pop_size, n_qubits))
            binary_population = (random_draws < prob_one).astype(int)
            
            # 3. Evaluate Population
            decoded_pop = []
            fitness_costs = np.zeros(req.pop_size)
            fitness_emissions = np.zeros(req.pop_size)
            raw_costs = np.zeros(req.pop_size)
            raw_emissions = np.zeros(req.pop_size)
            
            for i in range(req.pop_size):
                dec = self._decode_chromosome(
                    binary_population[i], 
                    mapping, 
                    route, 
                    enable_shore_power=req.enable_shore_power
                )
                fc, fe, rc, re = self._evaluate_fitness(dec, req.cargo_demand_tons)
                decoded_pop.append(dec)
                fitness_costs[i] = fc
                fitness_emissions[i] = fe
                raw_costs[i] = rc
                raw_emissions[i] = re
                
            # 4. Fast Non-Dominated Sorting to find current generation Pareto front
            fronts = self._fast_non_dominated_sort(fitness_costs, fitness_emissions)
            pareto_indices = fronts[0] if fronts else [0]
            
            # Select best compromise or representative leader for rotation guidance
            # Normalize objectives
            c_min, c_max = np.min(fitness_costs), np.max(fitness_costs) + 1e-6
            e_min, e_max = np.min(fitness_emissions), np.max(fitness_emissions) + 1e-6
            norm_c = (fitness_costs - c_min) / (c_max - c_min)
            norm_e = (fitness_emissions - e_min) / (e_max - e_min)
            combined_rank = norm_c + norm_e
            best_idx = int(np.argmin(combined_rank))
            best_binary = binary_population[best_idx]
            
            # Save non-dominated solutions into global Pareto archive
            for p_idx in pareto_indices:
                dec = decoded_pop[p_idx]
                if dec["total_capacity_tons"] >= req.cargo_demand_tons * 0.95 and dec["num_active_vessels"] > 0:
                    sol_key = (round(dec["total_cost_usd"], -2), round(dec["total_ghg_emissions_tons"], 1))
                    if sol_key not in global_pareto_solutions:
                        global_pareto_solutions[sol_key] = dec
                        
            # Record convergence metrics
            best_c = float(np.min(raw_costs[fitness_costs < 1e8])) if np.any(fitness_costs < 1e8) else float(np.min(raw_costs))
            best_e = float(np.min(raw_emissions[fitness_emissions < 1e8])) if np.any(fitness_emissions < 1e8) else float(np.min(raw_emissions))
            history_best_cost.append(best_c)
            history_best_emissions.append(best_e)
            
            # Simplified Hypervolume metric relative to reference point
            ref_cost = req.cargo_demand_tons * 25.0
            ref_emissions = req.cargo_demand_tons * 0.08
            hv_sample = max(0.0, (ref_cost - best_c) / ref_cost) * max(0.0, (ref_emissions - best_e) / ref_emissions)
            history_hypervolume.append(round(float(hv_sample), 4))
            
            # 5. Quantum Rotation Gate Update
            # Delta theta rotated toward best_binary
            # Adaptive angle: decreases slightly with generations for fine-tuning
            gen_scale = 1.0 - 0.5 * (gen / req.generations)
            delta_theta_base = req.rotation_angle * gen_scale
            
            for i in range(req.pop_size):
                # Pick a random leader from current Pareto front for diversity
                lead_idx = int(np.random.choice(pareto_indices))
                target_lead = binary_population[lead_idx]
                
                for j in range(n_qubits):
                    x_j = binary_population[i, j]
                    b_j = target_lead[j]
                    
                    sign = self.lut.get((x_j, b_j), 0.0)
                    if sign != 0.0:
                        # Rotate Q-bit phase angle
                        theta_angles[i, j] += sign * delta_theta_base
                        # Keep angle in bounds [0.01 * pi, 0.49 * pi] to prevent premature collapse
                        theta_angles[i, j] = np.clip(theta_angles[i, j], 0.01 * np.pi, 0.49 * np.pi)
                        
            # Quantum H-gate / Catastrophe mutation for diversity if population gets trapped
            if gen % 10 == 0 and gen > 0:
                mutation_mask = np.random.random(theta_angles.shape) < 0.06
                theta_angles[mutation_mask] = np.random.uniform(0.15 * np.pi, 0.35 * np.pi, size=np.sum(mutation_mask))
                
        # 6. Build Final Pareto Front from global archive & final pop
        all_candidate_solutions = list(global_pareto_solutions.values())
        if not all_candidate_solutions:
            # Fallback to final decoded population
            all_candidate_solutions = [d for d in decoded_pop if d["num_active_vessels"] > 0]
            if not all_candidate_solutions:
                all_candidate_solutions = [decoded_pop[0]]
                
        # Filter non-dominated on collected solutions
        costs_all = np.array([s["total_cost_usd"] for s in all_candidate_solutions])
        emissions_all = np.array([s["total_ghg_emissions_tons"] for s in all_candidate_solutions])
        final_fronts = self._fast_non_dominated_sort(costs_all, emissions_all)
        
        pareto_solutions = [all_candidate_solutions[idx] for idx in final_fronts[0]]
        
        # Sort Pareto solutions by Cost ascending
        pareto_solutions.sort(key=lambda x: x["total_cost_usd"])
        
        # Convert to Pydantic FleetSolution schemas
        pydantic_pareto: List[FleetSolution] = []
        for idx, sol in enumerate(pareto_solutions):
            sat_pct = min(100.0, (sol["total_capacity_tons"] / req.cargo_demand_tons) * 100.0)
            
            # Fleet rating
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
            
        # Select best compromise (knee-point of Pareto front)
        best_compromise = pydantic_pareto[len(pydantic_pareto) // 2] if pydantic_pareto else None
        
        exec_duration = time.time() - start_time
        
        return OptimizationResponse(
            algorithm_used="QIEA (Quantum-Inspired Evolutionary Algorithm)",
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
            summary_message=f"QIEA completed {req.generations} generations in {exec_duration:.2f}s. Discovered {len(pydantic_pareto)} non-dominated Pareto solutions."
        )

# Global optimizer instance
_qiea_instance = None

def get_quantum_optimizer() -> QuantumFleetOptimizer:
    global _qiea_instance
    if _qiea_instance is None:
        _qiea_instance = QuantumFleetOptimizer()
    return _qiea_instance

if __name__ == "__main__":
    opt = QuantumFleetOptimizer(pop_size=30, generations=35)
    req = OptimizationRequest(
        cargo_demand_tons=65000.0,
        route_id="R-01",
        allowed_fuels=["HFO", "LNG", "Methanol", "Ammonia", "Hydrogen"],
        enable_shore_power=True,
        pop_size=30,
        generations=35
    )
    result = opt.optimize(req)
    print("\n--- QIEA Optimization Run Output ---")
    print(f"Algorithm: {result.algorithm_used}")
    print(f"Time: {result.execution_time_seconds}s")
    print(f"Pareto Solutions: {result.num_pareto_solutions}")
    print(f"Best Compromise Cost: ${result.best_compromise_solution.total_cost_usd:,.2f}")
    print(f"Best Compromise Emissions: {result.best_compromise_solution.total_ghg_emissions_tons:,.2f} tons CO2-eq")
    print(f"Vessels Deployed: {len(result.best_compromise_solution.deployed_vessels)}")
    for v in result.best_compromise_solution.deployed_vessels:
        print(f"  - {v['vessel_name']}: {v['speed_knots']} kts | Fuel: {v['fuel_type']} | CII: {v['cii_grade']}")
