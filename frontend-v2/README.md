# QIFC — Main frontend (v2)

A presentation-grade UI for the QIFC backend: a persistent 3D holographic globe,
a live boot sequence, and five chapters, each with one idea per screen.

| Key | Chapter | What it shows (all live from the API) |
|-----|---------|----------------------------------------|
| 1 | Mission | Headline result: balanced QIEA plan vs HFO-only baseline (`/optimize` ×2) |
| 2 | Voyage  | Sea route drawn on the globe (`/api/route`) + CatBoost prediction and speed sweep (`/predict`, `/batch-predict`) |
| 3 | Fleet   | Pareto frontier; click any plan to see its deployment; export JSON (`/optimize`) |
| 4 | Fuels   | Same voyage priced on all five fuels (`/fuels`, `/batch-predict`) |
| 5 | Proof   | QIEA vs NSGA-II race, scored per metric, fronts overlaid (`/benchmark`) |

Navigate with the dock, the ← → keys, or the 1–5 keys.

## Run

```bash
# backend (from repo root)
uvicorn backend.app:app --port 8000

# frontend
cd frontend-v2
npm install
npm run dev        # http://localhost:5174
```

Set `VITE_API_BASE_URL` if the backend isn't at `http://localhost:8000`.
Fonts and the globe's country data are bundled, so it runs without internet
(apart from the backend's own geocoding endpoints, which this UI doesn't use).
