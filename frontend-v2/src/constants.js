// The 5 catalogue corridors in core/maritime_models.py mapped to UN/LOCODEs
// so they can be drawn on the globe and routed with /api/route.
export const CORRIDOR_PORTS = {
  'R-01': ['INNSA', 'SGSIN'], // JNPT Mumbai -> Singapore
  'R-02': ['INMAA', 'LKCMB'], // Chennai -> Colombo
  'R-03': ['INVTZ', 'BDCGP'], // Visakhapatnam -> Chittagong
  'R-04': ['INCOK', 'AEQWE'], // Kochi -> Jebel Ali
  'R-05': ['INIXY', 'OMRAY'], // Kandla -> Salalah (Raysut)
};

export const CHAPTERS = [
  { id: 'mission', label: 'Mission' },
  { id: 'voyage', label: 'Voyage' },
  { id: 'fleet', label: 'Fleet' },
  { id: 'fuels', label: 'Fuels' },
  { id: 'proof', label: 'Proof' },
];

// Camera framing per chapter (lat, lng, altitude)
export const CAMERA = {
  mission: { lat: 14, lng: 74, altitude: 2.25 },
  voyage: { lat: 12, lng: 80, altitude: 1.55 },
  fleet: { lat: 8, lng: 80, altitude: 2.6 },
  fuels: { lat: 20, lng: 60, altitude: 2.9 },
  proof: { lat: 5, lng: 95, altitude: 2.7 },
};
