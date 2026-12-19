import { useCallback, useEffect, useState } from 'react';
import { api, ENGINES, fmt, FUEL_COLORS } from '../api.js';
import Frontier from '../components/Frontier.jsx';
import { Count, GenTicker, Range, Seg } from '../components/ui.jsx';

let lastRun = null; // survive chapter switches

const pctChange = (a, b) => Math.round(((a - b) / b) * 100);
const list = (xs) => (xs.length <= 1 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);

// Plain-language summary of one optimiser run, written from its own Pareto front.
function summarise(res, front, cheapest, cleanest, cargo, routeName) {
  const engine = res.algorithm_used.split(' ')[0];
  if (!front.length) return 'No plan can move this cargo with these fuels. Allow more fuels or lower the cargo.';
  const head = `${engine} found ${front.length} plan${front.length > 1 ? 's' : ''} that move ${fmt.t(cargo / 1000, 0)}k t on ${routeName}${res.tax ? `, with a $${res.tax}/t carbon tax included in cost` : ''}.`;
  if (front.length === 1) return `${head} Only one plan is possible, so there is no trade-off to choose.`;
  const out = [head];
  out.push(`The cheapest costs ${fmt.usdK(cheapest.total_cost_usd)} and emits ${fmt.t(cheapest.total_ghg_emissions_tons, 0)} t CO₂e; the cleanest cuts that by ${-pctChange(cleanest.total_ghg_emissions_tons, cheapest.total_ghg_emissions_tons)}% for ${pctChange(cleanest.total_cost_usd, cheapest.total_cost_usd)}% more money.`);
  const bal = front[res.balanced];
  if (bal && bal !== cheapest && bal !== cleanest) {
    const mix = {};
    bal.deployed_vessels.forEach((v) => { mix[v.fuel_type] = (mix[v.fuel_type] || 0) + 1; });
    const n = bal.deployed_vessels.length;
    const kinds = Object.entries(mix);
    const ships = kinds.length === 1
      ? (n === 1 ? `1 ship on ${kinds[0][0]}` : `${n} ships, all on ${kinds[0][0]}`)
      : `${n} ships (${list(kinds.map(([f, k]) => `${k} on ${f}`))})`;
    out.push(`Recommended: the balanced plan cuts CO₂e by ${-pctChange(bal.total_ghg_emissions_tons, cheapest.total_ghg_emissions_tons)}% for ${pctChange(bal.total_cost_usd, cheapest.total_cost_usd)}% more, CII grade ${bal.fleet_cii_rating}, using ${ships}.`);
  }
  return out.join(' ');
}

