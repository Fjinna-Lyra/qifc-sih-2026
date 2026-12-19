import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { api, ENGINES, fmt } from '../api.js';
import Frontier from '../components/Frontier.jsx';
import { GenTicker, Range } from '../components/ui.jsx';

let cache = null;

const DOCK_GAP = 14;      // px kept clear above the chapter dock
const MIN_PANEL = 300;    // never shrink the two panels below this; the page scrolls instead
const CHART_CHROME = 78;  // overlay panel padding + legend row around the chart itself

const ROWS = [
  { k: 'runtime_seconds', label: 'Runtime', win: 'fastest run', better: 'low', f: (v) => `${v.toFixed(3)} s` },
  { k: 'num_pareto_solutions', label: 'Frontier size', win: 'largest frontier', better: 'high', f: (v) => `${v}` },
  { k: 'min_cost_usd', label: 'Cheapest plan', win: 'cheapest plan', better: 'low', f: fmt.usdK },
  { k: 'min_emissions_tons', label: 'Cleanest plan', win: 'cleanest plan', better: 'low', f: (v) => `${fmt.t(v)} t` },
  { k: 'spacing_metric', label: 'Spacing', win: 'most even spread', better: 'low', f: (v) => v.toFixed(3) },
];

const list = (xs) => (xs.length <= 1 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);

// Plain-language summary of this race, written from the leaderboard: outright wins first, then ties.
function summarise(rowLeaders) {
  const name = (i) => ENGINES[i].label;
  const out = [];
  // outright wins, grouped by engine
  ENGINES.forEach((_, i) => {
    const solo = ROWS.filter((_, ri) => rowLeaders[ri].size === 1 && rowLeaders[ri].has(i)).map((r) => r.win);
    if (solo.length) out.push(`${name(i)} won ${list(solo)} outright.`);
  });
  // ties between some engines, grouped by the same set of engines
  const groups = new Map();
  ROWS.forEach((r, ri) => {
    const s = rowLeaders[ri];
    if (s.size > 1 && s.size < ENGINES.length) {
      const k = [...s].sort().join(',');
      groups.set(k, [...(groups.get(k) || []), r.win]);
    }
  });
  groups.forEach((wins, k) => out.push(`${list(k.split(',').map((i) => name(+i)))} shared the ${list(wins)}.`));
  // ties between all engines
  const all = ROWS.filter((_, ri) => rowLeaders[ri].size === ENGINES.length).map((r) => r.win);
  if (all.length === ROWS.length) out.push('All four engines tied on every metric.');
  else if (all.length) out.push(`All four tied on the ${list(all)}.`);
  // where QIEA (this project's optimiser) stands, if not already named above
  const qiea = ENGINES.findIndex((e) => e.key === 'qiea');
  const named = ROWS.some((_, ri) => rowLeaders[ri].has(qiea) && rowLeaders[ri].size < ENGINES.length);
  if (!named) out.push(all.length ? 'QIEA won nothing outright this run.' : 'QIEA did not lead any metric this run.');
  return out.join(' ');
}

// Index set of engines holding the best value for a row (ties share the win).
function leaders(res, row) {
  const vals = ENGINES.map((e) => res?.[e.key]?.[row.k]);
  if (vals.some((v) => v == null)) return new Set();
  const best = row.better === 'low' ? Math.min(...vals) : Math.max(...vals);
  return new Set(vals.flatMap((v, i) => (Math.abs(v - best) < 1e-9 ? [i] : [])));
}

