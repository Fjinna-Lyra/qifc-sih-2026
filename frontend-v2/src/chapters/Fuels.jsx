import { useEffect, useState } from 'react';
import { api, fmt, FUEL_COLORS } from '../api.js';
import { Count, Range } from '../components/ui.jsx';

// Remembered across chapter switches: last selection and every voyage already priced.
const priced = new Map();
const CARBON_FILL = '#ff5f6d'; // carbon-tax share of the cost bar
let picked = { laneId: 'R-01', vesselId: null, speed: 14, tax: 100 };

// Carbon tax at which a fuel's voyage costs the same as HFO (same formula as core/carbon_economics.crossover_tax).
// null = never (emits no less than HFO), 0 = already cheaper with no tax.
function breakEven(r, hfo) {
  const dCo2 = hfo.lifecycle_ghg_emissions_tons - r.lifecycle_ghg_emissions_tons;
  if (dCo2 <= 1e-6) return null;
  if (r.fuel_cost_usd <= hfo.fuel_cost_usd) return 0;
  return (r.fuel_cost_usd - hfo.fuel_cost_usd) / dCo2;
}

export default function Fuels({ data, setError }) {
  const { fuels, vessels, routes } = data;
  const names = Object.keys(fuels);
  const [hover, setHover] = useState('LNG');
  const [laneId, setLaneId] = useState(picked.laneId);
  const [vesselId, setVesselId] = useState(picked.vesselId ?? vessels[0]?.vessel_id);
  const [speed, setSpeed] = useState(picked.speed);
  const [tax, setTax] = useState(picked.tax);
  const ship = vessels.find((x) => x.vessel_id === vesselId) || vessels[0];
  const lane = routes[laneId];
  const key = `${laneId}|${ship?.vessel_id}|${speed}`;
  const [voyage, setVoyage] = useState(priced.get(key) || null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { picked = { laneId, vesselId, speed, tax }; }, [laneId, vesselId, speed, tax]);

  // keep speed inside the chosen ship's envelope
  useEffect(() => {
    if (ship) setSpeed((s) => Math.min(ship.max_speed, Math.max(ship.min_speed, s)));
  }, [ship]);

  // Same ship, same lane, same speed, five fuels: all priced by the CatBoost model.
  useEffect(() => {
    if (!ship || !lane) return;
    if (priced.has(key)) { setVoyage(priced.get(key)); return; }
    const ctl = new AbortController();
    const t = setTimeout(() => {
      setLoading(true);
      const base = { vessel_name: ship.vessel_name, vessel_type: ship.vessel_type, dwt: ship.dwt, distance_nm: lane.distance_nm, speed_knots: speed };
      api.batchPredict(names.map((fu) => ({ ...base, fuel_type: fu })), ctl.signal)
        .then((r) => {
          const rows = r.predictions || r.results || r;
          const byFuel = Object.fromEntries(rows.map((row, i) => [names[i], row]));
          priced.set(key, byFuel);
          setVoyage(byFuel);
        })
        .catch((err) => err.name !== 'AbortError' && setError(err.message))
        .finally(() => setLoading(false));
    }, 220);
    return () => { clearTimeout(t); ctl.abort(); };
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  // Carbon economics from the same model numbers the columns show: cost = fuel bill + tax x CO2e.
  const econ = voyage?.HFO
    ? Object.fromEntries(names.map((k) => [k, {
        cost: voyage[k].fuel_cost_usd + tax * voyage[k].lifecycle_ghg_emissions_tons,
        be: k === 'HFO' ? null : breakEven(voyage[k], voyage.HFO),
      }]))
    : null;
  const beats = (k) => econ && k !== 'HFO' && econ[k].cost <= econ.HFO.cost;
  const fitted = (k) => !ship?.fuel_compatibility || ship.fuel_compatibility.includes(k);
  const beLabel = (be) => (be == null
    ? `${hover} saves no CO₂ vs HFO, so no carbon price makes it pay`
    : be === 0
      ? `${hover} is cheaper than HFO even with no carbon tax`
      : `${hover} breaks even with HFO at $${Math.round(be)}/t`);

  // cost bars are drawn including the carbon tax, scaled to the most expensive fuel at the current tax
  const maxCost = econ ? Math.max(...names.map((k) => econ[k].cost)) : 1;
  const maxGhg = voyage ? Math.max(...Object.values(voyage).map((r) => r.lifecycle_ghg_emissions_tons)) : 1;
  const f = fuels[hover];
  const benchFuel = data.benchmarks?.fuel_benchmarks?.fuels?.[hover];
  const v = voyage?.[hover];
  const e = econ?.[hover];

  return (
    <section className="chapter" style={{ paddingTop: 92 }}>
      <div className="chapter-enter" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 24, flexWrap: 'wrap' }}>
      <div style={{ maxWidth: 440 }}>
        <div className="eyebrow">04 — Fuels</div>
        <h2 className="h2" style={{ marginTop: 12, fontSize: 'clamp(28px, 2.9vw, 44px)' }}>Five fuels.<br /><span className="muted">Carbon falls. Price climbs.</span></h2>
        <p className="lede" style={{ marginTop: 12, fontSize: 14 }}>
          {lane?.distance_nm?.toLocaleString()} nm · {ship?.dwt?.toLocaleString()} DWT · {speed} kn. One voyage, priced by the model on every fuel. Hover a column.
          {names.some((n) => !fitted(n)) && <span className="amber"> ⚠ = this ship's engines can't burn that fuel; shown as an estimate if converted.</span>}
          {loading && <span className="signal blink"> · pricing</span>}
        </p>
      </div>
      <div className="panel" style={{ flex: '1 1 640px', maxWidth: 780, padding: '14px 18px', display: 'grid', gridTemplateColumns: 'minmax(0, 1.25fr) minmax(0, 1.25fr) minmax(0, 1fr) minmax(0, 1fr)', gap: '10px 18px', alignItems: 'end' }}>
        <label className="field">
          <span className="label">Lane</span>
          <select className="select" value={laneId} onChange={(ev) => setLaneId(ev.target.value)}>
            {Object.entries(routes).map(([k, r]) => <option key={k} value={k}>{r.name}</option>)}
          </select>
        </label>
        <label className="field">
          <span className="label">Ship</span>
          <select className="select" value={ship?.vessel_id} onChange={(ev) => setVesselId(ev.target.value)}>
            {vessels.map((x) => <option key={x.vessel_id} value={x.vessel_id}>{x.vessel_name} · {(x.dwt / 1000).toFixed(0)}k DWT</option>)}
          </select>
        </label>
        <Range label="Speed" value={speed} min={ship?.min_speed ?? 8} max={ship?.max_speed ?? 22} step={0.5} onChange={setSpeed} format={(x) => `${x.toFixed(1)} kn`} />
        <Range label="Carbon tax" value={tax} min={0} max={600} step={10} onChange={setTax} format={(x) => `$${x} / t CO₂`} />
        <div style={{ gridColumn: '1 / -1' }}>
          {e && (
            <div className="kv" style={{ borderBottom: 'none', paddingBottom: 0 }}>
              <span>{hover}: {fmt.usdK(v.fuel_cost_usd)} fuel + {fmt.usdK(tax * v.lifecycle_ghg_emissions_tons)} carbon</span>
              <span style={{ color: beats(hover) ? 'var(--green)' : 'var(--ink-2)' }}>
                = {fmt.usdK(e.cost)}{hover !== 'HFO' && ` vs HFO ${fmt.usdK(econ.HFO.cost)}`}
              </span>
            </div>
          )}
          <div className="mono muted" style={{ fontSize: 10.5, marginTop: 6, letterSpacing: '0.04em' }}>
            {!econ ? 'Pricing…' : hover === 'HFO'
              ? `${names.filter((n) => beats(n)).length} of ${names.length - 1} alternatives beat HFO at $${tax}/t`
              : beLabel(e.be)}
          </div>
        </div>
      </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(300px, 360px)', gap: 40, marginTop: 16, alignItems: 'start' }}>
        <div className="chapter-enter" style={{ display: 'grid', gridTemplateColumns: `repeat(${names.length}, 1fr)`, gap: 16, height: 'calc(100vh - 470px)', minHeight: 250, maxHeight: '52vh' }}>
          {names.map((n, i) => {
            const r = voyage?.[n];
            const on = hover === n;
            const c = FUEL_COLORS[n];
            const ghgH = r ? (r.lifecycle_ghg_emissions_tons / maxGhg) * 100 : 0;
            const carbon = r ? tax * r.lifecycle_ghg_emissions_tons : 0;
            const totalH = r && econ ? (econ[n].cost / maxCost) * 100 : 0;
            return (
              <button key={n} onMouseEnter={() => setHover(n)} onFocus={() => setHover(n)}
                style={{ position: 'relative', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', borderRadius: 22, border: `2px solid ${on ? c : 'var(--line)'}`, background: on ? 'rgba(12,24,40,0.85)' : 'rgba(12,24,40,0.45)', boxShadow: on ? '0 7px 0 rgba(0,0,0,.45)' : 'none', transform: on ? 'translateY(-6px)' : 'none', transition: 'all .45s var(--bounce)', textAlign: 'left', padding: '0 12px 12px', animation: `rise .9s var(--bounce) ${0.1 + i * 0.08}s both` }}>
                <div style={{ position: 'absolute', top: 16, left: 16, right: 12 }}>
                  <div className="mono" style={{ fontSize: 12, fontWeight: 500, letterSpacing: '0.14em', color: on ? c : 'var(--ink-3)' }}>0{i + 1}</div>
                  <div style={{ fontFamily: 'var(--display)', fontSize: 24, fontWeight: 600, marginTop: 6, color: 'var(--ink)' }}>{n}</div>
                  <div className="mono" style={{ fontSize: 12, marginTop: 6, color: on ? c : 'var(--ink-2)' }}>{fuels[n].ghg_reduction_pct ? `−${fuels[n].ghg_reduction_pct}% CO₂` : 'Baseline'}</div>
                  {econ && (
                    <div className="mono" style={{ fontSize: 12, marginTop: 6, color: 'var(--ink)' }}>{fmt.usdK(econ[n].cost)} <span className="muted">total</span></div>
                  )}
                  {econ && n !== 'HFO' && (
                    <div className="mono" style={{ fontSize: 11, marginTop: 8, color: beats(n) ? 'var(--green)' : 'var(--ink-3)' }}>
                      {beats(n) ? '✓ beats HFO' : econ[n].be == null ? 'no CO₂ saving' : `pays off at $${Math.round(econ[n].be)}/t`}
                    </div>
                  )}
                  {!fitted(n) && (
                    <div className="mono" style={{ fontSize: 10.5, marginTop: 6, color: 'var(--amber)' }} title={`${ship?.vessel_name}'s engines can't burn ${n}. The numbers show what it would cost if the ship were converted.`}>
                      ⚠ ship can't burn this
                    </div>
                  )}
                </div>
                <div style={{ display: 'flex', gap: 6, alignItems: 'flex-end', height: '52%' }}>
                  <div title="CO₂e" style={{ flex: 1, height: `${Math.max(1.5, ghgH)}%`, background: c, borderRadius: '12px 12px 6px 6px', border: '2.5px solid #06121c', boxShadow: '0 4px 0 rgba(0,0,0,.5)', transition: 'height 1.2s var(--bounce)', opacity: on ? 1 : 0.7 }} />
                  {/* cost incl. tax: fuel bill (striped) with the carbon-tax block stacked on top */}
                  <div title={r ? `Fuel ${fmt.usdK(r.fuel_cost_usd)} + carbon ${fmt.usdK(carbon)}` : 'Cost'} style={{ flex: 1, height: `${Math.max(1.5, totalH)}%`, display: 'flex', flexDirection: 'column', borderRadius: '12px 12px 6px 6px', border: '2.5px solid #06121c', overflow: 'hidden', boxShadow: '0 4px 0 rgba(0,0,0,.5)', transition: 'height 1.2s var(--bounce)', opacity: on ? 0.95 : 0.6 }}>
                    <div style={{ flex: `${carbon} 1 0`, background: CARBON_FILL, transition: 'flex-grow 1.2s var(--bounce)' }} />
                    <div style={{ flex: `${r ? r.fuel_cost_usd : 1} 1 0`, background: 'repeating-linear-gradient(135deg, #f4fbff 0 6px, #c9d6dd 6px 12px)', transition: 'flex-grow 1.2s var(--bounce)' }} />
                  </div>
                </div>
              </button>
            );
          })}
        </div>

        <aside className="panel chapter-enter" key={hover}>
          <div className="reveal">
            <div className="eyebrow" style={{ background: FUEL_COLORS[hover], boxShadow: '0 3px 0 rgba(0,0,0,.55)' }}>{f?.name}</div>
            <div className="stat-row" style={{ marginTop: 8, gridTemplateColumns: '1fr 1fr', gap: 20 }}>
              <div className="stat sm"><span className="label">CO₂e · voyage</span><div className="num"><Count value={v?.lifecycle_ghg_emissions_tons} decimals={0} /><span className="unit">T</span></div></div>
              <div className="stat sm"><span className="label">Fuel bill</span><div className="num"><Count value={v ? v.fuel_cost_usd / 1000 : null} decimals={0} prefix="$" suffix="k" /></div></div>
            </div>
            <div className="rule" />
            <div className="kv"><span>Price</span><span className="amber">{fmt.usd(f?.cost_per_ton)} / t{benchFuel?.price_usd_per_ton ? ` (${fmt.usd(benchFuel.price_usd_per_ton.low)}–${fmt.usd(benchFuel.price_usd_per_ton.high)})` : ''}</span></div>
            {benchFuel && <div className="kv"><span>FuelEU WtT + TtW</span><span>{benchFuel.wtt_g_co2e_per_mj} + {benchFuel.ttw_g_co2e_per_mj} gCO₂e/MJ</span></div>}
            <div className="kv"><span>Storage · maturity</span><span>{f?.storage_temp_c} °C · {f?.maturity}</span></div>
            <div className="kv"><span>Bunkering</span><span>{f?.bunkering_availability}</span></div>
            <div className="kv"><span>{ship?.vessel_name} engines</span><span className={fitted(hover) ? 'green' : 'amber'}>{fitted(hover) ? `Can burn ${hover}` : 'Can’t burn it · estimate if converted'}</span></div>
            <div className="label" style={{ marginTop: 8, lineHeight: 1.6 }}>
              <span style={{ display: 'inline-block', width: 10, height: 10, background: FUEL_COLORS[hover], marginRight: 8, verticalAlign: -1 }} />CO₂e
              <span style={{ display: 'inline-block', width: 10, height: 10, background: 'repeating-linear-gradient(135deg, #f4fbff 0 3px, #c9d6dd 3px 6px)', borderRadius: 3, margin: '0 8px 0 18px', verticalAlign: -1 }} />Fuel bill
              <span style={{ display: 'inline-block', width: 10, height: 10, background: CARBON_FILL, borderRadius: 3, margin: '0 8px 0 18px', verticalAlign: -1 }} />Carbon tax
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
}
