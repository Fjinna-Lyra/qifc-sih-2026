"""
Integration Tests for FastAPI Backend Endpoints
Quantum-Inspired Green Fleet Management Framework (SIH 2026)
"""

import sys, os
_workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _workspace_root not in sys.path:
    sys.path.insert(0, _workspace_root)

from fastapi.testclient import TestClient
from api.app import app

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "model_test_r2" in data

def test_fuels_and_vessels_endpoints():
    res_fuels = client.get("/fuels")
    assert res_fuels.status_code == 200
    assert "HFO" in res_fuels.json()
    assert "Methanol" in res_fuels.json()

    res_vessels = client.get("/vessels")
    assert res_vessels.status_code == 200
    assert len(res_vessels.json()) > 0

def test_predict_fuel_endpoint():
    payload = {
        "vessel_name": "CPS Triton",
        "vessel_type": "Container Ship (Feeder)",
        "dwt": 22000.0,
        "speed_knots": 15.0,
        "distance_nm": 1000.0,
        "fuel_type": "LNG",
        "weather_condition": "Calm"
    }
    response = client.post("/predict-fuel", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "predicted_fuel_tons" in data
    assert "confidence_interval_tons" in data
    assert "cii_grade" in data
    assert data["predicted_fuel_tons"] > 0

def test_optimize_fleet_endpoint():
    payload = {
        "cargo_demand_tons": 50000.0,
        "route_id": "R-01",
        "algorithm": "QIEA",
        "pop_size": 20,
        "generations": 10,
        "enable_shore_power": True
    }
    response = client.post("/optimize-fleet", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "pareto_front" in data
    assert "best_compromise_solution" in data
    assert data["num_pareto_solutions"] > 0

def test_cii_evaluate_endpoint():
    payload = {
        "dwt": 22000.0,
        "vessel_type": "Container",
        "distance_nm": 1000.0,
        "fuel_tons": 45.0,
        "fuel_type": "HFO"
    }
    response = client.post("/cii-evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "cii_grade" in data
    assert "attained_cii" in data

def test_ports_and_connections_endpoints():
    res_ports = client.get("/ports")
    assert res_ports.status_code == 200
    ports = res_ports.json()
    assert len(ports) >= 20
    assert any(p["id"] == "CN-SHA" for p in ports)

    res_conns = client.get("/port-connections")
    assert res_conns.status_code == 200
    conns = res_conns.json()
    assert len(conns) > 0
    assert "sourcePort" in conns[0]
    assert "destPort" in conns[0]


def test_sea_route_endpoint():
    res = client.get("/api/route", params={"from": "CNSHA", "to": "NLRTM", "speed_knots": 14})
    assert res.status_code == 200
    data = res.json()
    assert data["distance_nm"] > 9000
    assert data["geojson"]["geometry"]["type"] == "LineString"
    assert len(data["geojson"]["geometry"]["coordinates"]) > 10

    bad = client.get("/api/route", params={"from": "INVALID", "to": "NLRTM"})
    assert bad.status_code == 404