export default function Proof({ data, setError }) {
  const mrv = data?.benchmarks?.eu_mrv_validation;
  const [cargo, setCargo] = useState(cache?.cargo ?? 65000);
  const [gens, setGens] = useState(cache?.gens ?? 35);
  const [runs, setRuns] = useState(cache?.runs ?? 1);
  const [tax, setTax] = useState(cache?.tax ?? 0);
  const [res, setRes] = useState(cache?.res ?? null);
  const [running, setRunning] = useState(false);

  // Size both panels to the room left between their top edge and the dock, on any screen.
  const gridRef = useRef(null);
  const [avail, setAvail] = useState(320);
  useLayoutEffect(() => {
    const measure = () => {
      const top = gridRef.current?.getBoundingClientRect().top;
      if (top == null) return;
      const dock = document.querySelector('.dock')?.getBoundingClientRect().top ?? window.innerHeight - 90;
      setAvail(Math.max(MIN_PANEL, Math.round(dock - top - DOCK_GAP)));
    };
    measure();
    const settle = setTimeout(measure, 1000); // again once the entry animation has finished moving things
    window.addEventListener('resize', measure);
    return () => { clearTimeout(settle); window.removeEventListener('resize', measure); };
  }, [res]);

  const run = useCallback(async () => {
    setRunning(true);
    try {
      const t0 = performance.now();
      const r = await api.benchmark({ cargo_demand_tons: cargo, route_id: 'R-01', generations: gens, pop_size: 30, n_runs: runs, carbon_tax_per_ton: tax });
      await new Promise((ok) => setTimeout(ok, Math.max(0, 1000 - (performance.now() - t0))));
      setRes(r);
      cache = { cargo, gens, runs, tax, res: r };
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [cargo, gens, runs, tax, setError]);

  useEffect(() => { if (!res) run(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const wins = ENGINES.map(() => 0);
  const rowLeaders = ROWS.map((row) => {
    const l = leaders(res, row);
    l.forEach((i) => { wins[i] += 1; });
    return l;
  });
  const pts = (side) => (side?.pareto_solutions || []).map((s) => ({ x: s.total_cost_usd, y: s.total_ghg_emissions_tons }));
  const cols = `120px repeat(${ENGINES.length}, 1fr)`;

  return (
    <section className="chapter" style={{ paddingTop: 92 }}>
      <div className="chapter-enter" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 30, flexWrap: 'wrap' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
            <div className="eyebrow">05 — Proof</div>
            <span className="label">Measured live, not claimed</span>
          </div>
          <h2 className="h2" style={{ marginTop: 10, fontSize: 'clamp(26px, 2.5vw, 38px)' }}>Four engines, one budget.</h2>
        </div>
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: '170px 150px 110px 170px auto', gap: 22, alignItems: 'end', padding: '12px 18px' }}>
          <Range label="Cargo" value={cargo} min={20000} max={150000} step={5000} onChange={setCargo} format={(v) => `${(v / 1000).toFixed(0)}k t`} />
          <Range label="Generations" value={gens} min={10} max={120} step={5} onChange={setGens} />
          <Range label="Runs" value={runs} min={1} max={5} step={1} onChange={setRuns} />
          <Range label="Carbon tax" value={tax} min={0} max={300} step={10} onChange={setTax} format={(v) => `$${v}/t`} />
          <button className="btn solid" disabled={running} onClick={run}>{running ? 'Racing' : 'Race'} <span className="arrow">→</span></button>
        </div>
      </div>

      {/* race summary: always visible, above the detail panels */}
      <div className="panel chapter-enter" style={{ marginTop: 14, padding: '10px 18px', display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '4px 14px', alignItems: 'baseline' }}>
        <span className="sticker" style={{ alignSelf: 'start' }}>{running ? 'RACING' : 'SUMMARY'}</span>
        <div style={{ fontSize: 14, lineHeight: 1.5, color: 'var(--ink)' }}>
          {res ? summarise(rowLeaders) : 'Waiting for the first race…'}
          {res?.comparison?.verdict && (
            <div style={{ fontSize: 12.5, color: 'var(--ink-2)', marginTop: 2 }}>
              <span className="label" style={{ marginRight: 8 }}>QIEA vs NSGA-II</span>{res.comparison.verdict}
            </div>
          )}
          <div className="mono muted" style={{ fontSize: 10.5, marginTop: 3, letterSpacing: '0.04em' }}>
            JNPT → Singapore · same population, generations and seeds for every engine{runs > 1 ? ` · best of ${runs} seeded runs, runtime averaged` : ''}{tax ? ` · costs include $${tax}/t carbon tax` : ''}
          </div>
          {mrv?.metrics && (
            <div className="mono" style={{ fontSize: 10.5, marginTop: 4, letterSpacing: '0.05em', color: 'var(--signal)' }}>
              EU-MRV 2025 VALIDATION · {mrv.total_cleaned_vessels?.toLocaleString()} SHIPS · HELD-OUT R² {mrv.metrics.r2} · MAE {mrv.metrics.mae} t/1k nm
            </div>
          )}
        </div>
      </div>

      <div ref={gridRef} style={{ display: 'grid', gridTemplateColumns: 'minmax(420px, 540px) minmax(0, 1fr)', gap: 26, marginTop: 12, alignItems: 'start' }}>
        {/* leaderboard */}
        <div className="panel chapter-enter" style={{ height: avail, overflowY: 'auto', display: 'flex', flexDirection: 'column', justifyContent: 'space-around' }}>
          <div style={{ display: 'grid', gridTemplateColumns: cols, textAlign: 'center', alignItems: 'end', paddingBottom: 10, borderBottom: '1px solid var(--line)' }}>
            <span className="label" style={{ textAlign: 'left' }}>Metric wins</span>
            {ENGINES.map((e, i) => (
              <div key={e.key}>
                <div className="label" style={{ color: e.color }}>{e.label}</div>
                <div className="num" style={{ fontSize: 36, marginTop: 4, color: e.color }}>{res ? wins[i] : '–'}</div>
              </div>
            ))}
          </div>
          {ROWS.map((row, ri) => (
            <div key={row.k} style={{ display: 'grid', gridTemplateColumns: cols, alignItems: 'center', textAlign: 'center', padding: '9px 0', borderBottom: '1px solid var(--line)', animation: `rise .8s var(--ease) ${0.2 + ri * 0.07}s both` }}>
              <span className="label" style={{ textAlign: 'left' }}>{row.label}</span>
              {ENGINES.map((e, i) => {
                const lead = rowLeaders[ri].has(i);
                const v = res?.[e.key]?.[row.k];
                return (
                  <span key={e.key} style={{ fontFamily: 'var(--display)', fontWeight: 600, fontSize: 15, color: lead ? e.color : 'var(--ink-2)' }}>
                    {v == null ? '—' : row.f(v)}{lead && ' ◆'}
                  </span>
                );
              })}
            </div>
          ))}
        </div>

        {/* overlay */}
        <div className={`panel chapter-enter ${running ? 'scan' : ''}`} style={{ height: avail, overflow: 'hidden' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6, gap: 12, flexWrap: 'wrap' }}>
            <span className="label">Frontiers overlaid</span>
            <span className="label">
              {ENGINES.map((e, i) => <span key={e.key} style={{ marginRight: 12 }}><span style={{ color: e.color }}>{i === 0 ? '━' : '┅'}</span> {e.label}</span>)}
              <GenTicker running={running} total={gens} />
            </span>
          </div>
          {res ? (
            <Frontier
              series={ENGINES.map((e, i) => ({ key: e.key, color: e.color, points: pts(res[e.key]), dashed: i > 0 }))}
              xFmt={fmt.usdK}
              yFmt={(v) => fmt.t(v, 0)}
              height={Math.max(160, avail - CHART_CHROME)}
            />
          ) : (
            <div style={{ height: Math.max(160, avail - CHART_CHROME), display: 'grid', placeItems: 'center' }} className="label">Starting race…</div>
          )}
        </div>
      </div>
    </section>
  );
}
