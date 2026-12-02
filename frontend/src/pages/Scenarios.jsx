import React, { useState } from 'react';
import { estimateVoyageFuelAndGhg } from '../utils/physics';
import PortMapSelector from '../components/PortMapSelector';
import { 
  Flame, 
  Leaf, 
  DollarSign, 
  TrendingUp, 
  ShieldCheck, 
  Zap, 
  Calendar,
  Layers
} from 'lucide-react';
import { 
  Radar, 
  RadarChart, 
  PolarGrid, 
  PolarAngleAxis, 
  PolarRadiusAxis, 
  ResponsiveContainer, 
  AreaChart, 
  Area, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  Legend,
  BarChart,
  Bar
} from 'recharts';

export default function Scenarios({ fuels, vessels, routes, ports = [] }) {
  const [selectedVessel, setSelectedVessel] = useState(vessels?.[0]?.vessel_name || 'CPS Triton');
  const [selectedRoute, setSelectedRoute] = useState('R-01');
  const [showMap, setShowMap] = useState(false);
  const [originPortId, setOriginPortId] = useState('CN-SHA');
  const [destPortId, setDestPortId] = useState('NL-RTM');
  const [customDistanceNm, setCustomDistanceNm] = useState(null);
  const [speed, setSpeed] = useState(16.0);
  const [useShorePower, setUseShorePower] = useState(true);

  const activeV = vessels?.find((v) => v.vessel_name === selectedVessel) || vessels?.[0] || { dwt: 22000, vessel_type: 'Container' };
  const activeR =
    selectedRoute === 'CUSTOM_MAP' && customDistanceNm
      ? { distance_nm: customDistanceNm, avg_weather_factor: 1.08 }
      : routes?.[selectedRoute] || { distance_nm: 2450, avg_weather_factor: 1.05 };

  // Calculate simulated voyage cost and emissions for all 5 fuels
  const simulatedVoyage = fuels ? Object.entries(fuels).map(([fKey, fProps]) => {
    const { fuelTons: fuelMassTons, ghgTons: baseGhg } = estimateVoyageFuelAndGhg({
      dwt: activeV.dwt,
      speedKnots: speed,
      distanceNm: activeR.distance_nm,
      weatherFactor: activeR.avg_weather_factor || 1.05,
      lhvMjPerKg: fProps.lhv_mj_per_kg,
      emissionFactorMj: fProps.emission_factor_mj,
    });
    let ghgTons = baseGhg;
    let cost = fuelMassTons * fProps.cost_per_ton;

    if (useShorePower && activeV.shore_power_equipped) {
      ghgTons = Math.max(ghgTons - 4.2, 0.1);
      cost += 2880;
    }

    return {
      fuel: fKey,
      name: fProps.name,
      fuelTons: Number(fuelMassTons.toFixed(1)),
      costUSD: Math.round(cost),
      ghgTons: Number(ghgTons.toFixed(1)),
      reductionPct: fProps.ghg_reduction_pct,
      pricePerTon: fProps.cost_per_ton,
      maturity: fProps.maturity,
    };
  }) : [];

  // Multi-Criteria Radar assessment data
  const radarData = [
    { subject: 'GHG Abatement', HFO: 10, LNG: 35, Methanol: 85, Ammonia: 95, Hydrogen: 98 },
    { subject: 'Cost Economy', HFO: 95, LNG: 80, Methanol: 65, Ammonia: 45, Hydrogen: 20 },
    { subject: 'Bunker Infra', HFO: 100, LNG: 75, Methanol: 50, Ammonia: 25, Hydrogen: 15 },
    { subject: 'Energy Density', HFO: 85, LNG: 95, Methanol: 60, Ammonia: 50, Hydrogen: 100 },
    { subject: 'Storage Ease', HFO: 95, LNG: 60, Methanol: 85, Ammonia: 50, Hydrogen: 20 },
  ];

  // 10-Year Decarbonization Roadmap Data (2026 - 2035)
  const roadmapData = [
    { year: '2026', HFO: 90, LNG: 8, Methanol: 2, Ammonia: 0, Hydrogen: 0 },
    { year: '2027', HFO: 80, LNG: 15, Methanol: 5, Ammonia: 0, Hydrogen: 0 },
    { year: '2028', HFO: 68, LNG: 20, Methanol: 10, Ammonia: 2, Hydrogen: 0 },
    { year: '2029', HFO: 55, LNG: 25, Methanol: 15, Ammonia: 5, Hydrogen: 0 },
    { year: '2030', HFO: 42, LNG: 28, Methanol: 20, Ammonia: 8, Hydrogen: 2 },
    { year: '2031', HFO: 30, LNG: 28, Methanol: 25, Ammonia: 12, Hydrogen: 5 },
    { year: '2032', HFO: 20, LNG: 25, Methanol: 30, Ammonia: 18, Hydrogen: 7 },
    { year: '2033', HFO: 12, LNG: 20, Methanol: 35, Ammonia: 23, Hydrogen: 10 },
    { year: '2034', HFO: 5, LNG: 15, Methanol: 38, Ammonia: 28, Hydrogen: 14 },
    { year: '2035', HFO: 2, LNG: 10, Methanol: 40, Ammonia: 32, Hydrogen: 16 },
  ];

  return (
    <div className="space-y-6">
      
      {/* Header */}
      <div>
        <h2 className="text-xl sm:text-2xl font-medium text-ink-primary  flex items-center gap-2">
          <Flame className="w-5 h-5 text-sky-400" />
          <span>Alternative Marine Fuels &amp; Green Corridors</span>
        </h2>
        <p className="text-xs sm:text-sm text-ink-muted mt-0.5">
          Techno-economic and lifecycle emission comparison across conventional and low-carbon marine fuels.
        </p>
      </div>

      {/* Fuel Properties Catalog Table */}
      <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
        <h3 className="text-sm font-semibold text-ink-primary mb-3 flex items-center gap-2">
          <Layers className="w-4 h-4 text-sky-400" />
          <span>Marine Fuel Properties &amp; Emission Factors</span>
        </h3>
        <div className="overflow-x-auto rounded-lg border border-border-subtle">
          <table className="w-full text-left text-xs text-ink-secondary">
            <thead className="bg-slate-900 text-ink-muted uppercase font-mono text-xs">
              <tr>
                <th className="p-3">Fuel Type</th>
                <th className="p-3">Designation</th>
                <th className="p-3">LHV (MJ/kg)</th>
                <th className="p-3">Emission Factor (kg CO₂/MJ)</th>
                <th className="p-3">Bunker Price ($/t)</th>
                <th className="p-3">Storage Temp</th>
                <th className="p-3">GHG Cut vs HFO</th>
                <th className="p-3">TRL Readiness</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80 bg-slate-900/40 font-mono">
              {fuels && Object.entries(fuels).map(([k, f]) => (
                <tr key={k} className="hover:bg-slate-800/40">
                  <td className="p-3 font-sans font-medium text-ink-primary">{k}</td>
                  <td className="p-3 font-sans text-ink-muted">{f.name}</td>
                  <td className="p-3 text-ink-primary">{f.lhv_mj_per_kg}</td>
                  <td className="p-3 text-ink-secondary">{f.emission_factor_mj}</td>
                  <td className="p-3 text-amber-400">${f.cost_per_ton.toLocaleString()}</td>
                  <td className="p-3 text-ink-muted">{f.storage_temp_c}°C</td>
                  <td className="p-3">
                    <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 font-medium text-xs">
                      -{f.ghg_reduction_pct}%
                    </span>
                  </td>
                  <td className="p-3 font-sans text-ink-secondary">{f.maturity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Single Voyage Trade-Off Simulator */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Controls */}
        <div className="lg:col-span-4 bg-card border border-border-subtle rounded-xl p-5 shadow-card space-y-4">
          <h3 className="text-xs font-medium  text-ink-muted border-b border-border-subtle pb-2">
            Voyage Comparison Simulator
          </h3>

          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1">Benchmark Vessel</label>
            <select
              value={selectedVessel}
              onChange={(e) => setSelectedVessel(e.target.value)}
              className="w-full bg-slate-900 border border-border-subtle rounded-lg px-3 py-2 text-xs text-ink-primary"
            >
              {vessels?.map((v) => (
                <option key={v.vessel_name} value={v.vessel_name}>
                  {v.vessel_name} ({v.vessel_type}, {v.dwt.toLocaleString()} DWT)
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1">Corridor Route</label>
            <select
              value={selectedRoute}
              onChange={(e) => {
                setSelectedRoute(e.target.value);
                if (e.target.value === 'CUSTOM_MAP') setShowMap(true);
              }}
              className="w-full bg-slate-900 border border-border-subtle rounded-lg px-3 py-2 text-xs text-ink-primary"
            >
              <option value="CUSTOM_MAP">Open Port Map (2-Tap Selector)</option>
              {routes && Object.entries(routes).map(([k, r]) => (
                <option key={k} value={k}>
                  {r.name} ({r.distance_nm.toLocaleString()} nm)
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => {
                const nxt = !showMap;
                setShowMap(nxt);
                if (nxt) setSelectedRoute('CUSTOM_MAP');
              }}
              className="mt-2 w-full py-1.5 px-3 rounded-lg bg-card-hover border border-border-subtle text-xs text-ink-primary"
            >
              {showMap ? 'Close Port Map' : 'Open Port Map'}
            </button>
          </div>

          <div>
            <div className="flex justify-between text-xs text-ink-secondary mb-1">
              <span>Cruising Speed</span>
              <span className="font-mono font-semibold text-ink-primary">{speed.toFixed(1)} knots</span>
            </div>
            <input
              type="range"
              min="10.0"
              max="22.0"
              step="0.5"
              value={speed}
              onChange={(e) => setSpeed(parseFloat(e.target.value))}
              className="w-full accent-sky-500"
            />
          </div>

          <div className="flex items-center gap-2 pt-1">
            <input
              type="checkbox"
              id="sp_sim"
              checked={useShorePower}
              onChange={(e) => setUseShorePower(e.target.checked)}
              className="w-4 h-4 rounded accent-sky-500 bg-slate-900 border-border-subtle"
            />
            <label htmlFor="sp_sim" className="text-xs text-ink-secondary cursor-pointer">
              Include Berth Cold-Ironing Hotelling
            </label>
          </div>
        </div>

        {/* Bar Chart Trade-off */}
        <div className="lg:col-span-8 bg-card border border-border-subtle rounded-xl p-5 shadow-card">
          {showMap && (
            <div className="mb-4">
              <PortMapSelector
                ports={ports}
                originId={originPortId}
                destId={destPortId}
                onSelectRoute={(oId, dId, dist) => {
                  setOriginPortId(oId);
                  setDestPortId(dId);
                  setCustomDistanceNm(dist);
                  setSelectedRoute('CUSTOM_MAP');
                }}
              />
            </div>
          )}
          <h3 className="text-sm font-semibold text-ink-primary mb-1">
            Voyage Bunker Cost vs Lifecycle GHG Emissions ({selectedVessel})
          </h3>
          <p className="text-xs text-ink-muted mb-4">
            Comparison over {activeR.name || 'Selected Route'} ({activeR.distance_nm} nm).
          </p>

          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={simulatedVoyage} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="fuel" stroke="#64748B" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" stroke="#0284C7" unit=" $" tick={{ fontSize: 10 }} tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} />
                <YAxis yAxisId="right" orientation="right" stroke="#10B981" unit=" t" tick={{ fontSize: 10 }} />
                <Tooltip 
                  contentStyle={{ backgroundColor: '#0B0F19', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Bar yAxisId="left" dataKey="costUSD" name="Total Fuel Cost ($)" fill="#0284C7" radius={[4, 4, 0, 0]} />
                <Bar yAxisId="right" dataKey="ghgTons" name="Lifecycle GHG (t CO₂)" fill="#10B981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

      </div>

      {/* Radar Chart & 10-Year Decarbonization Roadmap */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* Multi-Criteria Radar */}
        <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
          <h3 className="text-sm font-semibold text-ink-primary mb-1">Multi-Criteria Fuel Evaluation Matrix</h3>
          <p className="text-xs text-ink-muted mb-3">Comparing environmental, financial, and supply chain readiness</p>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart cx="50%" cy="50%" outerRadius="75%" data={radarData}>
                <PolarGrid stroke="#334155" />
                <PolarAngleAxis dataKey="subject" stroke="#94A3B8" tick={{ fontSize: 10 }} />
                <PolarRadiusAxis angle={30} domain={[0, 100]} stroke="#475569" tick={{ fontSize: 8 }} />
                <Radar name="HFO" dataKey="HFO" stroke="#64748B" fill="#64748B" fillOpacity={0.15} />
                <Radar name="LNG" dataKey="LNG" stroke="#0284C7" fill="#0284C7" fillOpacity={0.15} />
                <Radar name="Methanol" dataKey="Methanol" stroke="#10B981" fill="#10B981" fillOpacity={0.15} />
                <Radar name="Ammonia" dataKey="Ammonia" stroke="#8B5CF6" fill="#8B5CF6" fillOpacity={0.15} />
                <Radar name="Hydrogen" dataKey="Hydrogen" stroke="#F43F5E" fill="#F43F5E" fillOpacity={0.15} />
                <Legend wrapperStyle={{ fontSize: '10px', paddingTop: '6px' }} />
                <Tooltip contentStyle={{ backgroundColor: '#0B0F19', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 10-Year Decarbonization Roadmap */}
        <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
          <h3 className="text-sm font-semibold text-ink-primary mb-1">Strategic 10-Year Decarbonization Roadmap (2026 - 2035)</h3>
          <p className="text-xs text-ink-muted mb-3">Fleet energy transition share aligned with IMO 2030 / 2040 net-zero trajectory</p>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={roadmapData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="year" stroke="#64748B" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748B" unit="%" tick={{ fontSize: 11 }} domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: '#0B0F19', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '10px', paddingTop: '6px' }} />
                <Area type="monotone" dataKey="HFO" stackId="1" stroke="#64748B" fill="#64748B" />
                <Area type="monotone" dataKey="LNG" stackId="1" stroke="#0284C7" fill="#0284C7" />
                <Area type="monotone" dataKey="Methanol" stackId="1" stroke="#10B981" fill="#10B981" />
                <Area type="monotone" dataKey="Ammonia" stackId="1" stroke="#8B5CF6" fill="#8B5CF6" />
                <Area type="monotone" dataKey="Hydrogen" stackId="1" stroke="#EC4899" fill="#EC4899" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

      </div>

    </div>
  );
}
