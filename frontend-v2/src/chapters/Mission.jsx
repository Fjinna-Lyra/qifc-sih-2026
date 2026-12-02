import { useEffect, useState } from 'react';
import { api, fmt } from '../api.js';
import { Count } from '../components/ui.jsx';

let impactCache = null;

// Live headline: balanced QIEA plan (all fuels) vs today's practice (HFO only, cheapest plan).
async function loadImpact() {
  if (impactCache) return impactCache;
  const base = { cargo_demand_tons: 65000, route_id: 'R-01', algorithm: 'QIEA', generations: 40, pop_size: 30 };
  const [green, hfo] = await Promise.all([
    api.optimize(base),
    api.optimize({ ...base, allowed_fuels: ['HFO'] }),
  ]);
  const baseline = [...hfo.pareto_front].sort((a, b) => a.total_cost_usd - b.total_cost_usd)[0];
  const plan = green.best_compromise_solution;
  impactCache = {
    co2: ((plan.total_ghg_emissions_tons - baseline.total_ghg_emissions_tons) / baseline.total_ghg_emissions_tons) * 100,
    cost: ((plan.total_cost_usd - baseline.total_cost_usd) / baseline.total_cost_usd) * 100,
    savedT: baseline.total_ghg_emissions_tons - plan.total_ghg_emissions_tons,
    grade: plan.fleet_cii_rating,
    plan, baseline,
  };
  return impactCache;
}

export default function Mission({ data, go, setError, online = true }) {
  const [impact, setImpact] = useState(impactCache);
  useEffect(() => {
    if (!data.health) return;
    loadImpact().then(setImpact).catch((e) => setError(e.message));
  }, [data.health, setError]);

  return (
    <section className="chapter chapter-enter" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'center', paddingTop: 96, paddingBottom: 110 }}>
      <div className="eyebrow" style={{ marginBottom: 22 }}>⚓ Maritime decarbonisation · Smart India Hackathon 2026</div>

      <h1 className="display" style={{ maxWidth: 900 }}>
        Greener fleets.<br />
        Cheaper voyages.<br />
        <em>Same cargo.</em>
      </h1>

      <p className="lede" style={{ marginTop: 26 }}>
        QIFC predicts each voyage's fuel burn with a CatBoost model, then a quantum-inspired
        evolutionary optimiser searches fleet deployments for the plans that cut CO₂ without
        breaking the budget.
      </p>

      <div style={{ display: 'flex', gap: 16, marginTop: 30, flexWrap: 'wrap' }}>
        <button className="btn solid" onClick={() => go(1)}>Plan a voyage <span className="arrow">→</span></button>
        <button className="btn sun" onClick={() => go(2)}>Run the optimiser ✦</button>
      </div>

      <div style={{ marginTop: '4.5vh', maxWidth: 820 }}>
        <div className="label" style={{ marginBottom: 18, display: 'flex', alignItems: 'center', gap: 12 }}>
          <span className="sticker">● LIVE</span> JNPT → Singapore · 65,000 t · balanced plan vs HFO-only baseline
        </div>
        <div className="stat-row" style={{ gridTemplateColumns: 'repeat(3, minmax(150px, 1fr))', gap: 18 }}>
          <div className="stat stat-card">
            <span className="label">CO₂e per voyage</span>
            <div className="num signal" style={{ fontSize: 'clamp(40px, 3.8vw, 62px)' }}>
              {impact ? <Count value={impact.co2} decimals={0} suffix="%" /> : <span className="blink muted">···</span>}
            </div>
            <div className="sub">{impact ? `${fmt.t(impact.savedT, 0)} t avoided` : (data.health ? 'computing' : 'backend offline')}</div>
          </div>
          <div className="stat stat-card">
            <span className="label">Voyage cost</span>
            <div className="num" style={{ fontSize: 'clamp(40px, 3.8vw, 62px)' }}>
              {impact ? <Count value={impact.cost} decimals={1} prefix={impact.cost > 0 ? '+' : ''} suffix="%" /> : <span className="blink muted">···</span>}
            </div>
            <div className="sub">{impact ? `${fmt.usd(impact.baseline.total_cost_usd)} → ${fmt.usd(impact.plan.total_cost_usd)}` : (data.health ? 'computing' : 'backend offline')}</div>
          </div>
          <div className="stat stat-card">
            <span className="label">IMO CII rating</span>
            <div className="num" style={{ fontSize: 'clamp(40px, 3.8vw, 62px)' }}><span className="signal">{impact?.grade ?? '—'}</span></div>
            <div className="sub">MEPC.337(76) · 2026 reference</div>
          </div>
        </div>
      </div>
    </section>
  );
}
