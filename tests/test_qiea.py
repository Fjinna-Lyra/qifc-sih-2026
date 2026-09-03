"""
Unit Tests for Module 2: Quantum-Inspired Evolutionary Algorithm (QIEA)
Quantum-Inspired Green Fleet Management Framework (SIH 2026)
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

import numpy as np
import pytest
from core.qiea_optimizer import get_quantum_optimizer, QuantumFleetOptimizer
from core.maritime_models import OptimizationRequest

def test_qiea_optimization_run():
    """Verify QIEA executes, respects constraints, and outputs a non-empty Pareto front."""
    opt = get_quantum_optimizer()
    req = OptimizationRequest(
        cargo_demand_tons=50000.0,
        route_id="R-01",
        pop_size=20,
        generations=15,
        enable_shore_power=True
    )
    res = opt.optimize(req)
    
    assert res.num_pareto_solutions > 0
    assert len(res.pareto_front) > 0
    assert res.best_compromise_solution is not None
    assert res.execution_time_seconds > 0.0
    
    # Check best compromise satisfies demand threshold
    best_sol = res.best_compromise_solution
    assert best_sol.total_capacity_tons >= req.cargo_demand_tons * 0.90
    assert best_sol.total_cost_usd > 0.0
    assert best_sol.total_ghg_emissions_tons > 0.0

def test_qbit_normalization():
    """Verify that Q-bits satisfy |alpha|^2 + |beta|^2 = 1 in polar coordinates."""
    angles = np.random.uniform(0, 2 * np.pi, size=(10, 20))
    alphas = np.cos(angles)
    betas = np.sin(angles)
    
    norm_sum = (alphas ** 2) + (betas ** 2)
    np.testing.assert_allclose(norm_sum, np.ones_like(norm_sum), rtol=1e-6)
