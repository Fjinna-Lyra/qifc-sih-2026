"""
Leaflet + OpenStreetMap + MarkerCluster + Fuse.js 2D Seaport Map Renderer for Streamlit.
Supports 13,275+ real UN/LOCODE & NGA WPI ports, typo-tolerant search, country port list,
2-tap Origin -> Destination selection, color-coded multi-leg routes, and Play Route animation.
"""

import json
from typing import Any, Dict, List, Optional
import streamlit.components.v1 as components

from core.ports_data import GLOBAL_PORTS


def generate_map_html(
    ports: List[Dict[str, Any]],
    height: int = 580,
    selected_origin_id: Optional[str] = None,
    selected_dest_id: Optional[str] = None,
    sea_route_coords: Optional[List[List[float]]] = None,
    pickup_road_coords: Optional[List[List[float]]] = None,
    delivery_road_coords: Optional[List[List[float]]] = None,
) -> str:
    """Generates standalone HTML/JS embedding Leaflet + MarkerCluster + Fuse.js."""
    ports_json = json.dumps(ports)
    init_origin_json = json.dumps(selected_origin_id)
    init_dest_json = json.dumps(selected_dest_id)
    sea_json = json.dumps(sea_route_coords or [])
    pickup_json = json.dumps(pickup_road_coords or [])
    delivery_json = json.dumps(delivery_road_coords or [])

    main_count = sum(1 for p in ports if p.get("isMainPort"))
    other_count = len(ports) - main_count

    return f"""<!DOCTYPE html>
<html>
  <head>
    <meta charset="utf-8">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css" />
    <link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/fuse.js@7.0.0/dist/fuse.min.js"></script>
    <style>
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        padding: 0;
        background-color: #0B0D14;
        font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: #EEF0F5;
      }}
      .layout {{
        display: flex;
        width: 100%;
        height: {height}px;
        border-radius: 10px;
        overflow: hidden;
        border: 1px solid rgba(238, 240, 245, 0.12);
      }}
      .map-wrap {{
        position: relative;
        flex: 1;
        height: 100%;
      }}
      #portMap {{
        width: 100%;
        height: 100%;
        background: #9ecae1;
      }}
      .side-results {{
        width: 270px;
        background: #11141C;
        border-left: 1px solid rgba(238, 240, 245, 0.12);
        display: flex;
        flex-direction: column;
        padding: 10px;
      }}
      .search-input {{
        width: 100%;
        background: #0B0D14;
        border: 1px solid rgba(238, 240, 245, 0.18);
        border-radius: 6px;
        padding: 7px 10px;
        color: #EEF0F5;
        font-size: 12px;
        outline: none;
      }}
      .search-input:focus {{ border-color: #0284C7; }}
      .results-list {{
        flex: 1;
        overflow-y: auto;
        margin-top: 8px;
      }}
      .result-item {{
        padding: 7px 8px;
        border-radius: 6px;
        border: 1px solid rgba(238, 240, 245, 0.08);
        background: #0D1018;
        margin-bottom: 6px;
        cursor: pointer;
        font-size: 11px;
      }}
      .result-item:hover {{ border-color: #0284C7; background: #1A1E28; }}
      .hud-card {{
        position: absolute;
        top: 10px;
        left: 10px;
        z-index: 1000;
        background: rgba(17, 20, 28, 0.94);
        border: 1px solid rgba(238, 240, 245, 0.14);
        border-radius: 10px;
        padding: 10px 12px;
        width: 300px;
        font-size: 11px;
      }}
      .legend-card {{
        position: absolute;
        bottom: 24px;
        left: 10px;
        z-index: 1000;
        background: rgba(17, 20, 28, 0.92);
        border: 1px solid rgba(238, 240, 245, 0.14);
        border-radius: 8px;
        padding: 6px 10px;
        font-size: 11px;
        color: #A3A9B8;
      }}
      .dot {{
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        margin-right: 5px;
        border: 1px solid #FFFFFF;
      }}
      .btn {{
        margin-top: 7px;
        width: 100%;
        padding: 6px 10px;
        border-radius: 6px;
        border: none;
        background: #0284C7;
        color: #FFFFFF;
        font-size: 11px;
        font-weight: 500;
        cursor: pointer;
      }}
      .btn:hover {{ background: #0EA5E9; }}
      .btn:disabled {{ background: #1A1E28; color: #7A8296; cursor: not-allowed; }}
      .btn-play {{ background: #1A1E28; border: 1px solid rgba(238,240,245,0.16); color: #EEF0F5; margin-top: 5px; }}
      .leaflet-popup-content-wrapper {{ background: #11141C; color: #EEF0F5; border: 1px solid rgba(238,240,245,0.16); border-radius: 10px; }}
      .leaflet-popup-tip {{ background: #11141C; }}
      .pop-btn-row {{ display: flex; gap: 6px; margin-top: 8px; }}
      .pop-btn {{ flex: 1; padding: 5px 8px; border-radius: 6px; border: 1px solid rgba(238,240,245,0.15); font-size: 11px; cursor: pointer; }}
      .pop-btn-from {{ background: #1A1E28; color: #10B981; }}
      .pop-btn-to {{ background: #F59E0B; color: #0B0D14; border-color: #F59E0B; font-weight: 600; }}
    </style>
  </head>
  <body>
    <div class="layout">
      <div class="map-wrap">
        <div class="hud-card">
          <div style="font-weight:600; margin-bottom:4px;">2-Tap Seaport Route Selector</div>
          <div id="tapStatus" style="color:#A3A9B8; line-height:1.4;">
            Tap any pin for Origin, then tap a second pin for Destination.
          </div>
          <button id="applyBtn" class="btn" disabled>Select Origin &amp; Destination (2 taps)</button>
          <button id="playBtn" class="btn btn-play">Play route animation</button>
        </div>

        <div class="legend-card">
          <span class="dot" style="background:#F59E0B;"></span>Main Ports ({main_count}) &nbsp;
          <span class="dot" style="background:#64748B;"></span>Other Ports ({other_count}) &nbsp;
          <span class="dot" style="background:#10B981;"></span>Origin &nbsp;
          <span class="dot" style="background:#0284C7;"></span>Dest
        </div>

        <div id="portMap"></div>
      </div>

      <div class="side-results">
        <input id="portSearch" class="search-input" type="text" placeholder="Search port, city, country (US, CNSHA)..." />
        <div id="searchMeta" style="font-size:11px; color:#7A8296; margin-top:6px;">
          Showing main ports ({main_count}). Type to search all {len(ports):,}.
        </div>
        <div id="resultsList" class="results-list"></div>
      </div>
    </div>

    <script>
      const portsData = {ports_json};
      const portsById = Object.fromEntries(portsData.map(p => [p.id, p]));
      const portsByCode = Object.fromEntries(portsData.map(p => [p.unlocode || p.id, p]));

      const seaCoords = {sea_json};
      const pickupCoords = {pickup_json};
      const deliveryCoords = {delivery_json};

      let originPort = {init_origin_json} ? (portsById[{init_origin_json}] || portsByCode[{init_origin_json}] || null) : null;
      let destPort = {init_dest_json} ? (portsById[{init_dest_json}] || portsByCode[{init_dest_json}] || null) : null;

      const map = L.map('portMap', {{ worldCopyJump: true }}).setView([22, 20], 2);
      L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 18
      }}).addTo(map);

      const clusterGroup = L.markerClusterGroup({{
        chunkedLoading: true,
        maxClusterRadius: 42,
        disableClusteringAtZoom: 7
      }});
      map.addLayer(clusterGroup);

      const markersById = {{}};
      let routeLayerGroup = L.layerGroup().addTo(map);
      let animMarker = null;
      let animTimer = null;

      function getStyle(p) {{
        if (originPort && p.id === originPort.id) return {{ radius: 8, fillColor: '#10B981', color: '#FFFFFF', weight: 2, fillOpacity: 1 }};
        if (destPort && p.id === destPort.id) return {{ radius: 8, fillColor: '#0284C7', color: '#FFFFFF', weight: 2, fillOpacity: 1 }};
        if (p.isMainPort) return {{ radius: 5.5, fillColor: '#F59E0B', color: '#FFFFFF', weight: 1.5, fillOpacity: 0.95 }};
        return {{ radius: 4, fillColor: '#64748B', color: '#FFFFFF', weight: 1, fillOpacity: 0.8 }};
      }}

      function haversineNm(a, b) {{
        const toRad = d => (d * Math.PI) / 180;
        const R = 3440.065;
        const dLat = toRad(b.lat - a.lat), dLng = toRad(b.lng - a.lng);
        const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a.lat)) * Math.cos(toRad(b.lat)) * Math.sin(dLng / 2) ** 2;
        return Math.round(2 * R * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h)));
      }}

      const statusEl = document.getElementById('tapStatus');
      const applyBtn = document.getElementById('applyBtn');
      const playBtn = document.getElementById('playBtn');

      function drawRoutes() {{
        routeLayerGroup.clearLayers();
        if (pickupCoords.length > 1) {{
          L.polyline(pickupCoords.map(c => [c[1], c[0]]), {{ color: '#F59E0B', weight: 3.5 }}).addTo(routeLayerGroup);
        }}
        if (seaCoords.length > 1) {{
          L.polyline(seaCoords.map(c => [c[1], c[0]]), {{ color: '#0284C7', weight: 3.5 }}).addTo(routeLayerGroup);
        }} else if (originPort && destPort) {{
          L.polyline([[originPort.lat, originPort.lng], [destPort.lat, destPort.lng]], {{ color: '#0284C7', weight: 3, dashArray: '6,6' }}).addTo(routeLayerGroup);
        }}
        if (deliveryCoords.length > 1) {{
          L.polyline(deliveryCoords.map(c => [c[1], c[0]]), {{ color: '#8B5CF6', weight: 3.5 }}).addTo(routeLayerGroup);
        }}
      }}

      function updateHud() {{
        drawRoutes();
        if (originPort && destPort) {{
          const dist = haversineNm(originPort, destPort);
          statusEl.innerHTML =
            `<strong style="color:#10B981;">1. Origin:</strong> ${{originPort.name}} (${{originPort.unlocode || originPort.id}})<br>` +
            `<strong style="color:#38BDF8;">2. Dest:</strong> ${{destPort.name}} (${{destPort.unlocode || destPort.id}})<br>` +
            `<span style="font-family:monospace; color:#EEF0F5;">Direct: ${{dist.toLocaleString()}} nm</span>`;
          applyBtn.disabled = false;
          applyBtn.textContent = 'Compute Sea Route & Apply to Optimizer';
        }} else if (originPort) {{
          statusEl.innerHTML = `<strong style="color:#10B981;">1. Origin:</strong> ${{originPort.name}}<br>Tap second port for Destination...`;
          applyBtn.disabled = true;
          applyBtn.textContent = 'Tap Destination Port (2/2)';
        }} else {{
          statusEl.textContent = 'Tap any pin for Origin, then tap a second pin for Destination.';
          applyBtn.disabled = true;
          applyBtn.textContent = 'Select Origin & Destination (2 taps)';
        }}
      }}

      window.selectOrigin = function(id) {{
        originPort = portsById[id] || null;
        if (destPort && destPort.id === id) destPort = null;
        map.closePopup();
        Object.values(markersById).forEach(m => m.setStyle(getStyle(m.portData)));
        updateHud();
      }};

      window.selectDest = function(id) {{
        if (!originPort || originPort.id !== id) destPort = portsById[id] || null;
        map.closePopup();
        Object.values(markersById).forEach(m => m.setStyle(getStyle(m.portData)));
        updateHud();
      }};

      for (const p of portsData) {{
        const marker = L.circleMarker([p.lat, p.lng], getStyle(p));
        marker.portData = p;
        marker.bindTooltip(`${{p.name}} (${{p.unlocode || p.id}}) · ${{p.country}}`);
        marker.bindPopup(`
          <div style="min-width:190px; font-size:12px;">
            <div style="font-weight:600; color:#EEF0F5;">${{p.name}}</div>
            <div style="color:#A3A9B8; font-size:11px; margin-bottom:5px;">${{p.city}}, ${{p.country}}</div>
            <div style="font-family:monospace; font-size:11px; color:#A3A9B8;">
              Code: <strong style="color:#EEF0F5;">${{p.unlocode || p.id}}</strong> · ${{p.type}}
            </div>
            <div class="pop-btn-row">
              <button class="pop-btn pop-btn-from" onclick="window.selectOrigin('${{p.id}}')">Ship from here</button>
              <button class="pop-btn pop-btn-to" onclick="window.selectDest('${{p.id}}')">Ship to here</button>
            </div>
          </div>
        `);
        marker.on('click', () => {{
          if (!originPort || (originPort && destPort)) {{
            originPort = p; destPort = null;
          }} else if (p.id !== originPort.id) {{
            destPort = p;
          }}
          updateHud();
        }});
        markersById[p.id] = marker;
        clusterGroup.addLayer(marker);
      }}

      // Typo-tolerant Fuse.js Search + Country List
      const fuse = new Fuse(portsData, {{
        keys: ['unlocode', 'name', 'city', 'country'],
        threshold: 0.3,
        ignoreLocation: true
      }});
      const resultsEl = document.getElementById('resultsList');
      const searchMetaEl = document.getElementById('searchMeta');

      function renderResults(list) {{
        resultsEl.innerHTML = '';
        list.slice(0, 80).forEach(p => {{
          const div = document.createElement('div');
          div.className = 'result-item';
          div.innerHTML = `
            <div style="display:flex; justify-content:space-between; font-weight:600; color:#EEF0F5;">
              <span>${{p.name}}</span>
              <span style="font-family:monospace; color:${{p.isMainPort ? '#F59E0B' : '#A3A9B8'}};">${{p.unlocode || p.id}}</span>
            </div>
            <div style="color:#7A8296; margin-top:2px;">${{p.country}} · ${{p.type}}</div>
          `;
          div.onclick = () => {{
            map.flyTo([p.lat, p.lng], 8, {{ duration: 0.8 }});
            setTimeout(() => markersById[p.id] && markersById[p.id].openPopup(), 850);
          }};
          resultsEl.appendChild(div);
        }});
      }}

      const defaultMain = portsData.filter(p => p.isMainPort).slice(0, 60);
      renderResults(defaultMain);

      document.getElementById('portSearch').addEventListener('input', (e) => {{
        const q = e.target.value.trim();
        if (!q) {{
          searchMetaEl.textContent = `Showing main ports (${{main_count}}). Type to search all ${{portsData.length.toLocaleString()}}.`;
          renderResults(defaultMain);
          return;
        }}
        if (q.length === 2) {{
          const ccMatches = portsData.filter(p => p.country.toUpperCase() === q.toUpperCase());
          if (ccMatches.length > 0) {{
            searchMetaEl.textContent = `${{ccMatches.length}} ports in country ${{q.toUpperCase()}}`;
            renderResults(ccMatches);
            return;
          }}
        }}
        const hits = fuse.search(q, {{ limit: 80 }}).map(r => r.item);
        searchMetaEl.textContent = `${{hits.length}} matches for "${{q}}"`;
        renderResults(hits);
      }});

      applyBtn.addEventListener('click', () => {{
        if (!originPort || !destPort) return;
        const url = new URL(window.top.location.href);
        url.searchParams.set('origin', originPort.id);
        url.searchParams.set('dest', destPort.id);
        window.top.location.href = url.toString();
      }});

      playBtn.addEventListener('click', () => {{
        const path = [
          ...pickupCoords.map(c => [c[1], c[0]]),
          ...(seaCoords.length > 1 ? seaCoords.map(c => [c[1], c[0]]) : (originPort && destPort ? [[originPort.lat, originPort.lng], [destPort.lat, destPort.lng]] : [])),
          ...deliveryCoords.map(c => [c[1], c[0]]),
        ];
        if (path.length < 2) return;
        if (animTimer) clearInterval(animTimer);
        if (animMarker) map.removeLayer(animMarker);
        let idx = 0;
        animMarker = L.circleMarker(path[0], {{ radius: 7, fillColor: '#10B981', color: '#FFFFFF', weight: 2, fillOpacity: 1 }}).addTo(map);
        animTimer = setInterval(() => {{
          idx += 1;
          if (idx >= path.length) {{ clearInterval(animTimer); return; }}
          animMarker.setLatLng(path[idx]);
        }}, 60);
      }});

      updateHud();
    </script>
  </body>
</html>
"""


def render_port_map(
    ports: Optional[List[Dict[str, Any]]] = None,
    height: int = 580,
    selected_origin_id: Optional[str] = None,
    selected_dest_id: Optional[str] = None,
    sea_route_coords: Optional[List[List[float]]] = None,
    pickup_road_coords: Optional[List[List[float]]] = None,
    delivery_road_coords: Optional[List[List[float]]] = None,
):
    """Renders the interactive Leaflet + MarkerCluster + Fuse.js port map in Streamlit."""
    if ports is None:
        ports = GLOBAL_PORTS

    html_code = generate_map_html(
        ports=ports,
        height=height,
        selected_origin_id=selected_origin_id,
        selected_dest_id=selected_dest_id,
        sea_route_coords=sea_route_coords,
        pickup_road_coords=pickup_road_coords,
        delivery_road_coords=delivery_road_coords,
    )
    components.html(html_code, height=height, scrolling=False)
