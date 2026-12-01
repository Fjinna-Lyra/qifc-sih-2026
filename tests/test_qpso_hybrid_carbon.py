"""Unit tests for QPSO, Hybrid QIEA-QPSO, Carbon Tax, and Crossover Math."""

import numpy as np

from core.carbon_economics import crossover_tax, total_cost
from core.hybrid_optimizer import HybridQIEAQPSOOptimizer
from core.maritime_models import OptimizationRequest
from core.qiea_optimizer import QuantumFleetOptimizer
from core.qpso_optimizer import QPSOFleetOptimizer


def test_qpso_seed_reproducible_and_bounds():
    req = OptimizationRequest(cargo_demand_tons=60000.0, route_id="R-01", pop_size=20, generations=12, seed=123, algorithm="QPSO")
    r1 = QPSOFleetOptimizer(pop_size=20, generations=12).optimize(req)
    r2 = QPSOFleetOptimizer(pop_size=20, generations=12).optimize(req)

    assert r1.num_pareto_solutions > 0
    assert [s.total_cost_usd for s in r1.pareto_front] == [s.total_cost_usd for s in r2.pareto_front]
    for sol in r1.pareto_front:
        for v in sol.deployed_vessels:
            assert 8.0 <= v["speed_knots"] <= 26.0


def test_hybrid_respects_total_budget():
    req = OptimizationRequest(cargo_demand_tons=60000.0, route_id="R-01", pop_size=20, generations=14, split_ratio=0.5, seed=77, algorithm="HYBRID")
    res = HybridQIEAQPSOOptimizer(pop_size=20, generations=14).optimize(req)

    phase_hist = res.convergence_history.get("phase_history", [])
    assert len(phase_hist) == 14
    assert phase_hist.count("QIEA") == 7
    assert phase_hist.count("QPSO") == 7
    assert res.num_pareto_solutions > 0


def test_tax_zero_matches_base_behavior():
    assert total_cost(1000.0, 200.0, 50.0, carbon_tax_per_ton=0.0) == 1200.0
    np.random.seed(42)
    r_zero = QuantumFleetOptimizer(pop_size=15, generations=10).optimize(
        OptimizationRequest(cargo_demand_tons=50000.0, route_id="R-01", pop_size=15, generations=10, carbon_tax_per_ton=0.0)
    )
    np.random.seed(42)
    r_tax = QuantumFleetOptimizer(pop_size=15, generations=10).optimize(
        OptimizationRequest(cargo_demand_tons=50000.0, route_id="R-01", pop_size=15, generations=10, carbon_tax_per_ton=100.0)
    )
    assert r_tax.pareto_front[0].total_cost_usd > r_zero.pareto_front[0].total_cost_usd


def test_crossover_tax_hand_computed():
    # Hand-computed: (15000 - 10000) / (70 - 20) = 5000 / 50 = $100.00/t
    t_star = crossover_tax(cost_green=15000.0, co2_green=20.0, cost_conv=10000.0, co2_conv=70.0)
    assert t_star == 100.0
    assert total_cost(15000.0, 0.0, 20.0, t_star) == total_cost(10000.0, 0.0, 70.0, t_star) == 17000.0

    # Edge cases: already cheaper -> 0.0; near-zero CO2 diff -> None
    assert crossover_tax(9000.0, 20.0, 10000.0, 70.0) == 0.0
    assert crossover_tax(15000.0, 70.0, 10000.0, 70.0) is None
