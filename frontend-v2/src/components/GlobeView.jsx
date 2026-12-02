import { useEffect, useMemo, useRef, useState } from 'react';
import Globe from 'react-globe.gl';
import * as THREE from 'three';

// Holographic dot-matrix Earth. Everything is local: country polygons come from
// /countries.geojson (Natural Earth, public domain), no texture downloads.
export default function GlobeView({ camera, arcs = [], path = null, ports = [], rings = [], pins = [], autoRotate = true, onReady }) {
  const ref = useRef();
  const [countries, setCountries] = useState([]);
  const [size, setSize] = useState({ w: window.innerWidth, h: window.innerHeight });

  useEffect(() => {
    fetch('/countries.geojson').then((r) => r.json()).then((g) => setCountries(g.features)).catch(() => setCountries([]));
    const onResize = () => setSize({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  const material = useMemo(
    () => new THREE.MeshPhongMaterial({ color: new THREE.Color('#0a2236'), emissive: new THREE.Color('#03101c'), shininess: 10, transparent: true, opacity: 0.96 }),
    []
  );

  // Each chapter flies the camera to its own view.
  useEffect(() => {
    const g = ref.current;
    if (!g || !camera) return;
    g.pointOfView(camera, 2400);
  }, [camera]);

  useEffect(() => {
    const g = ref.current;
    if (!g) return;
    const c = g.controls();
    c.autoRotate = autoRotate;
    c.autoRotateSpeed = 0.35;
    c.enableZoom = false;
    c.enableDamping = true;
  }, [autoRotate, countries.length]);

  const pathData = useMemo(() => (path ? [{ coords: path }] : []), [path]);

  return (
    <Globe
      ref={ref}
      width={size.w}
      height={size.h}
      backgroundColor="rgba(0,0,0,0)"
      globeMaterial={material}
      showAtmosphere
      atmosphereColor="#5cf2e6"
      atmosphereAltitude={0.16}
      onGlobeReady={() => {
        ref.current?.pointOfView(camera, 0);
        onReady?.();
      }}
      /* land as hex dot matrix */
      hexPolygonsData={countries}
      hexPolygonResolution={3}
      hexPolygonMargin={0.5}
      hexPolygonUseDots
      hexPolygonColor={() => 'rgba(175, 240, 250, 0.78)'}
      hexPolygonAltitude={0.004}
      /* main ports */
      pointsData={ports}
      pointLat="lat"
      pointLng="lng"
      pointColor={(p) => p.color || 'rgba(92,242,230,0.85)'}
      pointAltitude={(p) => p.alt ?? 0.012}
      pointRadius={(p) => p.r ?? 0.22}
      pointsMerge={false}
      pointLabel={(p) => `<div style="font:11px JetBrains Mono,monospace;letter-spacing:.12em;background:rgba(2,5,10,.85);border:1px solid rgba(92,242,230,.4);padding:6px 9px;color:#e8f1f5">${p.name}<span style="color:#5cf2e6"> · ${p.code || ''}</span></div>`}
      /* corridor arcs */
      arcsData={arcs}
      arcStartLat="sLat"
      arcStartLng="sLng"
      arcEndLat="eLat"
      arcEndLng="eLng"
      arcColor={(a) => a.color || ['rgba(92,242,230,0.05)', 'rgba(92,242,230,0.95)']}
      arcAltitudeAutoScale={0.35}
      arcStroke={(a) => a.stroke ?? 0.45}
      arcDashLength={0.45}
      arcDashGap={0.6}
      arcDashInitialGap={() => Math.random()}
      arcDashAnimateTime={3200}
      /* routed voyage */
      pathsData={pathData}
      pathPoints="coords"
      pathPointLat={(p) => p[1]}
      pathPointLng={(p) => p[0]}
      pathPointAlt={0.008}
      pathColor={() => ['#5cf2e6', '#ffd23f']}
      pathStroke={5}
      pathDashLength={0.06}
      pathDashGap={0.008}
      pathDashAnimateTime={14000}
      pathTransitionDuration={1600}
      /* labelled pins */
      htmlElementsData={pins}
      htmlLat="lat"
      htmlLng="lng"
      htmlAltitude={(d) => d.alt ?? 0.02}
      htmlElement={(d) => {
        // globe.gl moves the outer element with its own CSS transform,
        // so all styling/animation lives on the inner node.
        const wrap = document.createElement('div');
        const el = document.createElement('div');
        el.className = 'pin';
        el.style.background = d.color || '#ffd23f';
        el.textContent = d.label;
        wrap.appendChild(el);
        return wrap;
      }}
      /* pulses */
      ringsData={rings}
      ringLat="lat"
      ringLng="lng"
      ringColor={() => (t) => `rgba(92,242,230,${1 - t})`}
      ringMaxRadius={3.2}
      ringPropagationSpeed={1.6}
      ringRepeatPeriod={1400}
    />
  );
}