export default function Fleet({ data, setError, liveVoyage }) {
  const { routes, fuels, benchmarks } = data;
  const presets = benchmarks?.carbon_pricing?.presets || [];
  const [cargo, setCargo] = useState(lastRun?.cargo ?? 65000);
  const [routeId, setRouteId] = useState(lastRun?.routeId ?? 'R-01');
  const [algo, setAlgo] = useState(lastRun?.algo ?? 'QIEA');
  const [tax, setTax] = useState(lastRun?.tax ?? 0);
  const [allowed, setAllowed] = useState(lastRun?.allowed ?? Object.keys(fuels));
  const [res, setRes] = useState(lastRun?.res ?? null);
  const [sel, setSel] = useState(lastRun?.sel ?? null);
  const [running, setRunning] = useState(false);
  const gens = 40;

  const run = useCallback(async () => {
    setRunning(true);
    try {
      const t0 = performance.now();
      const body = { cargo_demand_tons: cargo, route_id: routeId === 'LIVE_VOYAGE' ? 'R-01' : routeId, algorithm: algo, allowed_fuels: allowed, carbon_tax_per_ton: tax, generations: gens, pop_size: 30 };
      if (routeId === 'LIVE_VOYAGE' && liveVoyage) {
        body.custom_origin = liveVoyage.origin;
        body.custom_destination = liveVoyage.destination;
        body.custom_distance_nm = liveVoyage.distance_nm;
        body.custom_weather_factor = liveVoyage.weather_factor;
      }
      const r = await api.optimize(body);
      // let the evolution ticker play out — the result itself is not altered
      await new Promise((ok) => setTimeout(ok, Math.max(0, 1100 - (performance.now() - t0))));
      const front = [...r.pareto_front].sort((a, b) => a.total_cost_usd - b.total_cost_usd);
      const bal = front.findIndex((s) => s.total_cost_usd === r.best_compromise_solution.total_cost_usd && s.total_ghg_emissions_tons === r.best_compromise_solution.total_ghg_emissions_tons);
      const out = { ...r, front, tax, cargo, routeId, balanced: bal < 0 ? 0 : bal };
      setRes(out);
      setSel(out.balanced);
      lastRun = { cargo, routeId, algo, tax, allowed, res: out, sel: out.balanced };
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [cargo, routeId, algo, tax, allowed, setError, liveVoyage]);

  useEffect(() => { if (!res) run(); /* first visit */ }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (lastRun) lastRun.sel = sel; }, [sel]);

  const front = res?.front || [];
  const plan = sel != null ? front[sel] : null;
  const cheapest = front[0];
  const cleanest = front.length ? front.reduce((a, b) => (b.total_ghg_emissions_tons < a.total_ghg_emissions_tons ? b : a)) : null;

  const exportPlan = () => {
    if (!plan) return;
    const blob = new Blob([JSON.stringify({ route: routes[routeId]?.name, cargo_tons: cargo, algorithm: res.algorithm_used, plan }, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `qifc-plan-${routeId}-${Math.round(cargo / 1000)}kt.json`;
    a.click();
  };

  return (
    <section className="chapter" style={{ paddingTop: 92 }}>
      <div className="chapter-enter" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 40, flexWrap: 'wrap' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
            <div className="eyebrow">03 — Fleet</div>
            <span className="label">You choose the trade-off</span>
          </div>
          <h2 className="h2" style={{ marginTop: 10, fontSize: 'clamp(26px, 2.5vw, 38px)' }}>
            {front.length ? <><Count value={front.length} /> ways to move {fmt.t(cargo / 1000, 0)}k tonnes.</> : 'Find the frontier.'}
          </h2>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 22 }}>
          <GenTicker running={running} total={gens} />
          {!running && res && <span className="label">{res.algorithm_used.split(' ')[0]} · {res.execution_time_seconds}s · {front.length} non-dominated plans</span>}
        </div>
      </div>

      {/* run summary */}
      <div className="panel chapter-enter" style={{ marginTop: 14, padding: '10px 18px', display: 'grid', gridTemplateColumns: 'auto 1fr', gap: 14, alignItems: 'baseline' }}>
        <span className="sticker" style={{ alignSelf: 'start' }}>{running ? 'EVOLVING' : 'SUMMARY'}</span>
        <div style={{ fontSize: 14, lineHeight: 1.5, color: 'var(--ink)' }}>
          {running ? 'Searching fleet deployments…' : res ? summarise(res, front, cheapest, cleanest, res.cargo ?? cargo, res.routeId === 'LIVE_VOYAGE' && liveVoyage ? `${liveVoyage.origin} → ${liveVoyage.destination} (wf ${liveVoyage.weather_factor}×)` : (routes[res.routeId ?? routeId]?.name ?? routeId)) : 'Press Engage to run the optimiser.'}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(320px, 380px)', gap: 26, marginTop: 14 }}>
        <div className="chapter-enter" style={{ display: 'grid', gap: 18 }}>
          {/* controls strip */}
          <div className="panel" style={{ display: 'grid', gridTemplateColumns: '1.1fr 1.3fr auto', gap: '18px 30px', alignItems: 'end', padding: 22 }}>
            <Range label="Cargo demand" value={cargo} min={10000} max={150000} step={5000} onChange={setCargo} format={(v) => `${v.toLocaleString()} t`} />
            <label className="field">
              <span className="label">Corridor</span>
              <select className="select" value={routeId} onChange={(e) => setRouteId(e.target.value)}>
                {liveVoyage && <option value="LIVE_VOYAGE">LIVE · {liveVoyage.origin} → {liveVoyage.destination} · {Math.round(liveVoyage.distance_nm).toLocaleString()} nm ({liveVoyage.weather_factor}×)</option>}
                {Object.entries(routes).map(([k, r]) => <option key={k} value={k}>{r.name} · {r.distance_nm.toLocaleString()} nm</option>)}
              </select>
            </label>
            <button className="btn solid" disabled={running || !allowed.length} onClick={run}>{running ? 'Evolving' : 'Engage'} <span className="arrow">→</span></button>
            <div className="field" style={{ gridColumn: '1 / 3' }}>
              <span className="label">Permitted fuels</span>
              <div className="chips">
                {Object.keys(fuels).map((f) => {
                  const on = allowed.includes(f);
                  return (
                    <button key={f} type="button" className={`chip ${on ? 'on' : ''}`} style={{ '--c': FUEL_COLORS[f] }}
                      onClick={() => setAllowed(on ? allowed.filter((x) => x !== f) : [...allowed, f])}>
                      <i />{f}
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="field">
              <span className="label">Engine</span>
              <Seg options={ENGINES.map((e) => ({ value: e.algo, label: e.label }))} value={algo} onChange={setAlgo} />
            </div>
            <div style={{ gridColumn: '1 / 3' }}>
              <Range label="Carbon tax" value={tax} min={0} max={300} step={10} onChange={setTax} format={(v) => (v ? `$${v} / t CO₂ · added to cost` : 'none')} />
              {presets.length > 0 && (
                <div className="chips" style={{ marginTop: 8 }}>
                  {presets.map((p) => (
                    <button key={p.id} type="button" className={`chip ${tax === p.usd_per_ton_co2 ? 'on' : ''}`} style={{ '--c': 'var(--amber)' }}
                      title={p.description} onClick={() => setTax(p.usd_per_ton_co2)}>
                      <i />{p.label.replace(/\s*\(.*?\)/, '')} (${p.usd_per_ton_co2})
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* frontier */}
          <div className={`panel ${running ? 'scan' : ''}`} style={{ paddingBottom: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
              <span className="label">Pareto frontier · click a plan</span>
              <span className="label"><span style={{ color: 'var(--sun)' }}>●</span> balanced plan &nbsp; <span className="signal">●</span> trade-off option</span>
            </div>
            {front.length ? (
              <Frontier
                series={[{ key: 'front', color: '#5cf2e6', points: front.map((s) => ({ x: s.total_cost_usd, y: s.total_ghg_emissions_tons })) }]}
                selected={sel}
                highlight={res.balanced}
                onSelect={setSel}
                xFmt={fmt.usdK}
                yFmt={(v) => fmt.t(v, 0)}
                height={Math.max(250, Math.min(380, window.innerHeight - 620))}
              />
            ) : (
              <div style={{ height: 280, display: 'grid', placeItems: 'center' }} className="label">{running ? 'Searching deployment space…' : 'No feasible plan for these settings'}</div>
            )}
          </div>
        </div>

        {/* selected plan */}
        <aside className="chapter-enter">
          <div className="panel" key={sel} style={{ minHeight: '100%' }}>
            {plan ? (
              <div className="reveal">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className={sel === res.balanced ? 'eyebrow' : 'eyebrow cyan'}>
                    {sel === res.balanced ? '◉ Balanced plan' : `Plan ${sel + 1} of ${front.length}`}
                  </span>
                  <span className="sticker">CII {plan.fleet_cii_rating}</span>
                </div>
                <div className="stat" style={{ marginTop: 24 }}>
                  <span className="label">Voyage cost{res.tax ? ` · incl. $${res.tax}/t carbon tax` : ''}</span>
                  <div className="num"><Count value={plan.total_cost_usd} prefix="$" /></div>
                  <div className="sub">{cheapest && plan !== cheapest ? `${fmt.pct(((plan.total_cost_usd - cheapest.total_cost_usd) / cheapest.total_cost_usd) * 100, 1)} vs cheapest plan` : 'cheapest plan on the frontier'}</div>
                </div>
                <div className="stat" style={{ marginTop: 26 }}>
                  <span className="label">CO₂e emitted</span>
                  <div className="num signal"><Count value={plan.total_ghg_emissions_tons} decimals={1} /><span className="unit">T</span></div>
                  <div className="sub">{cheapest && plan !== cheapest ? `${fmt.pct(((plan.total_ghg_emissions_tons - cheapest.total_ghg_emissions_tons) / cheapest.total_ghg_emissions_tons) * 100, 0)} vs cheapest plan` : cleanest ? `cleanest option: ${fmt.t(cleanest.total_ghg_emissions_tons)} t` : ''}</div>
                </div>
                <div className="rule" />
                <div className="label" style={{ marginBottom: 14 }}>Deployment · {plan.deployed_vessels.length} vessel{plan.deployed_vessels.length > 1 ? 's' : ''} · {plan.demand_satisfied_pct}% of demand</div>
                {plan.deployed_vessels.map((v) => (
                  <div key={v.vessel_id} style={{ padding: '14px 0', borderTop: '1px solid var(--line)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                      <span style={{ fontSize: 15 }}>{v.vessel_name}</span>
                      <span className="mono" style={{ fontSize: 11, color: FUEL_COLORS[v.fuel_type], letterSpacing: '0.14em' }}>● {v.fuel_type.toUpperCase()}</span>
                    </div>
                    <div className="mono muted" style={{ fontSize: 11, marginTop: 6, letterSpacing: '0.05em' }}>
                      {v.speed_knots} kn · {v.voyage_days} d · {fmt.t(v.fuel_consumption_tons)} t fuel · {fmt.t(v.ghg_emissions_tons)} t CO₂e{v.shore_power_used ? ' · shore power' : ''}
                    </div>
                  </div>
                ))}
                <button className="btn ghost" style={{ marginTop: 24, width: '100%', justifyContent: 'center' }} onClick={exportPlan}>Export plan · JSON</button>
              </div>
            ) : (
              <div className="label">Run the optimiser to see plans.</div>
            )}
          </div>
        </aside>
      </div>
    </section>
  );
}
