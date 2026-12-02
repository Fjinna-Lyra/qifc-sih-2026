import { useEffect, useState } from 'react';

/* Opening title sequence. Lines are real: each appears when its API call resolves. */
export default function Boot({ steps, done, onSkip }) {
  const [clock, setClock] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setClock(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  const finished = steps.filter((s) => s.value != null).length;
  return (
    <div className={`boot ${done ? 'done' : ''}`} onClick={onSkip}>
      <div className="boot-inner">
        <div className="boot-title">
          <span><b>QIFC</b> <span className="muted" style={{ marginLeft: 8, letterSpacing: '0.2em', fontSize: 11 }}>FLEET INTELLIGENCE</span></span>
          <span className="muted">{clock.toISOString().slice(11, 19)} UTC</span>
        </div>
        {steps.map((s) =>
          s.value != null ? (
            <div key={s.label} className={`boot-line ${s.error ? 'err' : ''}`}>
              <span>{s.label}</span>
              <span>{s.value}</span>
            </div>
          ) : null
        )}
        <div className="boot-bar"><div style={{ width: `${(finished / steps.length) * 100}%` }} /></div>
        <div className="boot-skip">CLICK TO SKIP</div>
      </div>
    </div>
  );
}
