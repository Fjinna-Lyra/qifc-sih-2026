import axios from 'axios';

// Backend API Base URL (defaults to http://localhost:8000, or proxy /api)
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 45000, // 45s for evolutionary simulations
});

export const api = {
  // System Health & Catalog
  getHealth: async () => {
    const res = await apiClient.get('/health');
    return res.data;
  },
  getFuels: async () => {
    const res = await apiClient.get('/fuels');
    return res.data;
  },
  getVessels: async () => {
    const res = await apiClient.get('/vessels');
    return res.data;
  },
  getRoutes: async () => {
    const res = await apiClient.get('/routes');
    return res.data;
  },
  getPorts: async () => {
    const res = await apiClient.get('/ports');
    return res.data;
  },
  getPortConnections: async () => {
    const res = await apiClient.get('/port-connections');
    return res.data;
  },

  // Module 1: AI Fuel Predictor
  predictFuel: async (payload) => {
    const res = await apiClient.post('/predict', payload);
    return res.data;
  },
  batchPredict: async (voyages) => {
    const res = await apiClient.post('/batch-predict', { voyages });
    return res.data;
  },

  // Module 2: Fleet Optimization (QIEA / NSGA-II)
  optimizeFleet: async (payload) => {
    const res = await apiClient.post('/optimize', payload);
    return res.data;
  },

  // Module 3: Adversarial Benchmarking
  runBenchmark: async (payload) => {
    const res = await apiClient.post('/benchmark', payload);
    return res.data;
  },

  // Module 4: IMO CII Evaluation
  evaluateCII: async (payload) => {
    const res = await apiClient.post('/cii-evaluate', payload);
    return res.data;
  },

  // Sea Route & Door-to-Door Shipment Planner
  getSeaRoute: async ({ from, to, speedKnots = 14, avoidSuez = false, avoidPanama = false, avoidMalacca = false }) => {
    const res = await apiClient.get('/api/route', {
      params: {
        from,
        to,
        speed_knots: speedKnots,
        avoid_suez: avoidSuez,
        avoid_panama: avoidPanama,
        avoid_malacca: avoidMalacca,
      },
    });
    return res.data;
  },
  geocodeAddress: async (q) => {
    const res = await apiClient.get('/api/geocode', { params: { q } });
    return res.data;
  },
  getNearestPort: async (lat, lng) => {
    const res = await apiClient.get('/api/nearest-port', { params: { lat, lng } });
    return res.data;
  },
  getRoadRoute: async ({ fromLat, fromLng, toLat, toLng, includeRail = false }) => {
    const res = await apiClient.get('/api/road-route', {
      params: {
        from_lat: fromLat,
        from_lng: fromLng,
        to_lat: toLat,
        to_lng: toLng,
        include_rail: includeRail,
      },
    });
    return res.data;
  },
};
