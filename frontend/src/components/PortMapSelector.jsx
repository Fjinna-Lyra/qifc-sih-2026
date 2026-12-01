import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, Route } from 'lucide-react';
import { api } from '../api/client';

function splitAntimeridian(coords) {
  if (!coords || coords.length < 2) return [];
  const segments = [[]];
  for (let i = 0; i < coords.length; i += 1) {
    const pt = [coords[i][1], coords[i][0]];
    const cur = segments[segments.length - 1];
    if (cur.length > 0) {
      const prevLng = cur[cur.length - 1][1];
      if (Math.abs(pt[1] - prevLng) > 180) {
        segments.push([pt]);
        continue;
      }
    }
    cur.push(pt);
  }
  return segments.filter((s) => s.length >= 2);
}

export default function PortMapSelector({
  ports = [],
  originId,
  destId,
  onSelectRoute,
}) {
  const mapElRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef({});
  const routeLayerRef = useRef(null);
  const panelRef = useRef(null);
  const canvasRendererRef = useRef(null);

  const [panelOpen, setPanelOpen] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 768 : true
  );
  const [originQuery, setOriginQuery] = useState('');
  const [destQuery, setDestQuery] = useState('');
  const [seaRoute, setSeaRoute] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const portsById = useMemo(
    () => Object.fromEntries(ports.map((p) => [p.id, p])),
    [ports]
  );

  const orderedPorts = useMemo(
    () => [...ports.filter((p) => !p.isMainPort), ...ports.filter((p) => p.isMainPort)],
    [ports]
  );

  const fuse = useMemo(() => {
    if (!window.Fuse) return null;
    return new window.Fuse(ports, {
      keys: ['unlocode', 'name', 'city', 'country'],
      threshold: 0.3,
      ignoreLocation: true,
    });
  }, [ports]);

  const filterPorts = (query, selectedId) => {
    const selected = selectedId ? portsById[selectedId] : null;
    let list;
    if (query.trim() && fuse) {
      list = fuse.search(query.trim(), { limit: 60 }).map((r) => r.item);
    } else if (query.trim()) {
      const low = query.trim().toLowerCase();
      list = ports
        .filter((p) => p.name.toLowerCase().includes(low) || p.country.toLowerCase().includes(low))
        .slice(0, 60);
    } else {
      list = ports.filter((p) => p.isMainPort).slice(0, 100);
    }
    if (selected && !list.some((p) => p.id === selected.id)) {
      return [selected, ...list];
    }
    return list;
  };

  const originOptions = useMemo(() => filterPorts(originQuery, originId), [originQuery, originId, ports, fuse]);
  const destOptions = useMemo(() => filterPorts(destQuery, destId), [destQuery, destId, ports, fuse]);

  const getMarkerStyle = (p) => {
    if (p.id === originId) return { radius: 10, fillColor: '#10b981', color: '#ffffff', weight: 3, fillOpacity: 1 };
    if (p.id === destId) return { radius: 10, fillColor: '#2563eb', color: '#ffffff', weight: 3, fillOpacity: 1 };
    if (p.isMainPort) return { radius: 7, fillColor: '#f4b160', color: '#ffffff', weight: 2, fillOpacity: 0.96 };
    return { radius: 6, fillColor: '#6f68c3', color: '#ffffff', weight: 2, fillOpacity: 0.9 };
  };

  // Initialize Leaflet map with bottom-right zoom & world bounds
  useEffect(() => {
    const L = window.L;
    if (!L || !mapElRef.current || mapRef.current) return;

    const worldBounds = L.latLngBounds([[-85, -180], [85, 180]]);
    const map = L.map(mapElRef.current, {
      zoomControl: false,
      minZoom: 2,
      maxZoom: 16,
      maxBounds: worldBounds,
      maxBoundsViscosity: 1.0,
      worldCopyJump: false,
    }).setView([20, 15], 2);

    L.control.zoom({ position: 'bottomright' }).addTo(map);

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      noWrap: true,
      bounds: worldBounds,
    }).addTo(map);

    canvasRendererRef.current = L.canvas({ padding: 0.5 });
    routeLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    if (panelRef.current) {
      L.DomEvent.disableClickPropagation(panelRef.current);
      L.DomEvent.disableScrollPropagation(panelRef.current);
    }

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Plot individual canvas markers (no clustering)
  useEffect(() => {
    const L = window.L;
    const map = mapRef.current;
    const renderer = canvasRendererRef.current;
    if (!L || !map || !renderer) return;

    Object.values(markersRef.current).forEach((m) => map.removeLayer(m));
    markersRef.current = {};

    window.__cargoesShipFrom = (id) => {
      map.closePopup();
      setPanelOpen(true);
      onSelectRoute(id, destId === id ? null : destId, null);
    };
    window.__cargoesShipTo = (id) => {
      map.closePopup();
      setPanelOpen(true);
      if (originId !== id) onSelectRoute(originId, id, null);
    };

    orderedPorts.forEach((p) => {
      const style = getMarkerStyle(p);
      const marker = L.circleMarker([p.lat, p.lng], { renderer, ...style }).addTo(map);

      marker.on('mouseover', () => {
        map.getContainer().style.cursor = 'pointer';
        marker.setRadius(getMarkerStyle(p).radius + 2);
      });
      marker.on('mouseout', () => {
        map.getContainer().style.cursor = '';
        marker.setRadius(getMarkerStyle(p).radius);
      });
      marker.on('click', () => {
        setPanelOpen(true);
        if (!originId) {
          onSelectRoute(p.id, null, null);
        } else if (!destId) {
          if (p.id !== originId) {
            onSelectRoute(originId, p.id, null);
          }
        } else {
          // 3rd click starts over: new origin, clear destination
          onSelectRoute(p.id, null, null);
        }
      });

      marker.bindPopup(`
        <div style="min-width:190px; font-size:12px; color:#0f172a;">
          <div style="font-weight:700;">${p.name}</div>
          <div style="font-size:11px; color:#64748b; margin-top:2px;">${p.country} · ${p.type}</div>
          <div style="font-family:monospace; font-size:11px; color:#334155; margin-top:4px;">UN/LOCODE: ${p.unlocode || p.id}</div>
          <div style="display:flex; gap:6px; margin-top:8px;">
            <button type="button" onclick="window.__cargoesShipFrom('${p.id}')" style="flex:1; padding:6px 8px; border-radius:7px; border:1px solid #e2e8f0; background:#f8fafc; color:#0f172a; font-size:11px; font-weight:600; cursor:pointer;">Ship from here</button>
            <button type="button" onclick="window.__cargoesShipTo('${p.id}')" style="flex:1; padding:6px 8px; border-radius:7px; border:none; background:#f4b160; color:#0f172a; font-size:11px; font-weight:600; cursor:pointer;">Ship to here</button>
          </div>
        </div>
      `);

      markersRef.current[p.id] = marker;
    });
  }, [orderedPorts, originId, destId, onSelectRoute]);

  const handleComputeRoute = async () => {
    const orig = portsById[originId];
    const dest = portsById[destId];
    if (!orig || !dest) return;

    setLoading(true);
    setError(null);
    try {
      const res = await api.getSeaRoute({
        from: orig.unlocode || orig.id,
        to: dest.unlocode || dest.id,
        speedKnots: 14,
      });
      setSeaRoute(res);
      onSelectRoute(orig.id, dest.id, res.distance_nm);
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || 'Route calculation failed');
    } finally {
      setLoading(false);
    }
  };

  const handleClear = () => {
    setOriginQuery('');
    setDestQuery('');
    setSeaRoute(null);
    setError(null);
    if (routeLayerRef.current) routeLayerRef.current.clearLayers();
    onSelectRoute('', '', null);
  };

  // Draw static white-outlined route polyline with antimeridian split & fitBounds
  useEffect(() => {
    const L = window.L;
    const map = mapRef.current;
    const layer = routeLayerRef.current;
    if (!L || !map || !layer) return;

    layer.clearLayers();
    const coords = seaRoute?.geojson?.geometry?.coordinates;
    if (!coords || coords.length < 2) return;

    const segs = splitAntimeridian(coords);
    segs.forEach((latLngs) => {
      L.polyline(latLngs, { color: '#ffffff', weight: 6, opacity: 0.9, lineCap: 'round', lineJoin: 'round' }).addTo(layer);
      L.polyline(latLngs, { color: '#2563eb', weight: 3.5, opacity: 0.95, lineCap: 'round', lineJoin: 'round' }).addTo(layer);
    });

    const allLatLngs = segs.flat();
    if (allLatLngs.length >= 2) {
      map.fitBounds(L.latLngBounds(allLatLngs), { padding: [50, 50] });
    }
  }, [seaRoute]);

  return (
    <div className="relative w-full h-[560px] rounded-2xl overflow-hidden border border-slate-200 bg-[#b8dce0]">
      <style>{`
        .cargoes-map .leaflet-tile-pane {
          filter: saturate(48%) brightness(105%) contrast(92%) hue-rotate(-6deg);
        }
        .cargoes-map .leaflet-control-zoom {
          border: 1px solid #e2e8f0 !important;
          border-radius: 12px !important;
          overflow: hidden;
          box-shadow: 0 4px 16px rgba(15, 23, 42, 0.12) !important;
        }
        .cargoes-map .leaflet-control-zoom a {
          background: #ffffff !important;
          color: #1e293b !important;
          width: 34px !important;
          height: 34px !important;
          line-height: 34px !important;
          border-bottom: 1px solid #f1f5f9 !important;
        }
        .cargoes-map .leaflet-control-attribution {
          background: rgba(255, 255, 255, 0.88) !important;
          color: #475569 !important;
          border-top-left-radius: 8px;
          padding: 2px 8px !important;
          font-size: 11px !important;
        }
      `}</style>

      {/* Collapsible White "Plan shipment" Pill / Card */}
      <div
        ref={panelRef}
        className="absolute top-3.5 left-3.5 z-[1000] w-[320px] max-w-[calc(100%-28px)] bg-white border border-slate-200 rounded-2xl shadow-[0_10px_28px_rgba(15,23,42,0.12)] overflow-hidden text-slate-900"
      >
        <button
          type="button"
          aria-expanded={panelOpen}
          aria-controls="react-shipment-body"
          onClick={() => setPanelOpen((v) => !v)}
          className="w-full flex items-center justify-between px-3.5 py-2.5 bg-white text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 rounded-2xl"
        >
          <span className="flex items-center gap-2.5">
            <span className="w-7 h-7 rounded-lg bg-amber-500 text-white flex items-center justify-center flex-shrink-0">
              <Route className="w-4 h-4" strokeWidth={2} />
            </span>
            <span className="text-sm font-bold text-slate-900">Plan shipment</span>
          </span>
          <ChevronDown
            className={`w-4 h-4 text-slate-500 transition-transform duration-200 ${panelOpen ? 'rotate-180' : ''}`}
          />
        </button>

        <div
          id="react-shipment-body"
          className={`transition-[max-height,opacity] duration-200 ease-out overflow-hidden ${
            panelOpen ? 'max-h-[420px] opacity-100 border-t border-slate-100 px-3.5 py-3' : 'max-h-0 opacity-0 px-3.5'
          }`}
        >
          <div className="space-y-2">
            <p className="text-[11px] text-slate-500">
              Tap a port to set origin, tap another to set destination.
            </p>
            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">Origin port</label>
              <input
                type="text"
                value={originQuery}
                onChange={(e) => setOriginQuery(e.target.value)}
                placeholder="Search origin (name, UN/LOCODE)..."
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-slate-50 text-xs text-slate-900 mb-1 focus:outline-none focus:border-blue-600 focus:bg-white"
              />
              <select
                value={originId || ''}
                onChange={(e) => onSelectRoute(e.target.value, destId, null)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-slate-50 text-xs text-slate-900 focus:outline-none focus:border-blue-600"
              >
                <option value="">Select origin port...</option>
                {originOptions.map((p) => (
                  <option key={`o-${p.id}`} value={p.id}>
                    {p.name} ({p.unlocode || p.id}) · {p.country}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">Destination port</label>
              <input
                type="text"
                value={destQuery}
                onChange={(e) => setDestQuery(e.target.value)}
                placeholder="Search destination (name, UN/LOCODE)..."
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-slate-50 text-xs text-slate-900 mb-1 focus:outline-none focus:border-blue-600 focus:bg-white"
              />
              <select
                value={destId || ''}
                onChange={(e) => onSelectRoute(originId, e.target.value, null)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 bg-slate-50 text-xs text-slate-900 focus:outline-none focus:border-blue-600"
              >
                <option value="">Select destination port...</option>
                {destOptions.map((p) => (
                  <option key={`d-${p.id}`} value={p.id}>
                    {p.name} ({p.unlocode || p.id}) · {p.country}
                  </option>
                ))}
              </select>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-2 text-xs text-slate-700">
              {error ? (
                <span className="text-rose-600">{error}</span>
              ) : seaRoute ? (
                <div>
                  <strong className="text-slate-900">{seaRoute.distance_nm.toLocaleString()} nm</strong> ({seaRoute.distance_km.toLocaleString()} km)
                  <div className="text-slate-500">Est. transit: {seaRoute.transit_days} days at {seaRoute.speed_knots} kts</div>
                </div>
              ) : (
                <span className="text-slate-500">Select two ports to compute a sea route.</span>
              )}
            </div>

            <div className="flex items-center gap-2.5 pt-0.5">
              <button
                type="button"
                onClick={handleComputeRoute}
                disabled={loading || !originId || !destId}
                className="flex-1 py-2 px-3 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 text-white text-xs font-semibold transition-colors"
              >
                {loading ? 'Computing...' : 'Compute sea route'}
              </button>
              <button
                type="button"
                onClick={handleClear}
                className="text-xs text-slate-500 hover:text-slate-900 px-1.5 py-1"
              >
                Clear
              </button>
            </div>
          </div>
        </div>
      </div>

      <div ref={mapElRef} className="cargoes-map w-full h-full" />
    </div>
  );
}
