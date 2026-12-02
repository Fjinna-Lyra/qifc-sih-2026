import { useCallback, useEffect, useState } from 'react';
import { api, fmt } from '../api.js';
import Frontier from '../components/Frontier.jsx';
import { GenTicker, Range } from '../components/ui.jsx';

let cache = null;

const ROWS = [
  { k: 'runtime_seconds', label: 'Runtime', better: 'low', f: (v) => `${v.toFixed(3)} s` },
  { k: 'num_pareto_solutions', label: 'Frontier size', better: 'high', f: (v) => `${v} plans` },
  { k: 'min_cost_usd', label: 'Cheapest plan', better: 'low', f: fmt.usd },
  { k: 'min_emissions_tons', label: 'Cleanest plan', better: 'low', f: (v) => `${fmt.t(v)} t` },
  { k: 'spacing_metric', label: 'Spacing (uniformity)', better: 'low', f: (v) => v.toFixed(4) },
];

export default function Proof({ data, setError }) {
  const [cargo, setCargo] = useState(cache?.cargo ?? 65000);
  const [gens, setGens] = useState(cache?.gens ?? 35);
  const [res, setRes] = useState(cache?.res ?? null);
  const [running, setRunning] = useState(false);

  const run = useCallback(async () => {
    setRunning(true);
    try {
      const t0 = performance.now();
      const r = await api.benchmark({ cargo_demand_tons: cargo, route_id: 'R-01', generations: gens, pop_size: 30 });
      await new Promise((ok) => setTimeout(ok, Math.max(0, 1000 - (performance.now() - t0))));
      setRes(r);
      cache = { cargo, gens, res: r };
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, [cargo, gens, setError]);

  useEffect(() => { if (!res) run(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const q = res?.qiea, n = res?.nsga2;
  const winner = (row) => {
    if (!q || !n) return null;
    const a = q[row.k], b = n[row.k];
    if (Math.abs(a - b) < 1e-9) return 'tie';
    return (row.better === 'low' ? a < b : a > b) ? 'q' : 'n';
  };
  const score = ROWS.reduce((s, r) => { const w = winner(r); if (w === 'q') s.q++; if (w === 'n') s.n++; return s; }, { q: 0, n: 0 });
  const same = q && n && JSON.stringify((q.pareto_solutions||[]).map((s) => [s.total_cost_usd, s.total_ghg_emissions_tons])) === JSON.stringify((n.pareto_solutions||[]).map((s) => [s.total_cost_usd, s.total_ghg_emissions_tons]));
  const pts = (side) => (side?.pareto_solutions || []).map((s) => ({ x: s.total_cost_usd, y: s.total_ghg_emissions_tons }));

  return (
    <section className="chapter" style={{ paddingTop: 92 }}>
      <div className="chapter-enter" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', gap: 40, flexWrap: 'wrap' }}>
        <div>
          <div className="eyebrow">05 — Proof</div>
          <h2 className="h2" style={{ marginTop: 12, fontSize: 'clamp(28px, 2.9vw, 44px)' }}>Quantum-inspired vs classical.<br /><span className="muted">Measured live, not claimed.</span></h2>
        </div>
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: '220px 180px auto', gap: 26, alignItems: 'end', padding: 20 }}>
          <Range label="Cargo" value={cargo} min={20000} max={150000} step={5000} onChange={setCargo} format={(v) => `${(v / 1000).toFixed(0)}k t`} />
          <Range label="Generations" value={gens} min={10} max={120} step={5} onChange={setGens} />
          <button className="btn solid" disabled={running} onClick={run}>{running ? 'Racing' : 'Race'} <span className="arrow">→</span></button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(340px, 460px) minmax(0, 1fr)', gap: 26, marginTop: 24 }}>
        {/* duel board */}
        <div className="panel chapter-enter">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', textAlign: 'center', paddingBottom: 18, borderBottom: '1px solid var(--line)' }}>
            <div>
              <div className="label">QIEA</div>
              <div className="num signal" style={{ fontSize: 64, marginTop: 10 }}>{res ? score.q : '–'}</div>
            </div>
            <div style={{ borderLeft: '1px solid var(--line)' }}>
              <div className="label">NSGA-II</div>
              <div className="num" style={{ fontSize: 64, marginTop: 10, color: '#ff8a9a' }}>{res ? score.n : '–'}</div>
            </div>
          </div>
          {ROWS.map((row, i) => {
            const w = winner(row);
            return (
              <div key={row.k} style={{ padding: '14px 0', borderBottom: '1px solid var(--line)', animation: `rise .8s var(--ease) ${0.2 + i * 0.07}s both` }}>
                <div className="label" style={{ textAlign: 'center', marginBottom: 8 }}>{row.label}{w === 'tie' && ' · tie'}</div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', textAlign: 'center', fontFamily: 'var(--display)', fontWeight: 600 }}>
                  <span style={{ fontSize: 18, color: w === 'q' ? 'var(--signal)' : 'var(--ink-2)' }}>{q ? row.f(q[row.k]) : '—'}{w === 'q' && ' ◆'}</span>
                  <span style={{ fontSize: 18, color: w === 'n' ? '#ff8a9a' : 'var(--ink-2)' }}>{n ? row.f(n[row.k]) : '—'}{w === 'n' && ' ◆'}</span>
                </div>
              </div>
            );
          })}
          <p className="mono muted" style={{ fontSize: 10.5, lineHeight: 1.7, marginTop: 16, letterSpacing: '0.04em' }}>
            One run per race on JNPT → Singapore. Stochastic search: results vary between runs, and on small instances both engines often reach the same frontier.
          </p>
        </div>

        {/* overlay */}
        <div className={`panel chapter-enter ${running ? 'scan' : ''}`}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
            <span className="label">Frontiers overlaid{same && <span className="amber"> · identical — both engines found the same plans</span>}</span>
            <span className="label"><span className="signal">━</span> QIEA &nbsp; <span style={{ color: '#ff8a9a' }}>┅</span> NSGA-II &nbsp; <GenTicker running={running} total={gens} /></span>
          </div>
          {res ? (
            <Frontier
              series={[
                { key: 'q', color: '#5cf2e6', points: pts(q) },
                { key: 'n', color: '#ff8a9a', points: pts(n), dashed: true },
              ]}
              xFmt={fmt.usdK}
              yFmt={(v) => fmt.t(v, 0)}
              height={Math.max(300, Math.min(460, window.innerHeight - 420))}
            />
          ) : (
            <div style={{ height: 430, display: 'grid', placeItems: 'center' }} className="label">Starting race…</div>
          )}
        </div>
      </div>
    </section>
  );
}
