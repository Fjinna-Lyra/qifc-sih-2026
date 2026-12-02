import { Component, useEffect, useRef, useState } from 'react';

/* Count-up number that eases to each new value. */
export function Count({ value, decimals = 0, prefix = '', suffix = '', duration = 1100 }) {
  const [shown, setShown] = useState(value ?? 0);
  const from = useRef(value ?? 0);
  useEffect(() => {
    if (value == null || Number.isNaN(value)) return;
    const start = performance.now();
    const a = from.current;
    let raf;
    const tick = (now) => {
      const k = Math.min(1, (now - start) / duration);
      const e = 1 - Math.pow(1 - k, 4);
      setShown(a + (value - a) * e);
      if (k < 1) raf = requestAnimationFrame(tick);
      else from.current = value;
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); from.current = value; };
  }, [value, duration]);
  if (value == null) return <span className="muted">—</span>;
  const s = shown.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  return <span>{prefix}{s.replace(/^-/, '−')}{suffix}</span>;
}

/* Range slider that paints its own progress (via --p). */
export function Range({ label, value, min, max, step = 1, onChange, format = (v) => v }) {
  const p = ((value - min) / (max - min)) * 100;
  return (
    <label className="field">
      <div className="field-row">
        <span className="label">{label}</span>
        <span className="field-val">{format(value)}</span>
      </div>
      <input type="range" min={min} max={max} step={step} value={value} style={{ '--p': `${p}%` }} onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}

export function Seg({ options, value, onChange }) {
  return (
    <div className="seg">
      {options.map((o) => {
        const v = typeof o === 'string' ? o : o.value;
        const l = typeof o === 'string' ? o : o.label;
        return (
          <button key={v} className={v === value ? 'on' : ''} onClick={() => onChange(v)} type="button">{l}</button>
        );
      })}
    </div>
  );
}

const GRADE_COLORS = { A: '#5cf2e6', B: '#8be9a8', C: '#ffc857', D: '#ff8a4c', E: '#ff5f6d' };

/* CII grade as a ring: arc fills by attained / required ratio headroom. */
export function GradeRing({ grade, size = 150, sub }) {
  const c = GRADE_COLORS[grade] || '#5cf2e6';
  const idx = 'ABCDE'.indexOf(grade);
  const frac = idx < 0 ? 0 : 1 - idx / 5;
  const r = size / 2 - 9;
  const L = 2 * Math.PI * r;
  const m = size / 2;
  return (
    <div className="grade wiggle" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {/* sticker body with hard drop */}
        <circle cx={m} cy={m + 4} r={r + 6} fill="rgba(0,0,0,.45)" />
        <circle cx={m} cy={m} r={r + 6} fill="#0c1828" stroke="#06121c" strokeWidth="3" />
        <circle cx={m} cy={m} r={r} fill="none" stroke="rgba(255,255,255,.10)" strokeWidth="9" />
        <circle
          cx={m} cy={m} r={r} fill="none" stroke={c} strokeWidth="9" strokeLinecap="round"
          strokeDasharray={`${L * frac} ${L}`} transform={`rotate(-90 ${m} ${m})`}
          style={{ transition: 'stroke-dasharray 1.2s cubic-bezier(.34,1.56,.64,1)' }}
        />
        <circle cx={m} cy={m} r={r - 12} fill={c} fillOpacity="0.12" />
      </svg>
      <div style={{ position: 'relative', textAlign: 'center' }}>
        <div className="grade-letter" style={{ fontSize: size * 0.4, color: c, textShadow: '0 3px 0 rgba(0,0,0,.5)' }}>{grade || '—'}</div>
        <div className="label" style={{ marginTop: 2, fontSize: size < 130 ? 10 : 11, letterSpacing: '0.08em', color: 'var(--ink-2)' }}>{sub || 'IMO CII'}</div>
      </div>
    </div>
  );
}

export function Toast({ error, onClose }) {
  useEffect(() => {
    if (!error) return;
    const t = setTimeout(onClose, 6000);
    return () => clearTimeout(t);
  }, [error, onClose]);
  if (!error) return null;
  return <div className="toast" onClick={onClose}>SIGNAL LOST · {error}</div>;
}

/* Animated generation ticker shown while the optimizer runs. */
export function GenTicker({ running, total }) {
  const [g, setG] = useState(0);
  useEffect(() => {
    if (!running) { setG(0); return; }
    const id = setInterval(() => setG((x) => Math.min(total, x + 1)), Math.max(18, 900 / total));
    return () => clearInterval(id);
  }, [running, total]);
  if (!running) return null;
  return (
    <span className="ticker">
      EVOLVING · GEN {String(g).padStart(3, '0')}/{total}<span className="blink"> ▍</span>
    </span>
  );
}

/* Shown in place of a chapter when the backend isn't reachable. */
export function Offline({ onRetry }) {
  const [busy, setBusy] = useState(false);
  return (
    <section className="chapter" style={{ display: 'grid', placeItems: 'center' }}>
      <div className="panel coral reveal" style={{ maxWidth: 520, textAlign: 'center', padding: '36px 34px' }}>
        <div style={{ fontSize: 46 }}>🛰️</div>
        <h2 className="h2" style={{ marginTop: 10, fontSize: 34 }}>Backend offline</h2>
        <p className="lede" style={{ margin: '14px auto 0', fontSize: 15 }}>
          The API on <span className="mono signal">localhost:8000</span> isn't answering. Start the project with
          <span className="mono sun"> start-project.bat</span>. This screen reconnects by itself once it's up.
        </p>
        <button className="btn solid" style={{ marginTop: 26 }} disabled={busy}
          onClick={async () => { setBusy(true); await onRetry(); setBusy(false); }}>
          {busy ? 'Reconnecting…' : 'Retry now'} <span className="arrow">↻</span>
        </button>
      </div>
    </section>
  );
}

/* Safety net: a crash inside one chapter shows a card instead of a black screen. */
export class ChapterBoundary extends Component {
  constructor(props) { super(props); this.state = { err: null }; }
  static getDerivedStateFromError(err) { return { err }; }
  componentDidCatch(err) { console.error('Chapter crashed:', err); }
  render() {
    if (!this.state.err) return this.props.children;
    return (
      <section className="chapter" style={{ display: 'grid', placeItems: 'center' }}>
        <div className="panel coral reveal" style={{ maxWidth: 520, textAlign: 'center', padding: '34px' }}>
          <div style={{ fontSize: 42 }}>🧯</div>
          <h2 className="h2" style={{ marginTop: 10, fontSize: 30 }}>This screen hit a snag</h2>
          <p className="lede mono" style={{ margin: '12px auto 0', fontSize: 12.5 }}>{String(this.state.err.message || this.state.err)}</p>
          <button className="btn solid" style={{ marginTop: 24 }} onClick={() => { this.setState({ err: null }); this.props.onHome?.(); }}>
            Back to mission <span className="arrow">→</span>
          </button>
        </div>
      </section>
    );
  }
}
