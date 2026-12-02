# Quantum-Inspired Fuel Consumption Prediction and Green Fleet Optimization
### Phase A Prototype — Working Solution

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32%2B-FF4B4B.svg)](https://streamlit.io/)
[![CatBoost](https://img.shields.io/badge/CatBoost-R%C2%B2%20%3D%200.995-gold.svg)](https://catboost.ai/)
[![IMO Compliance](https://img.shields.io/badge/IMO%20CII-MEPC.337(76)-10B981.svg)](https://www.imo.org/)

---

## Executive Summary & Problem Context

Fuel consumption represents **50% to 65% of total voyage operating expenses** in commercial shipping and constitutes the overwhelming majority of maritime greenhouse gas (GHG) emissions. Maritime operators face strict international regulatory mandates (**IMO 2030 Carbon Intensity Indicator (CII)** and **IMO Net-Zero targets**), requiring swift adoption of alternative fuels (LNG, Green Methanol, Green Ammonia, and Green Hydrogen) and port shore power (cold ironing).

Traditional classical heuristics (e.g., standard Genetic Algorithms or Particle Swarm Optimization) frequently suffer from premature convergence and struggle with the high-dimensional, non-linear, and discrete-continuous nature of fleet deployment.

This repository implements an end-to-end **Quantum-Inspired Green Fleet Management System** combining:
1. **Module 1 (Quantum Fleet Optimizer)**: A pure NumPy **Quantum-Inspired Evolutionary Algorithm (QIEA)** operating on Q-bit probability amplitudes $[\alpha, \beta]$ and quantum rotation gates $U(\Delta\theta)$ to extract the non-dominated Pareto front (Total Operational Cost vs Lifecycle GHG Emissions) under demand and IMO CII constraints.
2. **Module 2 (Alternative Fuel Scenarios)**: Evaluates 5 marine fuels (HFO, LNG, Green Methanol, Green Ammonia, Green Hydrogen) + Port Shore Power (Cold Ironing), with 360° decision matrices and 10-year transition pathways.
3. **Module 3 (Adversarial Benchmarking Engine)**: Rigorous comparison against classical **NSGA-II**, evaluating convergence speed, Schott's spacing metric, and hypervolume.
4. **Module 4 (Propulsion Prediction)**: High-precision CatBoost tabular regressor (test $R^2 = 0.9948$) integrating real vessel data (`ship_fuel_efficiency.csv`, FuelCast profiles) with 5,000 synthetic physics-based voyages.
5. **Interactive Streamlit Dashboard**: 4-tab maritime control room with real-time what-if simulations, Pareto explorer, fuel trade-off radar charts, and 10-year decarbonization roadmaps.
6. **FastAPI REST API**: Production-ready microservice with asynchronous endpoints.

---

## System Architecture

```
+-----------------------------------------------------------------------------------+
|                        REACT FRONTEND (Vite + Tailwind + Recharts)                |
|  [Control Room]   [Quantum Optimizer]   [Fuel Scenarios]   [Benchmark]  [Predictor]|
+------------------------------------------+----------------------------------------+
                                           | HTTP (port 5173 -> 8000)
+------------------------------------------v----------------------------------------+
|                             FASTAPI REST MICROSERVICE (/backend)                  |
|   • POST /predict (CatBoost inference)   • POST /optimize (QIEA vs NSGA-II)       |
|   • POST /benchmark (Comparative suite)  • POST /cii-evaluate (IMO MEPC.337)      |
|   • GET /fuels, /vessels, /routes        • POST /batch-predict (Fleet CSV)        |
+------------------------------------------+----------------------------------------+
                     | In-Process Python Core   ^
                     | (Zero latency)           |
+--------------------v---------------------+    |
|       STREAMLIT TEST DASHBOARD (UI)      |----+
|            (/streamlit_app)              |
+------------------------------------------+
                     |
    +----------------+------------------------------------------------+
    |                                                                 |
+---v----------------------------------+   +--------------------------v-------------+
|  MODULE 4: ML FUEL PREDICTOR (/core) |   | MODULE 1: QUANTUM FLEET OPTIMIZER (/core)
|  • Physics Synthetic Generator (5k)  |   | • Pure NumPy QIEA Amplitudes [alpha, beta]
|  • Real Dataset Fusion (`datasets/`) |   | • Directed Quantum Rotation Gates U(Δθ)|
|  • CatBoost Regressor (R^2 = 0.995)  |   | • NSGA-II Classical Baseline Engine    |
|  • IMO MEPC.337(76) CII Evaluator    |   | • Pareto Hypervolume & Spacing Metrics |
+--------------------------------------+   +----------------------------------------+
```

---

## Delivery Table (Expected Deliverables)

| Deliverable ID | Component Description | Implementation Details & Artifacts | Status |
| :--- | :--- | :--- | :---: |
| **D1: Mathematical Model** | Multi-Objective Mixed-Integer Non-Linear formulation (Cost & GHG minimization, CII & cargo constraints) | [`core/maritime_models.py`](core/maritime_models.py) | Complete |
| **D2: Fuel Predictor Module** | CatBoost Regressor trained on real + synthetic physics data (test $R^2 = 0.9948$, RMSE = 11.79 tons) | [`core/fuel_predictor.py`](core/fuel_predictor.py), [`models/catboost_fuel_model.cbm`](models/catboost_fuel_model.cbm) | Complete |
| **D3: QIEA Core Engine** | Pure NumPy Quantum-Inspired Evolutionary Algorithm ($[\alpha, \beta]$ Q-bits, state collapse, rotation gates) | [`core/qiea_optimizer.py`](core/qiea_optimizer.py) | Complete |
| **D4: Classical Baseline Engine** | Non-dominated Sorting Genetic Algorithm II (NSGA-II) with binary tournament, SBX, and crowding distance | [`core/nsga2_optimizer.py`](core/nsga2_optimizer.py) | Complete |
| **D5: Multi-Objective Framework** | Fast non-dominated sorting, Pareto front extraction, knee-point recommendation | [`core/qiea_optimizer.py`](core/qiea_optimizer.py) | Complete |
| **D6: Constraint Handler** | Cargo demand fulfillment, speed bounds $[s_{\min}, s_{\max}]$, IMO CII grade compliance | [`core/qiea_optimizer.py`](core/qiea_optimizer.py) | Complete |
| **D7: Alternative Fuel Module** | Thermodynamic LHV, energy density, lifecycle emissions, and bunker pricing (HFO, LNG, Methanol, Ammonia, H2) | [`core/maritime_models.py`](core/maritime_models.py) | Complete |
| **D8: Shore Power Planner** | Port-level cold-ironing hotelling energy, aux diesel displacement, and grid carbon intensity | [`core/maritime_models.py`](core/maritime_models.py), [`streamlit_app/tab_scenarios.py`](streamlit_app/tab_scenarios.py) | Complete |
| **D9: Benchmarking Suite** | Generational convergence curves, hypervolume, Schott's Spacing metric, and runtime comparison | [`core/benchmark.py`](core/benchmark.py), [`streamlit_app/tab_benchmark.py`](streamlit_app/tab_benchmark.py) | Complete |
| **D10: REST API Backend** | FastAPI application exposing generic endpoints for prediction, optimization, and benchmarks | [`backend/app.py`](backend/app.py) | Complete |
| **D11: Streamlit App** | Standalone internal testing dashboard directly utilizing `/core` | [`streamlit_app/app.py`](streamlit_app/app.py) | Complete |
| **D12: Modern React Frontend** | Production UI (Vite + Tailwind + Lucide + Recharts) for fleet selection, Pareto explorer & what-if diagnostics | [`frontend/src/App.jsx`](frontend/src/App.jsx) | Complete |

---

## Mathematical Formulation

### 1. Admiralty Propulsion Physics (Fuel Prediction)

$$\text{Fuel Consumption (Tons)} = k \cdot \text{DWT}^{0.6} \cdot v^3 \cdot d \cdot f_{\text{weather}} \cdot f_{\text{draft}} \cdot \left(\frac{\text{LHV}_{\text{HFO}}}{\text{LHV}_{\text{fuel}}}\right)$$

Where:
* $k = 2.4 \times 10^{-8}$ (Admiralty hull coefficient)
* $\text{DWT}$: Deadweight tonnage of vessel
* $v$: Speed Over Ground (knots)
* $d$: Voyage distance (nautical miles)
* $f_{\text{weather}} = 1.0 + 0.05 \cdot \text{Beaufort} + 0.02 \cdot H_s$ (Sea state penalty)
* $f_{\text{draft}} = 0.75 + 0.25 \cdot \left(\frac{\text{Draft}}{\text{Draft}_{\max}}\right)$

### 2. Alternative Fuel Emission & Energy Factors

| Fuel Type | LHV ($\text{MJ/kg}$) | Energy Factor | Emission Factor ($\text{kg CO}_2\text{-eq/MJ}$) | GHG Reduction vs HFO | Bunker Price ($\text{USD/t}$) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **HFO** | 40.2 | 1.00 | 0.085 | 0.0% | $620 |
| **LNG** | 49.0 | 0.60 | 0.065 | 23.5% | $780 |
| **Green Methanol** | 19.9 | 0.50 | 0.015 | 82.3% | $950 |
| **Green Ammonia** | 18.6 | 0.40 | 0.005 | 94.1% | $1,100 |
| **Liquid Hydrogen** | 120.0 | 0.25 | 0.003 | 96.5% | $2,800 |

### 3. Multi-Objective Fleet Formulation

$$\min Z_1 = \sum_{v \in V} \left( C_v^{\text{charter}} \cdot T_v + C_v^{\text{maint}} \cdot T_v + C_f^{\text{fuel}} \cdot F_v(s_v) + C_{\text{shore}} \cdot E_v^{\text{grid}} \right)$$

$$\min Z_2 = \sum_{v \in V} \left( \text{EF}_f \cdot F_v(s_v) \cdot \text{LHV}_f - \Delta_{\text{shore}} \cdot E_v^{\text{grid}} \right)$$

**Subject to Constraints:**

1. **Cargo Demand Satisfaction**:

$$\sum_{v \in V} x_v \cdot \text{Capacity}_v \ge D_{\text{cargo}}$$

2. **Speed Limits**:

$$s_v^{\min} \le s_v \le s_v^{\max}$$

3. **IMO CII Compliance**:

$$\frac{\sum \text{CO}_{2,v} \cdot 10^6}{\sum \text{DWT}_v \cdot d_v} \le \text{CII}_{\text{target}}$$


### 4. Quantum-Inspired Evolutionary Algorithm (QIEA)

* **Q-bit Chromosome Representation**:

$$\mathbf{q}_j = \begin{bmatrix} \alpha_j \\ \beta_j \end{bmatrix} = \begin{bmatrix} \cos(\theta_j) \\ \sin(\theta_j) \end{bmatrix}, \quad |\alpha_j|^2 + |\beta_j|^2 = 1$$

* **Probabilistic Collapse**:

$$P(x_j = 1) = \sin^2(\theta_j), \quad P(x_j = 0) = \cos^2(\theta_j)$$

* **Quantum Rotation Gate**:

$$\begin{bmatrix} \alpha'_j \\ \beta'_j \end{bmatrix} = \begin{bmatrix} \cos(\Delta\theta_j) & -\sin(\Delta\theta_j) \\ \sin(\Delta\theta_j) & \cos(\Delta\theta_j) \end{bmatrix} \begin{bmatrix} \alpha_j \\ \beta_j \end{bmatrix}$$

where $\Delta\theta_j = s(\alpha_j, \beta_j) \cdot \theta_0$ dynamically updates phase towards non-dominated Pareto leaders.

---

## Repository Structure

```
qifc-sih-2026/
├── backend/                        # Production FastAPI REST Microservice
│   ├── __init__.py
│   └── app.py                      # REST Endpoints: /predict, /optimize, /benchmark, etc.
├── core/                           # Shared Single Source of Truth
│   ├── __init__.py
│   ├── maritime_models.py          # IMO CII, fuel properties, fleet schemas
│   ├── data_synthesizer.py         # Physics-based synthetic voyage generator (5,000 records)
│   ├── fuel_predictor.py           # CatBoost / HistGradientBoosting regressor engine & inference
│   ├── pareto.py                   # Shared Pareto non-dominated sorting & response builder
│   ├── qiea_optimizer.py           # Pure NumPy Quantum-Inspired Evolutionary Algorithm
│   ├── nsga2_optimizer.py          # Classical NSGA-II baseline optimizer
│   ├── ports_data.py               # World ports (13,275+ UN/LOCODE + NGA WPI) & Haversine helper
│   ├── sea_router.py               # searoute + Shapely sea routing, Nominatim geocode, OSRM road legs
│   ├── map_renderer.py             # Leaflet + MarkerCluster + Fuse.js 2D map renderer for Streamlit
│   └── benchmark.py                # Hypervolume, spacing, and convergence benchmarking
├── streamlit_app/                  # Standalone Streamlit Dashboard (Internal Testing)
│   ├── __init__.py
│   ├── app.py                      # Streamlit entry point (calls core directly)
│   ├── tab_optimizer.py            # Tab 1: Quantum Fleet Optimizer & Pareto Explorer
│   ├── tab_scenarios.py            # Tab 2: Alternative Fuels & Green Corridors
│   ├── tab_benchmark.py            # Tab 3: Adversarial QIEA vs NSGA-II Benchmarks
│   └── tab_predictor.py            # Tab 4: AI Predictor & What-if UI
├── frontend/                       # Modern React Frontend (Vite + Tailwind + Recharts)
│   ├── src/
│   │   ├── api/client.js           # Axios API client connecting to FastAPI backend
│   │   ├── components/             # Reusable UI (Navbar, StatCard, CIIGauge, etc.)
│   │   ├── pages/                  # Views: Overview, Predictor, Optimizer, Scenarios, Benchmark
│   │   ├── App.jsx
│   │   └── index.css               # Maritime dark theme styles
│   ├── package.json
│   └── vite.config.js
├── datasets/                       # Real maritime datasets
│   ├── ship_fuel_efficiency.csv    # 1,440 real voyage records across 120 vessels
│   └── methane-emissions.csv       # IMO/OWID shipping emissions reference
├── data/
│   ├── synthetic_voyages.csv       # Generated 5,000 synthetic physics records
│   └── combined_dataset.csv        # Merged 6,440-row training dataset
├── models/
│   ├── catboost_fuel_model.cbm     # Serialized CatBoost model (test R² = 0.9948)
│   └── model_metadata.json         # Evaluation metrics & feature importance scores
├── tests/
│   ├── test_api.py                 # FastAPI integration tests
│   ├── test_predictor.py           # CatBoost accuracy & confidence tests
│   └── test_qiea.py                # QIEA Q-bit normalization & constraint tests
├── requirements.txt                # Python backend dependencies
└── README.md                       # Comprehensive documentation
```

---

## Quick-Start Installation & Execution

### One-click start (Windows)
Double-click **`start-project.bat`** in the repo root. On first run it creates `.venv` (Python 3.12)
and installs the npm packages; after that it starts all four services and opens the browser:

| Service | URL |
|---|---|
| Main frontend (`frontend-v2/`, demo UI) | http://localhost:5174 |
| Classic React frontend (`frontend/`) | http://localhost:5173 |
| Streamlit console | http://localhost:8501 |
| FastAPI backend + docs | http://localhost:8000/docs |

Close the four "QIFC" windows to stop everything. The manual steps below do the same by hand.

**No Node.js, or Vite blocked (e.g. by Windows Application Control)?** The backend also serves a
pre-built copy of the main frontend (`frontend-v2/dist`) at **http://localhost:8000**. The launcher
falls back to it automatically; by hand, just start the backend and open that URL. After changing
anything in `frontend-v2/src`, rebuild it with `cd frontend-v2 && npx vite build` and commit `dist/`.

### 1. Prerequisites & Virtual Environment
```bash
# Clone the repository
git clone https://github.com/Fjinna-Lyra/qifc-sih-2026.git
cd qifc-sih-2026

# Create and activate python virtual environment (Python 3.10+)
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install Python backend dependencies
pip install -r requirements.txt
```

### 2. Run Automated Test Suite
```bash
python -m pytest tests/ -v
```

### 3. Launch the Backend REST API (FastAPI)
```bash
python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```
*Access interactive Swagger UI API Docs at `http://localhost:8000/docs`.*

### 4. Launch the React Frontend (Vite)
```bash
cd frontend
npm install
npm run dev
```
*Access the React UI at `http://localhost:5173`.*

### 5. Launch the Streamlit Testing Dashboard (Optional / Fallback)
```bash
streamlit run streamlit_app/app.py
```
*Access the Streamlit app at `http://localhost:8501`.*

---

## API Reference & Example Requests

### 1. Predict Voyage Fuel & Emissions (`POST /predict-fuel`)
```bash
curl -X POST "http://localhost:8000/predict-fuel" \
  -H "Content-Type: application/json" \
  -d '{
    "vessel_name": "CPS Triton",
    "vessel_type": "Container Ship (Feeder)",
    "dwt": 22000.0,
    "speed_knots": 16.0,
    "distance_nm": 2450.0,
    "fuel_type": "Methanol",
    "weather_condition": "Moderate",
    "wave_height_m": 2.2,
    "wind_speed_knots": 18.0
  }'
```

### 2. Quantum Multi-Objective Optimization (`POST /optimize-fleet`)
```bash
curl -X POST "http://localhost:8000/optimize-fleet" \
  -H "Content-Type: application/json" \
  -d '{
    "cargo_demand_tons": 65000.0,
    "route_id": "R-01",
    "allowed_fuels": ["HFO", "LNG", "Methanol", "Ammonia", "Hydrogen"],
    "enable_shore_power": true,
    "algorithm": "QIEA",
    "pop_size": 30,
    "generations": 35
  }'.
```

---

## Global Seaports Map & Sea Route Planner

- **Data Sources**: Built strictly from `datasets/un_locode.csv` (UN/LOCODE function code `1` seaports) and `datasets/world_port_index/WPI.dbf` (NGA World Port Index, preferred coordinates & harbor sizes) via `python scripts/build_ports.py` (**13,275 seaports**, **247 main ports**).
- **Sea Routing (`GET /api/route?from=CNSHA&to=NLRTM`)**: Uses `searoute` (Marnet network) with approach-segment snapping (`append_orig_dest=True`), `shapely` path simplification, canal/strait avoidance (`avoid_suez`, `avoid_panama`, `avoid_malacca`), bounding-box strait detection, and SQLite route caching (`data/route_cache.db`).
- **Door-to-Door Shipment Planner**: Uses OpenStreetMap **Nominatim** (`GET /api/geocode`, debounced & cached), **OSRM** (`GET /api/road-route`) for truck legs + optional rail speed estimate, and Leaflet + MarkerCluster + Fuse.js for 2-tap port selection and animated route playback.
- **Route Accuracy Validation**: Run `python scripts/validate_routes.py` to compare computed nautical miles against published reference port pairs.

---

## QPSO, Hybrid QIEA-QPSO & Carbon Tax Crossover

- **QPSO (`core/qpso_optimizer.py`)**: Pure NumPy Quantum-Behaved Particle Swarm Optimizer using $\delta$-potential well dynamics (`mbest = mean(pbest)`, `alpha` linearly decreasing `1.0 -> 0.5`) and random-key binary decoding into the shared fleet evaluator.
- **Hybrid QIEA-QPSO (`core/hybrid_optimizer.py`)**: Two-phase optimizer running QIEA exploration for `split_ratio` of the budget (default 50%) and seeding QPSO refinement with QIEA's Pareto elites for the remaining budget. *(QIEA, QPSO, and the hybrid are quantum-inspired classical algorithms, not quantum hardware.)*
- **Carbon Tax & Green-Fuel Crossover (`core/carbon_economics.py`)**: Adds `carbon_cost = tax * CO2_emitted_tonnes` uniformly across Optimizer, Benchmark, and cost tables, and plots break-even carbon tax points $\text{tax}^* = (\text{Cost}_{\text{green}} - \text{Cost}_{\text{conv}}) / (\text{CO}_{2,\text{conv}} - \text{CO}_{2,\text{green}})$ for the selected route distance.
