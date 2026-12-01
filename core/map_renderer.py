"""
Leaflet 2D Global Seaports Map Renderer for Streamlit (CargoesPi-inspired light theme).
Uses L.canvas() individual circleMarkers (no clustering), CARTO light tiles with subtle
teal water, collapsible white "Plan shipment" pill/card, and antimeridian-safe static polylines.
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
    route_summary: Optional[Dict[str, Any]] = None,
) -> str:
    """Generates standalone HTML/JS embedding the light-themed Leaflet port map."""
    ports_json = json.dumps(ports)
    init_origin_json = json.dumps(selected_origin_id)
    init_dest_json = json.dumps(selected_dest_id)
    sea_json = json.dumps(sea_route_coords or [])
    pickup_json = json.dumps(pickup_road_coords or [])
    delivery_json = json.dumps(delivery_road_coords or [])
    summary_json = json.dumps(route_summary or {})

    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/fuse.js@7.0.0/dist/fuse.min.js"></script>
    <style>
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        padding: 0;
        background: transparent;
        font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: #0f172a;
      }}
      .map-shell {{
        position: relative;
        width: 100%;
        height: {height}px;
        border-radius: 16px;
        overflow: hidden;
        border: 1px solid #e2e8f0;
        background: #b8dce0;
      }}
      #portMap {{
        width: 100%;
        height: 100%;
        background: #b8dce0;
      }}
      /* Muted light OSM style (pale land + soft teal water, zero API key) */
      .leaflet-tile-pane {{
        filter: saturate(48%) brightness(105%) contrast(92%) hue-rotate(-6deg);
      }}
      /* Bottom-right white rounded zoom group */
      .leaflet-control-zoom {{
        border: 1px solid #e2e8f0 !important;
        border-radius: 12px !important;
        overflow: hidden;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.12) !important;
      }}
      .leaflet-control-zoom a {{
        background: #ffffff !important;
        color: #1e293b !important;
        width: 34px !important;
        height: 34px !important;
        line-height: 34px !important;
        font-size: 16px !important;
        border-bottom: 1px solid #f1f5f9 !important;
      }}
      .leaflet-control-zoom a:hover {{
        background: #f8fafc !important;
      }}
      .leaflet-control-attribution {{
        background: rgba(255, 255, 255, 0.88) !important;
        color: #475569 !important;
        border-top-left-radius: 8px;
        padding: 2px 8px !important;
        font-size: 11px !important;
      }}
      /* Collapsible white Plan Shipment pill/card */
      .shipment-panel {{
        position: absolute;
        top: 14px;
        left: 14px;
        z-index: 1000;
        width: 320px;
        max-width: calc(100% - 28px);
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        box-shadow: 0 10px 28px rgba(15, 23, 42, 0.12);
        overflow: hidden;
      }}
      .panel-toggle {{
        width: 100%;
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 10px 14px;
        background: #ffffff;
        border: none;
        cursor: pointer;
        text-align: left;
        color: #0f172a;
      }}
      .panel-toggle:focus-visible {{
        outline: 2px solid #2563eb;
        outline-offset: -2px;
        border-radius: 16px;
      }}
      .panel-title-group {{
        display: flex;
        align-items: center;
        gap: 10px;
      }}
      .amber-badge {{
        width: 30px;
        height: 30px;
        border-radius: 8px;
        background: #f59e0b;
        color: #ffffff;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
      }}
      .panel-title {{
        font-size: 14px;
        font-weight: 700;
        color: #0f172a;
      }}
      .chevron {{
        transition: transform 200ms ease;
        color: #64748b;
      }}
      .chevron.open {{
        transform: rotate(180deg);
      }}
      .panel-body {{
        max-height: 0;
        opacity: 0;
        overflow: hidden;
        transition: max-height 220ms ease, opacity 200ms ease, padding 200ms ease;
        padding: 0 14px;
        border-top: 1px solid transparent;
      }}
      .panel-body.open {{
        max-height: 430px;
        opacity: 1;
        padding: 12px 14px 14px 14px;
        border-top-color: #f1f5f9;
      }}
      .field-label {{
        display: block;
        font-size: 11px;
        font-weight: 600;
        color: #475569;
        margin-bottom: 4px;
      }}
      .input-box {{
        width: 100%;
        padding: 7px 10px;
        border-radius: 8px;
        border: 1px solid #cbd5e1;
        background: #f8fafc;
        color: #0f172a;
        font-size: 12px;
        margin-bottom: 6px;
        outline: none;
      }}
      .input-box:focus {{
        border-color: #2563eb;
        background: #ffffff;
      }}
      .result-box {{
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 8px 10px;
        margin: 8px 0 10px 0;
        font-size: 12px;
        color: #334155;
      }}
      .actions-row {{
        display: flex;
        align-items: center;
        gap: 10px;
      }}
      .primary-btn {{
        flex: 1;
        padding: 9px 12px;
        border-radius: 10px;
        border: none;
        background: #2563eb;
        color: #ffffff;
        font-size: 12px;
        font-weight: 600;
        cursor: pointer;
        transition: background-color 150ms ease;
      }}
      .primary-btn:hover {{ background: #1d4ed8; }}
      .primary-btn:disabled {{ background: #cbd5e1; cursor: not-allowed; }}
      .clear-link {{
        background: none;
        border: none;
        color: #64748b;
        font-size: 12px;
        cursor: pointer;
        padding: 4px 6px;
      }}
      .clear-link:hover {{ color: #0f172a; text-decoration: underline; }}
      /* Light Leaflet Popups */
      .leaflet-popup-content-wrapper {{
        background: #ffffff;
        color: #0f172a;
        border-radius: 12px;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.14);
      }}
      .leaflet-popup-tip {{ background: #ffffff; }}
      .pop-actions {{
        display: flex;
        gap: 6px;
        margin-top: 8px;
      }}
      .pop-btn {{
        flex: 1;
        padding: 6px 8px;
        border-radius: 7px;
        font-size: 11px;
        font-weight: 600;
        cursor: pointer;
        border: 1px solid #e2e8f0;
      }}
      .pop-from {{ background: #f8fafc; color: #0f172a; }}
      .pop-to {{ background: #f4b160; color: #0f172a; border-color: #f4b160; }}
    </style>
  </head>
  <body>
    <div class="map-shell">
      <div id="shipmentPanel" class="shipment-panel">
        <button
          id="panelToggle"
          type="button"
          class="panel-toggle"
          aria-expanded="true"
          aria-controls="shipmentBody"
        >
          <span class="panel-title-group">
            <span class="amber-badge" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>
              </svg>
            </span>
            <span class="panel-title">Plan shipment</span>
          </span>
          <svg id="chevronIcon" class="chevron open" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="6 9 12 15 18 9"></polyline>
          </svg>
        </button>

        <div id="shipmentBody" class="panel-body open">
          <label class="field-label" for="originSearch">Origin port</label>
          <input id="originSearch" class="input-box" type="text" placeholder="Search origin (name, UN/LOCODE, country)..." />
          <select id="originSelect" class="input-box"></select>

          <label class="field-label" for="destSearch">Destination port</label>
          <input id="destSearch" class="input-box" type="text" placeholder="Search destination (name, UN/LOCODE, country)..." />
          <select id="destSelect" class="input-box"></select>

          <div id="routeResult" class="result-box">
            Select two ports on the map or from the lists above.
          </div>

          <div class="actions-row">
            <a id="computeBtn" href="#" target="_top" class="primary-btn" style="text-align:center; text-decoration:none; display:block;" aria-disabled="true">Compute sea route</a>
            <button id="clearBtn" type="button" class="clear-link">Clear</button>
          </div>
        </div>
      </div>

      <div id="portMap"></div>
    </div>

    <script>
      const portsData = {ports_json};
      const portsById = Object.fromEntries(portsData.map(p => [p.id, p]));
      const portsByCode = Object.fromEntries(portsData.map(p => [p.unlocode || p.id, p]));

      const seaCoords = {sea_json};
      const pickupCoords = {pickup_json};
      const deliveryCoords = {delivery_json};
      const routeSummary = {summary_json};

      let originPort = {init_origin_json} ? (portsById[{init_origin_json}] || portsByCode[{init_origin_json}] || null) : null;
      let destPort = {init_dest_json} ? (portsById[{init_dest_json}] || portsByCode[{init_dest_json}] || null) : null;

      // Map setup with bottom-right zoom and world bounds
      const worldBounds = L.latLngBounds([[-85, -180], [85, 180]]);
      const map = L.map('portMap', {{
        zoomControl: false,
        minZoom: 2,
        maxZoom: 16,
        maxBounds: worldBounds,
        maxBoundsViscosity: 1.0,
        worldCopyJump: false
      }}).setView([20, 15], 2);

      L.control.zoom({{ position: 'bottomright' }}).addTo(map);

      L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
        attribution: '&copy; OpenStreetMap contributors',
        noWrap: true,
        bounds: worldBounds
      }}).addTo(map);

      const canvasRenderer = L.canvas({{ padding: 0.5 }});
      const routeGroup = L.layerGroup().addTo(map);
      const markersById = {{}};

      // Prevent map drag/click when interacting inside the Plan Shipment panel
      const panelEl = document.getElementById('shipmentPanel');
      L.DomEvent.disableClickPropagation(panelEl);
      L.DomEvent.disableScrollPropagation(panelEl);

      // Collapsible toggle (collapsed on mobile, open on desktop)
      const toggleBtn = document.getElementById('panelToggle');
      const bodyEl = document.getElementById('shipmentBody');
      const chevronEl = document.getElementById('chevronIcon');

      function setPanelOpen(isOpen) {{
        toggleBtn.setAttribute('aria-expanded', String(isOpen));
        bodyEl.classList.toggle('open', isOpen);
        chevronEl.classList.toggle('open', isOpen);
      }}
      setPanelOpen(window.innerWidth >= 768);

      toggleBtn.addEventListener('click', () => {{
        const expanded = toggleBtn.getAttribute('aria-expanded') === 'true';
        setPanelOpen(!expanded);
      }});

      function getMarkerStyle(p) {{
        const isOrig = originPort && p.id === originPort.id;
        const isDest = destPort && p.id === destPort.id;
        if (isOrig) return {{ radius: 10, fillColor: '#10b981', color: '#ffffff', weight: 3, fillOpacity: 1 }};
        if (isDest) return {{ radius: 10, fillColor: '#2563eb', color: '#ffffff', weight: 3, fillOpacity: 1 }};
        if (p.isMainPort) return {{ radius: 7, fillColor: '#f4b160', color: '#ffffff', weight: 2, fillOpacity: 0.96 }};
        return {{ radius: 6, fillColor: '#6f68c3', color: '#ffffff', weight: 2, fillOpacity: 0.9 }};
      }}

      function splitAntimeridian(coords) {{
        if (!coords || coords.length < 2) return [];
        const segments = [[]];
        for (let i = 0; i < coords.length; i++) {{
          const pt = [coords[i][1], coords[i][0]];
          const cur = segments[segments.length - 1];
          if (cur.length > 0) {{
            const prevLng = cur[cur.length - 1][1];
            if (Math.abs(pt[1] - prevLng) > 180) {{
              segments.push([pt]);
              continue;
            }}
          }}
          cur.push(pt);
        }}
        return segments.filter(s => s.length >= 2);
      }}

      function drawStaticPolyline(coords, color) {{
        const segs = splitAntimeridian(coords);
        segs.forEach(latLngs => {{
          L.polyline(latLngs, {{ color: '#ffffff', weight: 6, opacity: 0.9, lineCap: 'round', lineJoin: 'round' }}).addTo(routeGroup);
          L.polyline(latLngs, {{ color: color, weight: 3.5, opacity: 0.95, lineCap: 'round', lineJoin: 'round' }}).addTo(routeGroup);
        }});
      }}

      function renderRoute() {{
        routeGroup.clearLayers();
        if (pickupCoords.length > 1) drawStaticPolyline(pickupCoords, '#f59e0b');
        if (seaCoords.length > 1) {{
          drawStaticPolyline(seaCoords, '#2563eb');
          const allLatLngs = splitAntimeridian(seaCoords).flat();
          if (allLatLngs.length >= 2) {{
            map.fitBounds(L.latLngBounds(allLatLngs), {{ padding: [50, 50] }});
          }}
        }}
        if (deliveryCoords.length > 1) drawStaticPolyline(deliveryCoords, '#7c3aed');
      }}

      // Plot regular ports first, then main ports on top
      const orderedPorts = [
        ...portsData.filter(p => !p.isMainPort),
        ...portsData.filter(p => p.isMainPort),
      ];

      for (const p of orderedPorts) {{
        const marker = L.circleMarker([p.lat, p.lng], {{
          renderer: canvasRenderer,
          ...getMarkerStyle(p)
        }}).addTo(map);

        marker.on('mouseover', () => {{
          map.getContainer().style.cursor = 'pointer';
          marker.setRadius(getMarkerStyle(p).radius + 2);
        }});
        marker.on('mouseout', () => {{
          map.getContainer().style.cursor = '';
          marker.setRadius(getMarkerStyle(p).radius);
        }});
        marker.on('click', () => {{
          if (!originPort || (originPort && destPort)) {{
            originPort = p;
            destPort = null;
          }} else if (p.id !== originPort.id) {{
            destPort = p;
          }}
          setPanelOpen(true);
          refreshState();
        }});

        marker.bindPopup(`
          <div style="min-width:190px; font-size:12px;">
            <div style="font-weight:700; color:#0f172a;">${{p.name}}</div>
            <div style="color:#64748b; font-size:11px; margin-top:2px;">${{p.country}} · ${{p.type}}</div>
            <div style="font-family:monospace; font-size:11px; color:#334155; margin-top:4px;">UN/LOCODE: ${{p.unlocode || p.id}}</div>
            <div class="pop-actions">
              <button type="button" class="pop-btn pop-from" onclick="window.setShipFrom('${{p.id}}')">Ship from here</button>
              <button type="button" class="pop-btn pop-to" onclick="window.setShipTo('${{p.id}}')">Ship to here</button>
            </div>
          </div>
        `);
        markersById[p.id] = marker;
      }}

      // Searchable Origin & Destination selects
      const fuse = new Fuse(portsData, {{
        keys: ['unlocode', 'name', 'city', 'country'],
        threshold: 0.3,
        ignoreLocation: true
      }});

      const originSearch = document.getElementById('originSearch');
      const destSearch = document.getElementById('destSearch');
      const originSelect = document.getElementById('originSelect');
      const destSelect = document.getElementById('destSelect');
      const resultBox = document.getElementById('routeResult');
      const computeBtn = document.getElementById('computeBtn');
      const clearBtn = document.getElementById('clearBtn');

      function populateSelect(selectEl, query, selectedPort) {{
        const baseList = query.trim()
          ? fuse.search(query.trim(), {{ limit: 60 }}).map(r => r.item)
          : portsData.filter(p => p.isMainPort).slice(0, 100);

        const list = selectedPort && !baseList.some(p => p.id === selectedPort.id)
          ? [selectedPort, ...baseList]
          : baseList;

        selectEl.innerHTML = '<option value="">Select port...</option>';
        list.forEach(p => {{
          const opt = document.createElement('option');
          opt.value = p.id;
          opt.textContent = `${{p.name}} (${{p.unlocode || p.id}}) · ${{p.country}}`;
          if (selectedPort && p.id === selectedPort.id) opt.selected = true;
          selectEl.appendChild(opt);
        }});
      }}

      function refreshState() {{
        orderedPorts.forEach(p => markersById[p.id].setStyle(getMarkerStyle(p)));
        populateSelect(originSelect, originSearch.value, originPort);
        populateSelect(destSelect, destSearch.value, destPort);

        if (originPort && destPort) {{
          let baseHref = document.referrer || 'http://localhost:8501/';
          try {{
            if (window.top && window.top.location && window.top.location.href && !window.top.location.href.startsWith('about:')) {{
              baseHref = window.top.location.href;
            }}
          }} catch (_) {{}}
          const targetUrl = new URL(baseHref);
          targetUrl.searchParams.set('origin', originPort.id);
          targetUrl.searchParams.set('dest', destPort.id);
          computeBtn.href = targetUrl.toString();
          computeBtn.setAttribute('aria-disabled', 'false');
          computeBtn.style.background = '#2563eb';
          computeBtn.style.pointerEvents = 'auto';

          if (routeSummary && routeSummary.distance_nm &&
              routeSummary.origin_id === originPort.id &&
              routeSummary.dest_id === destPort.id) {{
            resultBox.innerHTML =
              `<strong>${{Number(routeSummary.distance_nm).toLocaleString()}} nm</strong> (${{Number(routeSummary.distance_km).toLocaleString()}} km)` +
              `<br><span style="color:#64748b;">Est. transit: ${{routeSummary.transit_days}} days at ${{routeSummary.speed_knots}} kts</span>`;
          }} else {{
            resultBox.innerHTML =
              `<strong>${{originPort.name}}</strong> → <strong>${{destPort.name}}</strong><br>` +
              `<span style="color:#64748b;">Click "Compute sea route" to calculate ocean path.</span>`;
          }}
        }} else {{
          computeBtn.href = '#';
          computeBtn.setAttribute('aria-disabled', 'true');
          computeBtn.style.background = '#cbd5e1';
          computeBtn.style.pointerEvents = 'none';
          resultBox.textContent = 'Select origin and destination ports to compute a route.';
        }}
      }}

      window.setShipFrom = function(id) {{
        originPort = portsById[id] || null;
        if (destPort && destPort.id === id) destPort = null;
        map.closePopup();
        setPanelOpen(true);
        refreshState();
      }};

      window.setShipTo = function(id) {{
        if (!originPort || originPort.id !== id) destPort = portsById[id] || null;
        map.closePopup();
        setPanelOpen(true);
        refreshState();
      }};

      originSearch.addEventListener('input', () => populateSelect(originSelect, originSearch.value, originPort));
      destSearch.addEventListener('input', () => populateSelect(destSelect, destSearch.value, destPort));

      originSelect.addEventListener('change', (e) => {{
        originPort = portsById[e.target.value] || null;
        refreshState();
      }});
      destSelect.addEventListener('change', (e) => {{
        destPort = portsById[e.target.value] || null;
        refreshState();
      }});

      computeBtn.addEventListener('click', (e) => {{
        if (!originPort || !destPort) {{
          e.preventDefault();
        }}
      }});

      clearBtn.addEventListener('click', () => {{
        originPort = null;
        destPort = null;
        originSearch.value = '';
        destSearch.value = '';
        routeGroup.clearLayers();
        refreshState();
      }});

      renderRoute();
      refreshState();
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
    route_summary: Optional[Dict[str, Any]] = None,
):
    """Renders the light-themed CargoesPi-inspired Leaflet port map in Streamlit."""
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
        route_summary=route_summary,
    )
    components.html(html_code, height=height, scrolling=False)
