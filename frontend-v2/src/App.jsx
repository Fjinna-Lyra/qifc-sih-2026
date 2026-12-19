import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api } from './api.js';
import { CAMERA, CHAPTERS, CORRIDOR_PORTS } from './constants.js';
import GlobeView from './components/GlobeView.jsx';
import Boot from './components/Boot.jsx';
import { ChapterBoundary, Offline, Toast } from './components/ui.jsx';
import Mission from './chapters/Mission.jsx';
import Voyage from './chapters/Voyage.jsx';
import Fleet from './chapters/Fleet.jsx';
import Fuels from './chapters/Fuels.jsx';
import Proof from './chapters/Proof.jsx';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export default function App() {
  const [chapter, setChapter] = useState(0);
  const [data, setData] = useState({ health: null, fuels: null, vessels: [], routes: {}, ports: [], portIndex: {}, benchmarks: null });
  const [steps, setSteps] = useState([
    { label: 'LINK · FASTAPI BACKEND', value: null },
    { label: 'CATBOOST FUEL PREDICTOR', value: null },
    { label: 'GLOBAL PORT REGISTRY', value: null },
    { label: 'FLEET · FUELS · CORRIDORS', value: null },
    { label: 'OPTIMISERS · QIEA · NSGA-II · QPSO · HYBRID', value: null },
  ]);
  const [booted, setBooted] = useState(false);
  const [online, setOnline] = useState(false);
  const [error, setError] = useState(null);
  const [voyageScene, setVoyageScene] = useState(null); // {path, from, to}
  const [liveVoyage, setLiveVoyage] = useState(null); // {origin, destination, distance_nm, weather_factor, sea_state_label}
  const [clock, setClock] = useState(new Date());

  const step = (i, value, err) => setSteps((s) => s.map((x, j) => (j === i ? { ...x, value, error: err } : x)));

  // Load everything the chapters need. Every boot line is a real call resolving.
  const loaded = useRef(false);
  const loading = useRef(false);
  const loadData = useCallback(async ({ animate = false } = {}) => {
    if (loading.current) return false;
    loading.current = true;
    try {
      const health = await api.health();
      setOnline(true);
      step(0, 'ONLINE');
      if (animate) await sleep(250);
      step(1, `R² ${health.model_test_r2}`);
      const ports = await api.ports();
      const portIndex = Object.fromEntries(ports.map((p) => [p.unlocode, p]));
      const main = ports.filter((p) => p.isMainPort);
      step(2, `${ports.length.toLocaleString()} PORTS · ${main.length} MAJOR`);
      const [fuels, vessels, routes, benchmarks] = await Promise.all([
        api.fuels(),
        api.vessels(),
        api.routes(),
        api.benchmarks().catch(() => null),
      ]);
      step(3, `${vessels.length} VESSELS · ${Object.keys(fuels).length} FUELS · ${Object.keys(routes).length} LANES`);
      if (animate) await sleep(250);
      step(4, 'ARMED');
      setData({ health, fuels, vessels, routes, ports: main, portIndex, benchmarks });
      loaded.current = true;
      setError(null);
      return true;
    } catch (e) {
      setOnline(false);
      step(0, 'OFFLINE · START BACKEND :8000', true);
      setError('Backend offline — run start-project.bat');
      return false;
    } finally {
      loading.current = false;
    }
  }, []);

  useEffect(() => {
    let alive = true;
    (async () => {
      const t0 = performance.now();
      await loadData({ animate: true });
      await sleep(Math.max(0, 2600 - (performance.now() - t0)));
      if (alive) setBooted(true);
    })();
    const id = setInterval(() => setClock(new Date()), 1000);
    return () => { alive = false; clearInterval(id); };
  }, [loadData]);

  // Health ping; if the backend comes back after an offline start, reconnect by itself.
  useEffect(() => {
    const id = setInterval(() => {
      api.health()
        .then(() => { setOnline(true); if (!loaded.current) loadData(); })
        .catch(() => setOnline(false));
    }, 5000);
    return () => clearInterval(id);
  }, [loadData]);

  const go = useCallback((i) => setChapter(Math.max(0, Math.min(CHAPTERS.length - 1, i))), []);
  useEffect(() => {
    const onKey = (e) => {
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return;
      if (e.key === 'ArrowRight') go(chapter + 1);
      if (e.key === 'ArrowLeft') go(chapter - 1);
      if (/^[1-5]$/.test(e.key)) go(Number(e.key) - 1);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [chapter, go]);

  const id = CHAPTERS[chapter].id;

  // ---------- Globe scene for the current chapter ----------
  const corridorArcs = useMemo(
    () =>
      Object.values(CORRIDOR_PORTS)
        .map(([a, b]) => [data.portIndex[a], data.portIndex[b]])
        .filter(([a, b]) => a && b)
        .map(([a, b]) => ({ sLat: a.lat, sLng: a.lng, eLat: b.lat, eLng: b.lng })),
    [data.portIndex]
  );
  const portDots = useMemo(
    () => data.ports.map((p) => ({ lat: p.lat, lng: p.lng, name: p.name, code: p.unlocode, r: p.tier === 'Large' ? 0.2 : 0.13, color: 'rgba(92,242,230,0.55)' })),
    [data.ports]
  );

  const scene = useMemo(() => {
    if (id === 'voyage' && voyageScene) {
      const { from, to, path } = voyageScene;
      const mid = path[Math.floor(path.length / 2)] || [from.lng, from.lat];
      const span = Math.hypot(from.lat - to.lat, from.lng - to.lng);
      return {
        camera: { lat: mid[1], lng: mid[0], altitude: Math.min(2.6, Math.max(1.25, span / 17)) },
        arcs: [],
        path,
        rings: [from, to].map((p) => ({ lat: p.lat, lng: p.lng })),
        ports: [...portDots, ...[from, to].map((p) => ({ lat: p.lat, lng: p.lng, name: p.name, code: p.unlocode, r: 0.45, alt: 0.03, color: '#ffb547' }))],
        pins: [
          { lat: from.lat, lng: from.lng, label: `⚓ ${from.name.split(' (')[0]}`, color: '#5cf2e6' },
          { lat: mid[1], lng: mid[0], label: '🚢', color: '#ffffff', alt: 0.05 },
          { lat: to.lat, lng: to.lng, label: `🏁 ${to.name.split(' (')[0]}`, color: '#ffd23f' },
        ],
        autoRotate: false,
      };
    }
    return {
      camera: CAMERA[id],
      arcs: id === 'mission' || id === 'fleet' ? corridorArcs : [],
      path: null,
      rings: id === 'mission' ? corridorArcs.map((a) => ({ lat: a.sLat, lng: a.sLng })) : [],
      ports: portDots,
      pins: [],
      autoRotate: id !== 'voyage',
    };
  }, [id, voyageScene, corridorArcs, portDots]);

  const layerClass = { mission: 'hero', voyage: '', fleet: 'dim', fuels: 'dim', proof: 'dim' }[id];

  const shared = { data, go, setError, liveVoyage, onLiveVoyage: setLiveVoyage };

  return (
    <div className={`stage letterbox ${id === 'mission' && booted ? 'on' : ''}`}>
      <div className={`globe-layer ${layerClass}`}>
        <GlobeView {...scene} />
      </div>
      <div className="vignette" />
      <div className="grain" />

      <header className="hud-top">
        <button className="brand" onClick={() => go(0)}>
          <div className="brand-mark"><span /></div>
          <div style={{ textAlign: 'left' }}>
            <div className="brand-name">QIFC</div>
            <div className="brand-sub">FLEET INTELLIGENCE</div>
          </div>
        </button>
        <div className="hud-meta">
          <span className="hide-sm">{clock.toISOString().slice(11, 19)} UTC</span>
          <span className="hide-sm">MODEL R² {data.health?.model_test_r2 ?? '—'}</span>
          <span><i className={`dot ${online ? 'on' : 'off'}`} />{online ? 'LINK ACTIVE' : 'NO LINK'}</span>
        </div>
      </header>

      {booted && (
        <main key={id}>
          <ChapterBoundary key={id} onHome={() => go(0)}>
            {id === 'mission' && <Mission {...shared} online={online} />}
            {id !== 'mission' && !data.fuels && <Offline onRetry={() => loadData()} />}
            {data.fuels && id === 'voyage' && <Voyage {...shared} onScene={setVoyageScene} />}
            {data.fuels && id === 'fleet' && <Fleet {...shared} />}
            {data.fuels && id === 'fuels' && <Fuels {...shared} />}
            {data.fuels && id === 'proof' && <Proof {...shared} />}
          </ChapterBoundary>
        </main>
      )}

      {id === 'mission' && <div className="side-index"><strong>0{chapter + 1}</strong>/ 0{CHAPTERS.length} · {CHAPTERS[chapter].label.toUpperCase()}</div>}
      <nav className="dock">
        {CHAPTERS.map((c, i) => (
          <button key={c.id} className={i === chapter ? 'active' : ''} onClick={() => go(i)}>
            <b>0{i + 1}</b>{c.label}
          </button>
        ))}
      </nav>
      <div className="dock-hint label">← → TO NAVIGATE</div>

      <Toast error={error} onClose={() => setError(null)} />
      <Boot steps={steps} done={booted} onSkip={() => setBooted(true)} />
    </div>
  );
}
