const ADMIRALTY_COEFF = 2.4e-8;
const HFO_LHV_MJ_KG = 40.2;

/**
 * Estimates voyage fuel consumption (metric tons) and lifecycle GHG emissions (tons CO2-eq)
 * using the Admiralty propulsion cubic speed law and fuel energy density scaling.
 */
export function estimateVoyageFuelAndGhg({
  dwt,
  speedKnots,
  distanceNm,
  weatherFactor = 1.05,
  lhvMjPerKg = HFO_LHV_MJ_KG,
  emissionFactorMj = 0.085,
}) {
  const baseHFO =
    ADMIRALTY_COEFF *
    Math.pow(dwt, 0.6) *
    Math.pow(speedKnots, 3.0) *
    distanceNm *
    weatherFactor;
  const lhvRatio = HFO_LHV_MJ_KG / lhvMjPerKg;
  const fuelTons = baseHFO * lhvRatio;
  const energyMJ = fuelTons * 1000 * lhvMjPerKg;
  const ghgTons = (energyMJ * emissionFactorMj) / 1000.0;
  return { fuelTons, ghgTons };
}
