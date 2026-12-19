import { useEffect, useMemo, useRef, useState } from 'react';
import { api, fmt, FUEL_COLORS } from '../api.js';
import { CORRIDOR_PORTS } from '../constants.js';
import { Count, GradeRing, Range, Seg } from '../components/ui.jsx';

// Searches every port in the registry; with no query it lists the major ports.
// Ranking: exact UN/LOCODE, then name starts with the query, then major ports first.
function PortPicker({ label, ports, allPorts, value, onPick }) {
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const hits = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return ports.slice(0, 40);
    const rank = (p) => {
      const name = (p.name || '').toLowerCase();
      return (p.unlocode.toLowerCase() === s ? 0 : 4) + (name.startsWith(s) ? 0 : 2) + (p.isMainPort ? 0 : 1);
    };
    return allPorts
      .filter((p) => (p.name || '').toLowerCase().includes(s) || p.unlocode.toLowerCase().includes(s) || (p.country || '').toLowerCase() === s)
      .sort((a, b) => rank(a) - rank(b))
      .slice(0, 40);
  }, [q, ports, allPorts]);
  return (
    <div className="field" style={{ position: 'relative' }}>
      <span className="label">{label}</span>
      <input
        className="input"
        placeholder={value ? `${value.name} · ${value.unlocode}` : `Search ${allPorts.length.toLocaleString()} ports`}
        value={q}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onChange={(e) => setQ(e.target.value)}
      />
      {open && (
        <div className="list fade">
          {hits.map((p) => (
            <button key={p.unlocode} onMouseDown={() => { onPick(p); setQ(''); setOpen(false); }}>
              <span>{p.name}</span><span>{p.unlocode}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function SpeedCurve({ points, current }) {
  if (!points.length) return <div style={{ height: 70 }} />;
  const W = 300, H = 70, xs = points.map((p) => p.v), ys = points.map((p) => p.t);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const sx = (v) => 4 + ((v - x0) / (x1 - x0 || 1)) * (W - 8);
  const sy = (t) => H - 6 - ((t - y0) / (y1 - y0 || 1)) * (H - 14);
  const d = points.map((p, i) => `${i ? 'L' : 'M'}${sx(p.v)},${sy(p.t)}`).join(' ');
  const cx = sx(Math.min(x1, Math.max(x0, current)));
  return (
    <svg className="chart" width="100%" viewBox={`0 0 ${W} ${H + 14}`} preserveAspectRatio="none" key={d}>
      <path d={d} fill="none" stroke="var(--signal)" strokeWidth="1.2" className="draw" style={{ '--len': 600 }} />
      <line x1={cx} x2={cx} y1={0} y2={H} stroke="var(--amber)" strokeDasharray="2 3" />
      <text x={4} y={H + 12}>{x0} kn</text>
      <text x={W - 4} y={H + 12} textAnchor="end">{x1} kn</text>
    </svg>
  );
}

export default function Voyage({ data, onScene, setError, onLiveVoyage }) {
  const { vessels, fuels, routes, ports, portIndex } = data;
  const allPorts = useMemo(() => Object.values(portIndex), [portIndex]);
  const [mode, setMode] = useState('corridor');
  const [routeId, setRouteId] = useState('R-01');
  const [from, setFrom] = useState(portIndex.INNSA);
  const [to, setTo] = useState(portIndex.SGSIN);
  const [vesselId, setVesselId] = useState(vessels[0]?.vessel_id);
  const [fuel, setFuel] = useState('LNG');
  const [speed, setSpeed] = useState(14);
  const [weather, setWeather] = useState('Moderate');
  const [route, setRoute] = useState(null);
  const [routing, setRouting] = useState(false);
  const [routeErr, setRouteErr] = useState(null); // e.g. no sea path with the chosen passages closed
  const [avoid, setAvoid] = useState({ suez: false, panama: false, malacca: false });
  const [directNm, setDirectNm] = useState(null); // unrestricted distance, for the detour readout
  const [pred, setPred] = useState(null);
  const [curve, setCurve] = useState([]);
  const [metocean, setMetocean] = useState(null);
  const vessel = vessels.find((v) => v.vessel_id === vesselId) || vessels[0];

  // corridor -> endpoints
  useEffect(() => {
    if (mode !== 'corridor') return;
    const [a, b] = CORRIDOR_PORTS[routeId] || [];
    if (portIndex[a] && portIndex[b]) { setFrom(portIndex[a]); setTo(portIndex[b]); }
  }, [mode, routeId, portIndex]);

  // endpoints -> sea route (searoute on the backend) + non-blocking Open-Meteo sea-state
  useEffect(() => {
    if (!from || !to || from.unlocode === to.unlocode) return;
    let alive = true;
    const metCtl = new AbortController();
    setRouting(true);
    setMetocean(null);
    const restricted = avoid.suez || avoid.panama || avoid.malacca;
    Promise.all([
      api.seaRoute(from.unlocode, to.unlocode, speed, avoid),
      restricted ? api.seaRoute(from.unlocode, to.unlocode, speed).catch(() => null) : null,
    ])
      .then(([r, direct]) => {
        if (!alive) return;
        setRoute(r);
        setRouteErr(null);
        setDirectNm(direct ? direct.distance_nm : null);
        onScene({ from: r.origin, to: r.destination, path: r.geojson.geometry.coordinates });
        onLiveVoyage?.({
          origin: r.origin.name,
          destination: r.destination.name,
          distance_nm: r.distance_nm,
          weather_factor: 1.08,
          sea_state_label: weather,
        });
        api.metocean(r.geojson.geometry.coordinates, metCtl.signal)
          .then((m) => {
            if (!alive) return;
            setMetocean(m);
            onLiveVoyage?.({
              origin: r.origin.name,
              destination: r.destination.name,
              distance_nm: r.distance_nm,
              weather_factor: m.weather_factor,
              sea_state_label: m.sea_state_label,
              source: m.source,
            });
          })
          .catch(() => {});
      })
      .catch((e) => {
        if (!alive) return;
        // never leave the previous lane's route and prediction on screen for an impossible one
        setRoute(null); setDirectNm(null); setPred(null); setCurve([]); setMetocean(null); onScene(null);
        setRouteErr(e.message.replace(/^\d+ · /, ''));
      })
      .finally(() => alive && setRouting(false));
    return () => { alive = false; metCtl.abort(); };
    // speed only changes transit time; refetch is cheap and cached server-side
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [from?.unlocode, to?.unlocode, avoid.suez, avoid.panama, avoid.malacca]);

  // keep speed inside the vessel's envelope
  useEffect(() => {
    if (vessel) setSpeed((s) => Math.min(vessel.max_speed, Math.max(vessel.min_speed, s)));
  }, [vessel]);

  const distance = route?.distance_nm;
  const debounce = useRef();
  useEffect(() => {
    if (!vessel || !distance) return;
    clearTimeout(debounce.current);
    const ctl = new AbortController();
    debounce.current = setTimeout(() => {
      const base = { vessel_name: vessel.vessel_name, vessel_type: vessel.vessel_type, dwt: vessel.dwt, distance_nm: distance, fuel_type: fuel, weather_condition: weather, wave_height_m: { Calm: 0.8, Moderate: 2.0, Stormy: 4.5 }[weather] };
      api.predict({ ...base, speed_knots: speed }, ctl.signal).then(setPred).catch((e) => e.name !== 'AbortError' && setError(e.message));
      const n = 8, lo = vessel.min_speed, hi = vessel.max_speed;
      const speeds = Array.from({ length: n }, (_, i) => +(lo + ((hi - lo) * i) / (n - 1)).toFixed(1));
      api.batchPredict(speeds.map((s) => ({ ...base, speed_knots: s })), ctl.signal)
        .then((r) => {
          const rows = r.predictions || r.results || r;
          if (Array.isArray(rows)) setCurve(rows.map((p, i) => ({ v: speeds[i], t: p.predicted_fuel_tons })));
        })
        .catch(() => {});
    }, 260);
    return () => { clearTimeout(debounce.current); ctl.abort(); };
  }, [vessel, distance, fuel, speed, weather, setError]);

  const days = distance ? distance / speed / 24 : null;

  return (
    <section className="chapter" style={{ paddingTop: 96 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(320px, 400px) 1fr minmax(300px, 360px)', gap: 40, alignItems: 'start', minHeight: '100%' }}>
        {/* ---- left: brief ---- */}
        <div className="chapter-enter">
          <div className="eyebrow">02 — Voyage</div>
          <h2 className="h2" style={{ marginTop: 12, fontSize: 'clamp(28px, 2.9vw, 44px)' }}>Every voyage,<br />predicted.</h2>
          <p className="lede" style={{ marginTop: 10, fontSize: 14.5, lineHeight: 1.5 }}>Choose a lane, a ship and a fuel. The sea route is computed live and the CatBoost model prices the voyage in fuel, money and carbon.</p>

          <div className="panel" style={{ marginTop: 18, display: 'grid', gap: 13, padding: '22px 20px 18px' }}>
            <Seg options={[{ value: 'corridor', label: 'Green corridors' }, { value: 'custom', label: 'Any port' }]} value={mode} onChange={setMode} />
            {mode === 'corridor' ? (
              <label className="field">
                <span className="label">Corridor</span>
                <select className="select" value={routeId} onChange={(e) => setRouteId(e.target.value)}>
                  {Object.entries(routes).map(([k, r]) => <option key={k} value={k}>{r.name}</option>)}
                </select>
              </label>
            ) : (
              <>
                <PortPicker label="Origin" ports={ports} allPorts={allPorts} value={from} onPick={setFrom} />
                <PortPicker label="Destination" ports={ports} allPorts={allPorts} value={to} onPick={setTo} />
              </>
            )}

            <div className="field">
              <span className="label">Avoid</span>
              <div className="chips">
                {[['suez', 'Suez'], ['panama', 'Panama'], ['malacca', 'Malacca']].map(([k, l]) => (
                  <button key={k} type="button" className={`chip ${avoid[k] ? 'on' : ''}`} style={{ '--c': '#ff5f6d' }}
                    aria-pressed={avoid[k]} title={k === 'suez' ? 'Closes the Suez Canal and Bab-el-Mandeb' : `Closes the ${l} ${k === 'panama' ? 'Canal' : 'Strait'}`}
                    onClick={() => setAvoid((a) => ({ ...a, [k]: !a[k] }))}>
                    <i />{l}
                  </button>
                ))}
              </div>
            </div>

            <label className="field">
              <span className="label">Vessel</span>
              <select className="select" value={vesselId} onChange={(e) => setVesselId(e.target.value)}>
                {vessels.map((v) => <option key={v.vessel_id} value={v.vessel_id}>{v.vessel_name} — {v.vessel_type}</option>)}
              </select>
            </label>

            <div className="field">
              <span className="label">Fuel</span>
              <div className="chips">
                {Object.keys(fuels).map((f) => (
                  <button key={f} type="button" className={`chip ${fuel === f ? 'on' : ''}`} style={{ '--c': FUEL_COLORS[f] }} onClick={() => setFuel(f)}>
                    <i />{f}
                  </button>
                ))}
              </div>
            </div>

            <Range label="Speed over ground" value={speed} min={vessel?.min_speed ?? 8} max={vessel?.max_speed ?? 22} step={0.5} onChange={setSpeed} format={(v) => `${v.toFixed(1)} kn`} />
            <div className="field">
              <span className="label">Sea state</span>
              <Seg options={['Calm', 'Moderate', 'Stormy']} value={weather} onChange={setWeather} />
            </div>
          </div>
        </div>

        <div />

        {/* ---- right: readout ---- */}
        <div className="chapter-enter" style={{ display: 'grid', gap: 18 }}>
          <div className="panel">
            <div className="label">Route {routing && <span className="signal blink">· computing</span>}</div>
            <div style={{ fontSize: 17, marginTop: 12, fontWeight: 300 }}>{route ? `${route.origin.name} → ${route.destination.name}` : '—'}</div>
            {routeErr && (
              <div className="sub" style={{ marginTop: 10, fontSize: 13, lineHeight: 1.45, color: 'var(--amber)' }}>
                ⚠ {routeErr}. Turn a passage back on or pick other ports.
              </div>
            )}
            <div className="stat-row" style={{ marginTop: 20, gap: 20, gridTemplateColumns: '1fr 1fr' }}>
              <div className="stat sm"><span className="label">Distance</span><div className="num"><Count value={distance} />{distance && <span className="unit">NM</span>}</div></div>
              <div className="stat sm"><span className="label">At sea</span><div className="num"><Count value={days} decimals={1} />{days && <span className="unit">DAYS</span>}</div></div>
            </div>
            <div className="sub mono muted" style={{ fontSize: 11, marginTop: 14, letterSpacing: '0.08em' }}>
              {!route ? '' : route.straits_passed?.length ? `VIA ${route.straits_passed.join(' · ').toUpperCase()}` : 'OPEN WATER'}
            </div>
            {directNm != null && distance != null && (
              <div className="sub mono" style={{ fontSize: 11, marginTop: 6, letterSpacing: '0.08em', color: distance - directNm > 1 ? 'var(--amber)' : 'var(--ink-2)' }}>
                {distance - directNm > 1
                  ? `DETOUR +${fmt.t(distance - directNm, 0)} NM · +${((distance - directNm) / speed / 24).toFixed(1)} DAYS VS DIRECT`
                  : 'NO DETOUR · DIRECT ROUTE ALREADY CLEAR'}
              </div>
            )}
            {route?.grid_carbon_intensity && (
              <div className="sub mono muted" style={{ fontSize: 11, marginTop: 8, letterSpacing: '0.06em' }}>
                SHORE GRID · {route.grid_carbon_intensity.avg_gco2_per_kwh} gCO₂e/kWh ({route.grid_carbon_intensity.origin_country} {Math.round(route.grid_carbon_intensity.origin_gco2_per_kwh)} · {route.grid_carbon_intensity.dest_country} {Math.round(route.grid_carbon_intensity.dest_gco2_per_kwh)})
              </div>
            )}
            {metocean && (
              <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--line)' }}>
                <div className="label" style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>Live sea-state · {metocean.sea_state_label} (Bft {Math.round(metocean.avg_beaufort)})</span>
                  <span style={{ color: 'var(--signal)' }}>{metocean.weather_factor}×</span>
                </div>
                <div className="sub mono muted" style={{ fontSize: 11, marginTop: 5 }}>
                  Hs {metocean.avg_wave_height_m}m · Wind {metocean.avg_wind_knots}kt · Current {metocean.avg_current_knots}kt · {metocean.source}
                </div>
                {metocean.sea_regions?.length > 0 && (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
                    {metocean.sea_regions.map((sr) => (
                      <span key={sr.sea_region} className="mono" style={{ fontSize: 10, padding: '3px 7px', borderRadius: 4, border: '1px solid var(--line)', color: 'var(--ink-2)' }}
                        title={`Hs ${sr.avg_wave_height_m}m (max ${sr.max_wave_height_m}m) · Wind ${sr.avg_wind_knots}kt · Sea Level ${sr.avg_sea_level_m ?? '—'}m`}>
                        {sr.sea_region} · {sr.avg_wave_height_m}m ({sr.weather_factor}×)
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
              <div className="stat">
                <span className="label">Predicted fuel</span>
                <div className="num"><Count value={pred?.predicted_fuel_tons} decimals={1} /><span className="unit">T</span></div>
                <div className="sub">{pred ? `95% band ${fmt.t(pred.confidence_interval_tons[0])}–${fmt.t(pred.confidence_interval_tons[1])} t` : '…'}</div>
              </div>
              <GradeRing grade={pred?.cii_grade} size={118} sub={pred ? `CII ${pred.attained_cii}` : 'IMO CII'} />
            </div>
            <div className="rule" />
            <div className="stat-row" style={{ gap: 20, gridTemplateColumns: '1fr 1fr' }}>
              <div className="stat sm"><span className="label">CO₂e well-to-wake</span><div className="num" style={{ fontSize: 28 }}><Count value={pred?.lifecycle_ghg_emissions_tons} decimals={1} /><span className="unit">T</span></div></div>
              <div className="stat sm"><span className="label">Fuel bill</span><div className="num" style={{ fontSize: 28 }}><Count value={pred?.fuel_cost_usd} prefix="$" /></div></div>
            </div>
            <div className="rule" />
            <div className="label" style={{ marginBottom: 8 }}>Fuel vs speed · model sweep</div>
            <SpeedCurve points={curve} current={speed} />
          </div>
        </div>
      </div>
    </section>
  );
}
