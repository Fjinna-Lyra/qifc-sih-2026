import { useEffect, useMemo, useRef, useState } from 'react';

function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(700);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

function niceTicks(min, max, n = 4) {
  const span = max - min || 1;
  const step0 = span / n;
  const mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0) || step0;
  const out = [];
  for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(v);
  return out;
}

/**
 * Pareto frontier chart. series: [{ key, color, points: [{x, y, ref}] }]
 * Domains are padded around the data (not from zero) so the trade-off is readable.
 */
export default function Frontier({ series, height = 380, selected, highlight, onSelect, xFmt, yFmt, xLabel = 'Fleet cost', yLabel = 'CO₂e emitted (t)' }) {
  const [wrapRef, width] = useWidth();
  const pad = { l: 64, r: 24, t: 24, b: 48 };
  const W = Math.max(320, width), H = height;
  const all = series.flatMap((s) => s.points);

  const { sx, sy, xt, yt } = useMemo(() => {
    if (!all.length) return { sx: () => 0, sy: () => 0, xt: [], yt: [] };
    let x0 = Math.min(...all.map((p) => p.x)), x1 = Math.max(...all.map((p) => p.x));
    let y0 = Math.min(...all.map((p) => p.y)), y1 = Math.max(...all.map((p) => p.y));
    const dx = (x1 - x0 || x0 * 0.1 || 1) * 0.12, dy = (y1 - y0 || y0 * 0.1 || 1) * 0.12;
    x0 -= dx; x1 += dx; y0 = Math.max(0, y0 - dy); y1 += dy;
    const sx = (v) => pad.l + ((v - x0) / (x1 - x0)) * (W - pad.l - pad.r);
    const sy = (v) => H - pad.b - ((v - y0) / (y1 - y0)) * (H - pad.t - pad.b);
    return { sx, sy, xt: niceTicks(x0, x1, 5), yt: niceTicks(y0, y1, 4) };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(all.map((p) => [p.x, p.y])), W, H]);

  const sel = selected != null ? series[0]?.points[selected] : null;
  const runKey = all.length + ':' + all.map((p) => p.x).join(',').slice(0, 60);

  return (
    <div ref={wrapRef} style={{ width: '100%' }}>
      <svg className="chart" width={W} height={H} key={runKey}>
        <defs>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="3" result="b" />
            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
          {series.map((s) => (
            <linearGradient key={s.key} id={`fill-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color} stopOpacity="0.16" />
              <stop offset="100%" stopColor={s.color} stopOpacity="0" />
            </linearGradient>
          ))}
        </defs>

        {yt.map((v) => (
          <g key={'y' + v}>
            <line className="grid" x1={pad.l} x2={W - pad.r} y1={sy(v)} y2={sy(v)} />
            <text x={pad.l - 12} y={sy(v) + 3} textAnchor="end">{yFmt ? yFmt(v) : v}</text>
          </g>
        ))}
        {xt.map((v) => (
          <text key={'x' + v} x={sx(v)} y={H - pad.b + 22} textAnchor="middle">{xFmt ? xFmt(v) : v}</text>
        ))}
        <line className="axis" x1={pad.l} x2={W - pad.r} y1={H - pad.b} y2={H - pad.b} />
        <text x={W - pad.r} y={H - 8} textAnchor="end" style={{ fill: 'var(--ink-2)', letterSpacing: '0.2em' }}>{xLabel.toUpperCase()} →</text>
        <text x={pad.l - 50} y={pad.t - 8} style={{ fill: 'var(--ink-2)', letterSpacing: '0.2em' }}>↑ {yLabel.toUpperCase()}</text>

        {series.map((s, si) => {
          const pts = [...s.points].sort((a, b) => a.x - b.x);
          if (!pts.length) return null;
          const d = pts.map((p, i) => `${i ? 'L' : 'M'}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join(' ');
          const area = `${d} L${sx(pts[pts.length - 1].x)},${H - pad.b} L${sx(pts[0].x)},${H - pad.b} Z`;
          return (
            <g key={s.key}>
              {si === 0 && <path d={area} fill={`url(#fill-${s.key})`} className="fade" />}
              <path d={d} fill="none" stroke={s.color} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" strokeOpacity="0.9" className="draw" style={{ '--len': 3000, strokeDasharray: s.dashed ? '4 5' : undefined, animation: s.dashed ? 'fadein 1.4s both' : undefined }} />
            </g>
          );
        })}

        {sel && (
          <g className="fade" pointerEvents="none">
            <line x1={sx(sel.x)} x2={sx(sel.x)} y1={sy(sel.y)} y2={H - pad.b} stroke="var(--sun)" strokeOpacity="0.6" strokeWidth="2" strokeDasharray="4 6" strokeLinecap="round" />
            <line x1={pad.l} x2={sx(sel.x)} y1={sy(sel.y)} y2={sy(sel.y)} stroke="var(--sun)" strokeOpacity="0.6" strokeWidth="2" strokeDasharray="4 6" strokeLinecap="round" />
          </g>
        )}

        {[...series].map((s, si) => [s, si]).reverse().map(([s, si]) =>
          s.points.map((p, i) => {
            const isSel = si === 0 && i === selected;
            const isHi = si === 0 && i === highlight;
            return (
              <g key={s.key + i} onClick={() => si === 0 && onSelect?.(i)} style={{ cursor: si === 0 ? 'pointer' : 'default' }}>
                {isHi && (
                  <circle cx={sx(p.x)} cy={sy(p.y)} r="16" fill="none" stroke="var(--sun)" strokeWidth="3" strokeOpacity="0.8">
                    <animate attributeName="r" values="11;24;11" dur="2.2s" repeatCount="indefinite" />
                    <animate attributeName="stroke-opacity" values="0.9;0;0.9" dur="2.6s" repeatCount="indefinite" />
                  </circle>
                )}
                <circle cx={sx(p.x)} cy={sy(p.y)} r="14" fill="transparent" />
                <circle
                  className="pt pop"
                  style={{ animationDelay: `${0.6 + i * 0.07}s` }}
                  cx={sx(p.x)} cy={sy(p.y)} r={isSel ? 10 : si === 0 ? 7 : 5.5}
                  fill={isSel ? '#06121c' : isHi ? 'var(--sun)' : s.color}
                  stroke={isSel ? (isHi ? 'var(--sun)' : s.color) : '#06121c'} strokeWidth={isSel ? 4 : 2.5}
                  opacity={si === 0 ? 1 : 0.9}
                />
              </g>
            );
          })
        )}
      </svg>
    </div>
  );
}
