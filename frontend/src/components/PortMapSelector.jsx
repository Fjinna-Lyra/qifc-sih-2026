import React, { useEffect, useMemo, useRef, useState } from 'react';
import { MapPin, Play, Search, Truck, Ship, AlertCircle } from 'lucide-react';
import { api } from '../api/client';
import { Panel } from './Panel';

export default function PortMapSelector({
  ports = [],
  originId,
  destId,
  onSelectRoute,
}) {
  const mapElRef = useRef(null);
  const mapRef = useRef(null);
  const clusterRef = useRef(null);
  const markersRef = useRef({});
  const routeLayerRef = useRef(null);
  const animTimerRef = useRef(null);
  const animMarkerRef = useRef(null);

  const [tierFilter, setTierFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [speedKnots, setSpeedKnots] = useState(14);
  const [avoidSuez, setAvoidSuez] = useState(false);
  const [avoidPanama, setAvoidPanama] = useState(false);
  const [avoidMalacca, setAvoidMalacca] = useState(false);
  const [pickupAddress, setPickupAddress] = useState('');
  const [deliveryAddress, setDeliveryAddress] = useState('');
  const [includeRail, setIncludeRail] = useState(false);

  const [seaRoute, setSeaRoute] = useState(null);
  const [pickupLeg, setPickupLeg] = useState(null);
  const [deliveryLeg, setDeliveryLeg] = useState(null);
  const [loadingRoute, setLoadingRoute] = useState(false);
  const [routeError, setRouteError] = useState(null);

  const portsById = useMemo(
    () => Object.fromEntries(ports.map((p) => [p.id, p])),
    [ports]
  );

  const filteredPorts = useMemo(() => {
    return ports.filter((p) => {
      if (tierFilter === 'Main' && !p.isMainPort) return false;
      if (tierFilter === 'Medium' && p.tier !== 'Medium') return false;
      return true;
    });
  }, [ports, tierFilter]);

  const searchResults = useMemo(() => {
    const q = searchQuery.trim();
    if (!q) return filteredPorts.filter((p) => p.isMainPort).slice(0, 60);
    if (q.length === 2) {
      const cc = filteredPorts.filter((p) => p.country.toUpperCase() === q.toUpperCase());
      if (cc.length > 0) return cc.slice(0, 100);
    }
    if (window.Fuse) {
      const fuse = new window.Fuse(filteredPorts, {
        keys: ['unlocode', 'name', 'city', 'country'],
        threshold: 0.3,
        ignoreLocation: true,
      });
      return fuse.search(q, { limit: 80 }).map((r) => r.item);
    }
    const low = q.toLowerCase();
    return filteredPorts
      .filter((p) => p.name.toLowerCase().includes(low) || p.country.toLowerCase().includes(low))
      .slice(0, 80);
  }, [filteredPorts, searchQuery]);

  // Initialize Leaflet + MarkerCluster
  useEffect(() => {
    const L = window.L;
    if (!L || !mapElRef.current || mapRef.current) return;

    const map = L.map(mapElRef.current, { worldCopyJump: true }).setView([22, 20], 2);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    const cluster = L.markerClusterGroup
      ? L.markerClusterGroup({ chunkedLoading: true, maxClusterRadius: 42, disableClusteringAtZoom: 7 })
      : L.layerGroup();
    map.addLayer(cluster);
    routeLayerRef.current = L.layerGroup().addTo(map);

    mapRef.current = map;
    clusterRef.current = cluster;

    return () => {
      if (animTimerRef.current) clearInterval(animTimerRef.current);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Plot ports inside MarkerCluster
  useEffect(() => {
    const L = window.L;
    const cluster = clusterRef.current;
    if (!L || !cluster) return;

    cluster.clearLayers();
    markersRef.current = {};

    filteredPorts.forEach((p) => {
      const isOrig = p.id === originId;
      const isDest = p.id === destId;
      const style = isOrig
        ? { radius: 8, fillColor: '#10B981', color: '#FFFFFF', weight: 2, fillOpacity: 1 }
        : isDest
        ? { radius: 8, fillColor: '#0284C7', color: '#FFFFFF', weight: 2, fillOpacity: 1 }
        : p.isMainPort
        ? { radius: 5.5, fillColor: '#F59E0B', color: '#FFFFFF', weight: 1.5, fillOpacity: 0.95 }
        : { radius: 4, fillColor: '#64748B', color: '#FFFFFF', weight: 1, fillOpacity: 0.8 };

      const marker = L.circleMarker([p.lat, p.lng], style);
      marker.bindTooltip(`${p.name} (${p.unlocode || p.id}) · ${p.country}`);
      marker.bindPopup(`
        <div style="min-width:185px; font-size:12px; color:#111827;">
          <div style="font-weight:600;">${p.name}</div>
          <div style="font-size:11px; color:#4b5565;">${p.city}, ${p.country}</div>
          <div style="font-family:monospace; font-size:11px; margin-top:4px;">${p.unlocode || p.id} · ${p.type}</div>
        </div>
      `);
      marker.on('click', () => {
        if (!originId || (originId && destId)) {
          onSelectRoute(p.id, null, null);
        } else if (p.id !== originId) {
          onSelectRoute(originId, p.id, null);
        }
      });
      markersRef.current[p.id] = marker;
      cluster.addLayer(marker);
    });
  }, [filteredPorts, originId, destId, onSelectRoute]);

  // Compute Sea Route + Optional Door-to-Door Legs
  const computeRoutes = async () => {
    setLoadingRoute(true);
    setRouteError(null);
    try {
      let activeOrig = originId ? portsById[originId] : null;
      let activeDest = destId ? portsById[destId] : null;
      let pGeo = null;
      let dGeo = null;

      if (pickupAddress.trim()) {
        pGeo = await api.geocodeAddress(pickupAddress.trim());
        if (!activeOrig) activeOrig = await api.getNearestPort(pGeo.lat, pGeo.lng);
      }
      if (deliveryAddress.trim()) {
        dGeo = await api.geocodeAddress(deliveryAddress.trim());
        if (!activeDest) activeDest = await api.getNearestPort(dGeo.lat, dGeo.lng);
      }

      if (!activeOrig || !activeDest) {
        setRouteError('Select both Origin and Destination ports (or enter pickup & delivery addresses).');
        setLoadingRoute(false);
        return;
      }

      const sea = await api.getSeaRoute({
        from: activeOrig.unlocode || activeOrig.id,
        to: activeDest.unlocode || activeDest.id,
        speedKnots,
        avoidSuez,
        avoidPanama,
        avoidMalacca,
      });
      setSeaRoute(sea);
      onSelectRoute(activeOrig.id, activeDest.id, sea.distance_nm);

      if (pGeo) {
        const road1 = await api.getRoadRoute({
          fromLat: pGeo.lat,
          fromLng: pGeo.lng,
          toLat: activeOrig.lat,
          toLng: activeOrig.lng,
          includeRail,
        });
        setPickupLeg(road1);
      } else {
        setPickupLeg(null);
      }

      if (dGeo) {
        const road2 = await api.getRoadRoute({
          fromLat: activeDest.lat,
          fromLng: activeDest.lng,
          toLat: dGeo.lat,
          toLng: dGeo.lng,
          includeRail,
        });
        setDeliveryLeg(road2);
      } else {
        setDeliveryLeg(null);
      }
    } catch (err) {
      setRouteError(err?.response?.data?.detail || err.message || 'Route calculation failed');
    } finally {
      setLoadingRoute(false);
    }
  };

  // Auto-compute sea route when both ports are tapped
  useEffect(() => {
    if (originId && destId) {
      computeRoutes();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [originId, destId, speedKnots, avoidSuez, avoidPanama, avoidMalacca]);

  // Draw multi-leg polylines
  useEffect(() => {
    const L = window.L;
    const layer = routeLayerRef.current;
    if (!L || !layer) return;
    layer.clearLayers();

    if (pickupLeg?.geojson?.geometry?.coordinates) {
      L.polyline(pickupLeg.geojson.geometry.coordinates.map((c) => [c[1], c[0]]), { color: '#F59E0B', weight: 3.5 }).addTo(layer);
    }
    if (seaRoute?.geojson?.geometry?.coordinates) {
      L.polyline(seaRoute.geojson.geometry.coordinates.map((c) => [c[1], c[0]]), { color: '#0284C7', weight: 3.5 }).addTo(layer);
    }
    if (deliveryLeg?.geojson?.geometry?.coordinates) {
      L.polyline(deliveryLeg.geojson.geometry.coordinates.map((c) => [c[1], c[0]]), { color: '#8B5CF6', weight: 3.5 }).addTo(layer);
    }
  }, [seaRoute, pickupLeg, deliveryLeg]);

  const handlePlayRoute = () => {
    const L = window.L;
    const map = mapRef.current;
    if (!L || !map) return;

    const path = [
      ...(pickupLeg?.geojson?.geometry?.coordinates?.map((c) => [c[1], c[0]]) || []),
      ...(seaRoute?.geojson?.geometry?.coordinates?.map((c) => [c[1], c[0]]) || []),
      ...(deliveryLeg?.geojson?.geometry?.coordinates?.map((c) => [c[1], c[0]]) || []),
    ];
    if (path.length < 2) return;
    if (animTimerRef.current) clearInterval(animTimerRef.current);
    if (animMarkerRef.current) map.removeLayer(animMarkerRef.current);

    let idx = 0;
    animMarkerRef.current = L.circleMarker(path[0], { radius: 7, fillColor: '#10B981', color: '#FFFFFF', weight: 2, fillOpacity: 1 }).addTo(map);
    animTimerRef.current = setInterval(() => {
      idx += 1;
      if (idx >= path.length) {
        clearInterval(animTimerRef.current);
        return;
      }
      animMarkerRef.current.setLatLng(path[idx]);
    }, 55);
  };

  const mainCount = useMemo(() => ports.filter((p) => p.isMainPort).length, [ports]);

  return (
    <Panel className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border-subtle pb-3">
        <div>
          <h3 className="text-sm font-medium text-ink-primary flex items-center gap-2">
            <MapPin className="w-4 h-4 text-maritime-400" strokeWidth={1.5} />
            <span>Global seaports map &amp; door-to-door route planner ({ports.length.toLocaleString()} ports)</span>
          </h3>
          <p className="text-xs text-ink-secondary mt-0.5">
            Tap 2 pins on the map or enter pickup/delivery addresses
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {['All', 'Main', 'Medium'].map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTierFilter(t)}
              className={`px-3 py-1 rounded-md text-xs font-medium border transition-colors ${
                tierFilter === t ? 'bg-card-hover text-ink-primary border-border-active' : 'bg-card-subtle text-ink-secondary border-border-subtle'
              }`}
            >
              {t === 'All' ? `All (${ports.length.toLocaleString()})` : t === 'Main' ? `Main (${mainCount})` : 'Medium'}
            </button>
          ))}
        </div>
      </div>

      {/* Plan Shipment Controls */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <input
          type="text"
          value={pickupAddress}
          onChange={(e) => setPickupAddress(e.target.value)}
          placeholder="Pickup address (optional)"
          className="bg-card-subtle border border-border-subtle rounded-lg px-3 py-2 text-xs text-ink-primary"
        />
        <input
          type="text"
          value={deliveryAddress}
          onChange={(e) => setDeliveryAddress(e.target.value)}
          placeholder="Delivery address (optional)"
          className="bg-card-subtle border border-border-subtle rounded-lg px-3 py-2 text-xs text-ink-primary"
        />
        <div className="flex items-center gap-2 bg-card-subtle border border-border-subtle rounded-lg px-3 py-1.5 text-xs">
          <span className="text-ink-secondary">Speed (kts):</span>
          <input
            type="number"
            min="8"
            max="26"
            value={speedKnots}
            onChange={(e) => setSpeedKnots(Number(e.target.value) || 14)}
            className="w-16 bg-card border border-border-subtle rounded px-2 py-0.5 text-xs font-mono text-ink-primary"
          />
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={computeRoutes}
            disabled={loadingRoute}
            className="flex-1 py-2 px-3 rounded-lg bg-maritime-600 hover:bg-maritime-500 text-white text-xs font-medium transition-colors"
          >
            {loadingRoute ? 'Routing...' : 'Plan shipment'}
          </button>
          <button
            type="button"
            onClick={handlePlayRoute}
            className="py-2 px-3 rounded-lg bg-card-hover border border-border-subtle text-ink-primary text-xs font-medium flex items-center gap-1"
            title="Play route animation"
          >
            <Play className="w-3.5 h-3.5" strokeWidth={1.5} />
            <span>Play</span>
          </button>
        </div>
      </div>

      {/* Canal / Strait Avoidance & Rail */}
      <div className="flex flex-wrap items-center gap-4 text-xs text-ink-secondary">
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input type="checkbox" checked={avoidSuez} onChange={(e) => setAvoidSuez(e.target.checked)} className="accent-sky-500" />
          <span>Avoid Suez</span>
        </label>
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input type="checkbox" checked={avoidPanama} onChange={(e) => setAvoidPanama(e.target.checked)} className="accent-sky-500" />
          <span>Avoid Panama</span>
        </label>
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input type="checkbox" checked={avoidMalacca} onChange={(e) => setAvoidMalacca(e.target.checked)} className="accent-sky-500" />
          <span>Avoid Malacca</span>
        </label>
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input type="checkbox" checked={includeRail} onChange={(e) => setIncludeRail(e.target.checked)} className="accent-sky-500" />
          <span>Include rail estimate</span>
        </label>
      </div>

      {routeError && (
        <div className="flex items-center gap-2 p-2.5 rounded-lg bg-rose-950/30 border border-rose-800/40 text-xs text-[#e5484d]">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{routeError}</span>
        </div>
      )}

      {/* Map + Country / Fuse Search List */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div ref={mapElRef} className="lg:col-span-9 h-[460px] rounded-xl border border-border-subtle overflow-hidden" />
        <div className="lg:col-span-3 bg-card-subtle border border-border-subtle rounded-xl p-3 flex flex-col h-[460px]">
          <div className="relative mb-2">
            <Search className="w-3.5 h-3.5 text-ink-muted absolute left-2.5 top-2.5" strokeWidth={1.5} />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search port, country, UN/LOCODE..."
              className="w-full bg-card border border-border-subtle rounded-lg pl-8 pr-2.5 py-1.5 text-xs text-ink-primary"
            />
          </div>
          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
            {searchResults.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  if (mapRef.current) mapRef.current.flyTo([p.lat, p.lng], 8, { duration: 0.7 });
                  setTimeout(() => markersRef.current[p.id]?.openPopup(), 750);
                }}
                className="w-full text-left p-2 rounded-lg bg-card border border-border-subtle hover:border-border-active text-xs transition-colors"
              >
                <div className="flex items-center justify-between font-medium text-ink-primary">
                  <span className="truncate">{p.name}</span>
                  <span className={`font-mono ${p.isMainPort ? 'text-amber-400' : 'text-ink-muted'}`}>{p.unlocode || p.id}</span>
                </div>
                <div className="text-ink-muted mt-0.5">{p.country} · {p.type}</div>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Per-leg breakdown */}
      {seaRoute && (
        <div className="space-y-2">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            {pickupLeg && (
              <div className="bg-card-subtle border border-border-subtle rounded-lg p-3">
                <div className="flex items-center gap-1.5 font-medium text-amber-400 mb-1">
                  <Truck className="w-3.5 h-3.5" />
                  <span>Pickup truck leg</span>
                </div>
                <div className="font-mono text-ink-primary">{pickupLeg.distance_km} km · {pickupLeg.duration_hours} hrs</div>
                {pickupLeg.rail_estimate && (
                  <div className="text-ink-muted mt-1">Rail est: {pickupLeg.rail_estimate.distance_km} km · {pickupLeg.rail_estimate.duration_hours} hrs</div>
                )}
              </div>
            )}

            <div className="bg-card-subtle border border-border-subtle rounded-lg p-3">
              <div className="flex items-center gap-1.5 font-medium text-maritime-400 mb-1">
                <Ship className="w-3.5 h-3.5" />
                <span>Ocean freight ({seaRoute.speed_knots} kts)</span>
              </div>
              <div className="font-mono text-ink-primary">
                {seaRoute.distance_nm.toLocaleString()} nm ({seaRoute.distance_km.toLocaleString()} km) · {seaRoute.transit_days} days
              </div>
              <div className="text-ink-muted mt-1">
                Passages: {seaRoute.straits_passed?.length ? seaRoute.straits_passed.join(', ') : 'Open ocean'}
              </div>
            </div>

            {deliveryLeg && (
              <div className="bg-card-subtle border border-border-subtle rounded-lg p-3">
                <div className="flex items-center gap-1.5 font-medium text-purple-400 mb-1">
                  <Truck className="w-3.5 h-3.5" />
                  <span>Delivery truck leg</span>
                </div>
                <div className="font-mono text-ink-primary">{deliveryLeg.distance_km} km · {deliveryLeg.duration_hours} hrs</div>
                {deliveryLeg.rail_estimate && (
                  <div className="text-ink-muted mt-1">Rail est: {deliveryLeg.rail_estimate.distance_km} km · {deliveryLeg.rail_estimate.duration_hours} hrs</div>
                )}
              </div>
            )}
          </div>
          <p className="text-xs text-ink-muted">
            Disclaimer: Estimates only — excludes port handling, customs clearance, and waiting time.
          </p>
        </div>
      )}
    </Panel>
  );
}
