import { useEffect, useState } from 'react';
import { api, fmt, FUEL_COLORS } from '../api.js';
import { Count, Range } from '../components/ui.jsx';

let voyageCache = null;
let taxCache = 100;

export default function Fuels({ data, setError }) {
  const { fuels, vessels, routes } = data;
  const names = Object.keys(fuels);
  const [hover, setHover] = useState('LNG');
  const [voyage, setVoyage] = useState(voyageCache);
  const ship = vessels[0];
  const lane = routes['R-01'];
  const [tax, setTax] = useState(taxCache);
  const [econ, setEcon] = useState(null);

  // Carbon-price economics for this lane (physics cost model, break-even vs HFO).
  useEffect(() => {
    taxCache = tax;
    if (!lane) return;
    const ctl = setTimeout(() => {
      api.carbonEconomics({ distance_nm: lane.distance_nm, dwt: 45000, speed_knots: 14, carbon_tax_per_ton: tax })
        .then((rows) => setEcon(Object.fromEntries(rows.map((r) => [r.fuel, r]))))
        .catch((e) => setError(e.message));
    }, 150);
    return () => clearTimeout(ctl);
  }, [tax, lane, setError]);

  // Same ship, same lane, five fuels — priced by the model.
  useEffect(() => {
    if (voyageCache || !ship || !lane) return;
    const base = { vessel_name: ship.vessel_name, vessel_type: ship.vessel_type, dwt: ship.dwt, distance_nm: lane.distance_nm, speed_knots: 14 };
    api.batchPredict(names.map((f) => ({ ...base, fuel_type: f })))
      .then((rows) => { voyageCache = Object.fromEntries(rows.map((r, i) => [names[i], r])); setVoyage(voyageCache); })
      .catch((e) => setError(e.message));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const maxCost = voyage ? Math.max(...Object.values(voyage).map((r) => r.fuel_cost_usd)) : 1;
  const maxGhg = voyage ? Math.max(...Object.values(voyage).map((r) => r.lifecycle_ghg_emissions_tons)) : 1;
  const f = fuels[hover];
  const v = voyage?.[hover];
  const e = econ?.[hover];
  const hfoAtTax = econ?.HFO?.cost_at_tax_usd;
  const beats = (k) => econ && k !== 'HFO' && econ[k].cost_at_tax_usd <= hfoAtTax;

  return (
    <section className="chapter" style={{ paddingTop: 92 }}>
      <div className="chapter-enter" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 30, flexWrap: 'wrap' }}>
      <div style={{ maxWidth: 640 }}>
        <div className="eyebrow">04 — Fuels</div>
        <h2 className="h2" style={{ marginTop: 12, fontSize: 'clamp(28px, 2.9vw, 44px)' }}>Five fuels.<br /><span className="muted">Carbon falls. Price climbs.</span></h2>
        <p className="lede" style={{ marginTop: 16, fontSize: 14 }}>
          {ship?.vessel_name} on {lane?.name}, 14 knots — the same voyage priced by the model on every fuel. Hover a column.
        </p>
      </div>
      <div className="panel" style={{ width: 380, padding: 18 }}>
        <Range label="Carbon tax" value={tax} min={0} max={600} step={10} onChange={setTax} format={(x) => `$${x} / t CO₂`} />
        {e && (
          <div className="kv" style={{ marginTop: 10, borderBottom: 'none', paddingBottom: 0 }}>
            <span>{hover} voyage</span>
            <span style={{ color: beats(hover) ? 'var(--green)' : 'var(--ink-2)' }}>
              {fmt.usdK(e.cost_at_tax_usd)}{hover !== 'HFO' && ` vs HFO ${fmt.usdK(hfoAtTax)}`}
            </span>
          </div>
        )}
        <div className="mono muted" style={{ fontSize: 10.5, marginTop: 8, letterSpacing: '0.04em' }}>
          {!econ ? 'Pricing…' : hover === 'HFO'
            ? `${names.filter((n) => beats(n)).length} of ${names.length - 1} alternatives beat HFO at this price`
            : `${hover} breaks even with HFO at ${e?.crossover_tax_usd_per_t == null ? 'no carbon price' : `$${Math.round(e.crossover_tax_usd_per_t)}/t`}`}
        </div>
      </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(300px, 360px)', gap: 40, marginTop: 16, alignItems: 'end' }}>
        <div className="chapter-enter" style={{ display: 'grid', gridTemplateColumns: `repeat(${names.length}, 1fr)`, gap: 16, height: 'calc(100vh - 470px)', minHeight: 250, maxHeight: '52vh' }}>
          {names.map((n, i) => {
            const r = voyage?.[n];
            const on = hover === n;
            const c = FUEL_COLORS[n];
            const ghgH = r ? (r.lifecycle_ghg_emissions_tons / maxGhg) * 100 : 0;
            const costH = r ? (r.fuel_cost_usd / maxCost) * 100 : 0;
            return (
              <button key={n} onMouseEnter={() => setHover(n)} onFocus={() => setHover(n)}
                style={{ position: 'relative', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', borderRadius: 22, border: `2px solid ${on ? c : 'var(--line)'}`, background: on ? 'rgba(12,24,40,0.85)' : 'rgba(12,24,40,0.45)', boxShadow: on ? '0 7px 0 rgba(0,0,0,.45)' : 'none', transform: on ? 'translateY(-6px)' : 'none', transition: 'all .45s var(--bounce)', textAlign: 'left', padding: '0 12px 12px', animation: `rise .9s var(--bounce) ${0.1 + i * 0.08}s both` }}>
                <div style={{ position: 'absolute', top: 16, left: 16, right: 12 }}>
                  <div className="mono" style={{ fontSize: 12, fontWeight: 500, letterSpacing: '0.14em', color: on ? c : 'var(--ink-3)' }}>0{i + 1}</div>
                  <div style={{ fontFamily: 'var(--display)', fontSize: 24, fontWeight: 600, marginTop: 6, color: 'var(--ink)' }}>{n}</div>
                  <div className="mono" style={{ fontSize: 12, marginTop: 6, color: on ? c : 'var(--ink-2)' }}>{fuels[n].ghg_reduction_pct ? `−${fuels[n].ghg_reduction_pct}% CO₂` : 'Baseline'}</div>
                  {econ && n !== 'HFO' && (
                    <div className="mono" style={{ fontSize: 11, marginTop: 8, color: beats(n) ? 'var(--green)' : 'var(--ink-3)' }}>
                      {beats(n) ? '✓ beats HFO' : `pays off at $${Math.round(econ[n].crossover_tax_usd_per_t ?? 0)}/t`}
                    </div>
                  )}
                </div>
                <div style={{ display: 'flex', gap: 6, alignItems: 'flex-end', height: '62%' }}>
                  <div title="CO₂e" style={{ flex: 1, height: `${Math.max(1.5, ghgH)}%`, background: c, borderRadius: '12px 12px 6px 6px', border: '2.5px solid #06121c', boxShadow: '0 4px 0 rgba(0,0,0,.5)', transition: 'height 1.2s var(--bounce)', opacity: on ? 1 : 0.7 }} />
                  <div title="Fuel bill" style={{ flex: 1, height: `${Math.max(1.5, costH)}%`, borderRadius: '12px 12px 6px 6px', border: '2.5px solid #06121c', background: 'repeating-linear-gradient(135deg, #f4fbff 0 6px, #c9d6dd 6px 12px)', boxShadow: '0 4px 0 rgba(0,0,0,.5)', transition: 'height 1.2s var(--bounce)', opacity: on ? 0.95 : 0.55 }} />
                </div>
              </button>
            );
          })}
        </div>

        <aside className="panel chapter-enter" key={hover}>
          <div className="reveal">
            <div className="eyebrow" style={{ background: FUEL_COLORS[hover], boxShadow: '0 3px 0 rgba(0,0,0,.55)' }}>{f?.name}</div>
            <div className="stat-row" style={{ marginTop: 14, gridTemplateColumns: '1fr 1fr', gap: 20 }}>
              <div className="stat sm"><span className="label">CO₂e · voyage</span><div className="num"><Count value={v?.lifecycle_ghg_emissions_tons} decimals={0} /><span className="unit">T</span></div></div>
              <div className="stat sm"><span className="label">Fuel bill</span><div className="num"><Count value={v ? v.fuel_cost_usd / 1000 : null} decimals={0} prefix="$" suffix="k" /></div></div>
            </div>
            <div className="rule" />
            <div className="kv"><span>Price</span><span className="amber">{fmt.usd(f?.cost_per_ton)} / t</span></div>
            <div className="kv"><span>Storage · maturity</span><span>{f?.storage_temp_c} °C · {f?.maturity}</span></div>
            <div className="kv"><span>Bunkering</span><span>{f?.bunkering_availability}</span></div>
            <div className="label" style={{ marginTop: 18, lineHeight: 1.8 }}>
              <span style={{ display: 'inline-block', width: 10, height: 10, background: FUEL_COLORS[hover], marginRight: 8, verticalAlign: -1 }} />CO₂e
              <span style={{ display: 'inline-block', width: 10, height: 10, background: 'repeating-linear-gradient(135deg, #f4fbff 0 3px, #c9d6dd 3px 6px)', borderRadius: 3, margin: '0 8px 0 18px', verticalAlign: -1 }} />Fuel bill
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
}
