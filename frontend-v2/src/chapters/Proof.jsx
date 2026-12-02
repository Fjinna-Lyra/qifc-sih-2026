import { useCallback, useEffect, useState } from 'react';
import { api, ENGINES, fmt } from '../api.js';
import Frontier from '../components/Frontier.jsx';
import { GenTicker, Range } from '../components/ui.jsx';

let cache = null;

const ROWS = [
  { k: 'runtime_seconds', label: 'Runtime', better: 'low', f: (v) => `${v.toFixed(3)} s` },
  { k: 'num_pareto_solutions', label: 'Frontier size', better: 'high', f: (v) => `${v}` },
  { k: 'min_cost_usd', label: 'Cheapest plan', better: 'low', f: fmt.usdK },
  { k: 'min_emissions_tons', label: 'Cleanest plan', better: 'low', f: (v) => `${fmt.t(v)} t` },
  { k: 'spacing_metric', label: 'Spacing', better: 'low', f: (v) => v.toFixed(3) },
];

// Index set of engines holding the best value for a row (ties share the win).
function leaders(res, row) {
  const vals = ENGINES.map((e) => res?.[e.key]?.[row.k]);
  if (vals.some((v) => v == null)) return new Set();
  const best = row.better === 'low' ? Math.min(...vals) : Math.max(...vals);
  return new Set(vals.flatMap((v, i) => (Math.abs(v - best) < 1e-9 ? [i] : [])));
}

export default function Proof({ setError }) {
  const [cargo, setCargo] = useState(cache?.cargo ?? 65000);
  const [gens, setGens] = useState(cache?.gens ?? 35);
  const [runs, setRuns] = useState(cache?.runs ?? 1);
  const [tax, setTax] = useState(cache?.tax ?? 0);
  const [res, setRes] = useState(cache?.res ?? null);
  const [running, setRunning] = useState(false);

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
          <div className="eyebrow">05 — Proof</div>
          <h2 className="h2" style={{ marginTop: 12, fontSize: 'clamp(28px, 2.9vw, 44px)' }}>Four engines, one budget.<br /><span className="muted">Measured live, not claimed.</span></h2>
        </div>
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: '170px 150px 110px 170px auto', gap: 22, alignItems: 'end', padding: 18 }}>
          <Range label="Cargo" value={cargo} min={20000} max={150000} step={5000} onChange={setCargo} format={(v) => `${(v / 1000).toFixed(0)}k t`} />
          <Range label="Generations" value={gens} min={10} max={120} step={5} onChange={setGens} />
          <Range label="Runs" value={runs} min={1} max={5} step={1} onChange={setRuns} />
          <Range label="Carbon tax" value={tax} min={0} max={300} step={10} onChange={setTax} format={(v) => `$${v}/t`} />
          <button className="btn solid" disabled={running} onClick={run}>{running ? 'Racing' : 'Race'} <span className="arrow">→</span></button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(420px, 540px) minmax(0, 1fr)', gap: 26, marginTop: 24 }}>
        {/* leaderboard */}
        <div className="panel chapter-enter" style={{ maxHeight: 'calc(100vh - 455px)', minHeight: 260, overflowY: 'auto' }}>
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
          <p className="mono muted" style={{ fontSize: 10.5, lineHeight: 1.7, marginTop: 14, letterSpacing: '0.04em' }}>
            JNPT → Singapore · same population, generations and seeds for every engine{runs > 1 ? ` · best of ${runs} seeded runs, runtime averaged` : ''}{tax ? ` · costs include $${tax}/t carbon tax` : ''}. Stochastic search: results vary between runs.
          </p>
          {res?.comparison?.verdict && (
            <p style={{ fontSize: 13, lineHeight: 1.6, marginTop: 10, color: 'var(--ink-2)' }}>
              <span className="label" style={{ marginRight: 8 }}>QIEA vs NSGA-II</span>{res.comparison.verdict}
            </p>
          )}
        </div>

        {/* overlay */}
        <div className={`panel chapter-enter ${running ? 'scan' : ''}`}>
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
              height={Math.max(230, Math.min(460, window.innerHeight - 520))}
            />
          ) : (
            <div style={{ height: 430, display: 'grid', placeItems: 'center' }} className="label">Starting race…</div>
          )}
        </div>
      </div>
    </section>
  );
}
