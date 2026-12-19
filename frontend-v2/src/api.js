// Thin fetch client for the FastAPI backend (backend/app.py).
// Same origin when the backend serves the built UI (http://localhost:8000); otherwise talk to :8000.
const BASE = import.meta.env.VITE_API_BASE_URL || (typeof window !== 'undefined' && window.location.port === '8000' ? '' : 'http://localhost:8000');

async function req(path, { method = 'GET', body, params, signal } = {}) {
  const url = new URL(BASE + path, window.location.origin);
  if (params) Object.entries(params).forEach(([k, v]) => v !== undefined && url.searchParams.set(k, v));
  const res = await fetch(url, {
    method,
    signal,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch { /* ignore */ }
    throw new Error(`${res.status} · ${typeof detail === 'string' ? detail : JSON.stringify(detail)}`);
  }
  return res.json();
}

export const api = {
  health: () => req('/health'),
  fuels: () => req('/fuels'),
  vessels: () => req('/vessels'),
  routes: () => req('/routes'),
  ports: () => req('/ports'),
  benchmarks: () => req('/api/benchmarks'),
  metocean: (coords, signal) => req('/api/metocean', { method: 'POST', body: { coords }, signal }),
  predict: (body, signal) => req('/predict', { method: 'POST', body, signal }),
  batchPredict: (voyages, signal) => req('/batch-predict', { method: 'POST', body: { voyages }, signal }),
  optimize: (body) => req('/optimize', { method: 'POST', body }),
  benchmark: (body) => req('/benchmark', { method: 'POST', body }),
  carbonEconomics: (params) => req('/carbon-economics', { params }),
  // avoid = { suez, panama, malacca } booleans; Suez also closes Bab-el-Mandeb on the backend.
  seaRoute: (from, to, speed = 14, avoid = {}) => req('/api/route', {
    params: {
      from, to, speed_knots: speed,
      avoid_suez: !!avoid.suez, avoid_panama: !!avoid.panama, avoid_malacca: !!avoid.malacca,
    },
  }),
};

// One colour per optimiser engine (backend keys).
export const ENGINES = [
  { key: 'qiea', algo: 'QIEA', label: 'QIEA', color: '#5cf2e6' },
  { key: 'nsga2', algo: 'NSGA2', label: 'NSGA-II', color: '#ff8a9a' },
  { key: 'qpso', algo: 'QPSO', label: 'QPSO', color: '#ffd23f' },
  { key: 'hybrid', algo: 'HYBRID', label: 'Hybrid', color: '#b9a4ff' },
];

export const FUEL_COLORS = {
  HFO: '#ff8a4c',
  LNG: '#ffc857',
  Methanol: '#8be9a8',
  Ammonia: '#6fb8ff',
  Hydrogen: '#5cf2e6',
};

export const fmt = {
  usd: (v) => '$' + Math.round(v).toLocaleString('en-US'),
  usdK: (v) => '$' + (v / 1000).toFixed(v >= 100000 ? 0 : 1) + 'k',
  t: (v, d = 1) => Number(v).toLocaleString('en-US', { maximumFractionDigits: d, minimumFractionDigits: d }),
  pct: (v, d = 0) => (v > 0 ? '+' : '') + v.toFixed(d) + '%',
};
