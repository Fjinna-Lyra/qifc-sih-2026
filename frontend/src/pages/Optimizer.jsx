import React, { useState, useEffect } from 'react';
import { 
  Cpu, 
  Play, 
  RefreshCw, 
  Layers, 
  Download, 
  Award, 
  Sliders, 
  Ship, 
  DollarSign, 
  Leaf, 
  Anchor,
  CheckCircle2,
  Zap
} from 'lucide-react';
import { 
  ScatterChart, 
  Scatter, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer, 
  Cell 
} from 'recharts';
import { api } from '../api/client';
import StatCard from '../components/StatCard';
import PortMapSelector from '../components/PortMapSelector';

export default function Optimizer({ routes, fuels, ports = [] }) {
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [selectedSolution, setSelectedSolution] = useState(null);

  // Optimizer Form Configuration
  const [routeId, setRouteId] = useState('R-01');
  const [showMap, setShowMap] = useState(false);
  const [originPortId, setOriginPortId] = useState('CN-SHA');
  const [destPortId, setDestPortId] = useState('NL-RTM');
  const [customDistanceNm, setCustomDistanceNm] = useState(null);
  const [cargoDemand, setCargoDemand] = useState(65000);
  const [history, setHistory] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('qifc_opt_history') || '[]');
    } catch {
      return [];
    }
  });
  const [allowedFuels, setAllowedFuels] = useState(['HFO', 'LNG', 'Methanol', 'Ammonia', 'Hydrogen']);
  const [enableShorePower, setEnableShorePower] = useState(true);
  const [algorithm, setAlgorithm] = useState('QIEA');
  const [popSize, setPopSize] = useState(30);
  const [generations, setGenerations] = useState(35);
  const [rotationAngleDeg, setRotationAngleDeg] = useState(9.0);

  const routeList = routes ? Object.entries(routes) : [];

  const handleToggleFuel = (f) => {
    if (allowedFuels.includes(f)) {
      if (allowedFuels.length > 1) {
        setAllowedFuels(allowedFuels.filter((item) => item !== f));
      }
    } else {
      setAllowedFuels([...allowedFuels, f]);
    }
  };

  const handleRunOptimization = async (overrideDistNm = null) => {
    setLoading(true);
    try {
      const originPort = ports.find((p) => p.id === originPortId);
      const destPort = ports.find((p) => p.id === destPortId);
      const activeDist = overrideDistNm || customDistanceNm;
      const isCustomMap = routeId === 'CUSTOM_MAP' && activeDist;

      const payload = {
        cargo_demand_tons: parseFloat(cargoDemand),
        route_id: isCustomMap ? 'R-01' : routeId,
        ...(isCustomMap
          ? {
              custom_origin: originPort ? `${originPort.name} (${originPort.country})` : originPortId,
              custom_destination: destPort ? `${destPort.name} (${destPort.country})` : destPortId,
              custom_distance_nm: activeDist,
            }
          : {}),
        allowed_fuels: allowedFuels,
        enable_shore_power: enableShorePower,
        pop_size: parseInt(popSize),
        generations: parseInt(generations),
        rotation_angle: (rotationAngleDeg * Math.PI) / 180.0,
        algorithm: algorithm,
      };

      const res = await api.optimizeFleet(payload);
      setResults(res);

      if (res.pareto_front && res.pareto_front.length > 0) {
        const mid = res.best_compromise_solution || res.pareto_front[Math.floor(res.pareto_front.length / 2)];
        setSelectedSolution(mid);

        const minCost = Math.min(...res.pareto_front.map((s) => s.total_cost_usd));
        const minGhg = Math.min(...res.pareto_front.map((s) => s.total_ghg_emissions_tons));
        const routeLabel = isCustomMap
          ? `${originPort?.name || originPortId} → ${destPort?.name || destPortId}`
          : routes?.[routeId]?.name || routeId;
        const entry = {
          timestamp: new Date().toLocaleTimeString(),
          route: routeLabel,
          distanceNm: isCustomMap ? activeDist : routes?.[routeId]?.distance_nm || 0,
          algorithm,
          solutions: res.num_pareto_solutions,
          minCost: Math.round(minCost),
          minGhg: Number(minGhg.toFixed(1)),
          kneeCii: mid?.fleet_cii_rating || '-',
        };
        setHistory((prev) => {
          const next = [entry, ...prev].slice(0, 15);
          try {
            localStorage.setItem('qifc_opt_history', JSON.stringify(next));
          } catch {}
          return next;
        });
      }
    } catch (err) {
      console.error('Optimization error:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    handleRunOptimization();
  }, []);

  useEffect(() => {
    if (routeId === 'CUSTOM_MAP' && customDistanceNm) {
      handleRunOptimization(customDistanceNm);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [customDistanceNm]);

  const paretoScatterData = (results?.pareto_front || []).map((s) => ({
    x: s.total_cost_usd,
    y: s.total_ghg_emissions_tons,
    rank: s.pareto_rank,
    grade: s.fleet_cii_rating,
    capacity: s.total_capacity_tons,
    vesselsCount: s.deployed_vessels.length,
    sol: s,
    // Every front point shares pareto_rank, so match the recommended plan by its objectives.
    isKnee:
      !!results?.best_compromise_solution &&
      results.best_compromise_solution.total_cost_usd === s.total_cost_usd &&
      results.best_compromise_solution.total_ghg_emissions_tons === s.total_ghg_emissions_tons,
  }));

  const gradeColors = {
    A: '#10B981',
    B: '#34D399',
    C: '#FBBF24',
    D: '#F97316',
    E: '#EF4444',
  };

  const exportJSON = () => {
    if (!selectedSolution) return;
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(selectedSolution, null, 2));
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', dataStr);
    downloadAnchor.setAttribute('download', `fleet_deployment_plan_rank_${selectedSolution.pareto_rank}.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  return (
    <div className="space-y-6">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl sm:text-2xl font-medium text-ink-primary  flex items-center gap-2">
            <Cpu className="w-5 h-5 text-sky-400" />
            <span>Multi-Objective Fleet Deployment Optimizer</span>
          </h2>
          <p className="text-xs sm:text-sm text-ink-muted mt-0.5">
            NumPy Quantum-Inspired Evolutionary Algorithm (QIEA) with directed rotation gates extracting the non-dominated Pareto frontier.
          </p>
        </div>

        <div className="flex items-center gap-1 bg-card p-1 rounded-lg border border-border-subtle">
          <button
            onClick={() => setAlgorithm('QIEA')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition flex items-center gap-1.5 ${
              algorithm === 'QIEA' ? 'bg-slate-800 text-ink-primary border border-border-subtle shadow-card font-semibold' : 'text-ink-muted hover:text-ink-primary'
            }`}
          >
            <Zap className="w-3.5 h-3.5 text-sky-400" />
            <span>QIEA (Quantum)</span>
          </button>
          <button
            onClick={() => setAlgorithm('NSGA2')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
              algorithm === 'NSGA2' ? 'bg-slate-800 text-ink-primary border border-border-subtle shadow-card font-semibold' : 'text-ink-muted hover:text-ink-primary'
            }`}
          >
            NSGA-II (Classical)
          </button>
        </div>
      </div>

      {/* Integrated Leaflet Port Map */}
      {showMap && (
        <PortMapSelector
          ports={ports}
          originId={originPortId}
          destId={destPortId}
          onSelectRoute={(oId, dId, dist) => {
            setOriginPortId(oId);
            setDestPortId(dId);
            setCustomDistanceNm(dist);
            setRouteId('CUSTOM_MAP');
          }}
        />
      )}

      {/* Control Panel Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 bg-card border border-border-subtle rounded-xl p-5 shadow-card">
        
        {/* Column 1: Route & Demand */}
        <div className="space-y-3">
          <span className="text-xs font-medium  text-ink-muted block border-b border-border-subtle pb-2">
            1. Route &amp; Target Demand
          </span>

          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1">Shipping Route</label>
            <select
              value={routeId}
              onChange={(e) => {
                const val = e.target.value;
                setRouteId(val);
                if (val === 'CUSTOM_MAP') setShowMap(true);
              }}
              className="w-full bg-card-subtle border border-border-subtle rounded-lg px-3 py-2 text-xs text-ink-primary focus:outline-none focus:border-sky-500"
            >
              <option value="CUSTOM_MAP">Open Port Map (500 Ports — 2-Tap Selector)</option>
              {routeList.map(([rK, rV]) => (
                <option key={rK} value={rK}>
                  {rV.name} ({rV.distance_nm.toLocaleString()} nm)
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => {
                const next = !showMap;
                setShowMap(next);
                if (next) setRouteId('CUSTOM_MAP');
              }}
              className="mt-2 w-full py-1.5 px-3 rounded-lg bg-card-hover hover:border-border-active text-xs font-medium text-ink-primary border border-border-subtle transition-colors"
            >
              {showMap ? 'Close Port Map' : 'Open Port Map (500 Ports)'}
            </button>
          </div>

          <div>
            <div className="flex justify-between text-xs text-ink-secondary mb-1">
              <span>Cargo Demand Target</span>
              <span className="font-mono font-semibold text-ink-primary">{cargoDemand.toLocaleString()} t</span>
            </div>
            <input
              type="range"
              min="10000"
              max="200000"
              step="5000"
              value={cargoDemand}
              onChange={(e) => setCargoDemand(parseFloat(e.target.value))}
              className="w-full accent-sky-500"
            />
          </div>

          <div className="flex items-center gap-2 pt-1">
            <input
              type="checkbox"
              id="shorePowerToggle"
              checked={enableShorePower}
              onChange={(e) => setEnableShorePower(e.target.checked)}
              className="w-4 h-4 rounded accent-sky-500 bg-slate-900 border-border-subtle"
            />
            <label htmlFor="shorePowerToggle" className="text-xs text-ink-secondary cursor-pointer">
              Enable Port Shore Power (Cold Ironing)
            </label>
          </div>
        </div>

        {/* Column 2: Allowed Fuel Mix */}
        <div className="space-y-3">
          <span className="text-xs font-medium  text-ink-muted block border-b border-border-subtle pb-2">
            2. Marine Fuel Palette
          </span>

          <p className="text-xs text-ink-muted">Allowed bunker fuel options for fleet deployment:</p>
          <div className="grid grid-cols-2 gap-2">
            {fuels && Object.keys(fuels).map((f) => {
              const isChecked = allowedFuels.includes(f);
              return (
                <button
                  key={f}
                  type="button"
                  onClick={() => handleToggleFuel(f)}
                  className={`flex items-center justify-between p-2 rounded-lg text-xs font-medium border transition ${
                    isChecked
                      ? 'bg-slate-800 border-slate-600 text-ink-primary font-semibold'
                      : 'bg-slate-900/60 border-border-subtle text-slate-500'
                  }`}
                >
                  <span>{f}</span>
                  <span className="text-xs font-mono text-emerald-400">-{fuels[f].ghg_reduction_pct}%</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Column 3: Optimization Hyperparameters */}
        <div className="space-y-3 flex flex-col justify-between">
          <div>
            <span className="text-xs font-medium  text-ink-muted block border-b border-border-subtle pb-2">
              3. Evolutionary Settings
            </span>

            <div className="grid grid-cols-2 gap-3 mt-2">
              <div>
                <label className="block text-xs text-ink-muted mb-1">Pop Size: {popSize}</label>
                <input
                  type="range"
                  min="15"
                  max="60"
                  step="5"
                  value={popSize}
                  onChange={(e) => setPopSize(parseInt(e.target.value))}
                  className="w-full accent-sky-500"
                />
              </div>
              <div>
                <label className="block text-xs text-ink-muted mb-1">Generations: {generations}</label>
                <input
                  type="range"
                  min="15"
                  max="80"
                  step="5"
                  value={generations}
                  onChange={(e) => setGenerations(parseInt(e.target.value))}
                  className="w-full accent-sky-500"
                />
              </div>
            </div>

            <div className="mt-2">
              <label className="block text-xs text-ink-muted mb-1">Rotation Step (Δθ): {rotationAngleDeg}°</label>
              <input
                type="range"
                min="1.0"
                max="15.0"
                step="0.5"
                value={rotationAngleDeg}
                onChange={(e) => setRotationAngleDeg(parseFloat(e.target.value))}
                className="w-full accent-sky-500"
              />
            </div>
          </div>

          <button
            onClick={handleRunOptimization}
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 py-2.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-ink-primary font-medium text-xs shadow-card transition"
          >
            {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            <span>{loading ? 'Optimizing Fleet Allocation...' : 'Execute Multi-Objective Optimization'}</span>
          </button>
        </div>

      </div>

      {/* Metric Scorecards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <StatCard
          title="Optimization Runtime"
          value={results ? `${results.execution_time_seconds.toFixed(3)}s` : '---'}
          icon={Cpu}
          subtitle={results ? `Algorithm: ${results.algorithm_used}` : ''}
        />
        <StatCard
          title="Pareto Front Size"
          value={results ? results.num_pareto_solutions : '---'}
          unit="Points"
          icon={Layers}
          subtitle="Non-dominated set"
        />
        <StatCard
          title="Lowest Fleet Cost"
          value={results && results.pareto_front.length > 0 ? `$${Math.min(...results.pareto_front.map(s => s.total_cost_usd)).toLocaleString()}` : '---'}
          icon={DollarSign}
          subtitle="Minimum OPEX point"
        />
        <StatCard
          title="Lowest GHG Emissions"
          value={results && results.pareto_front.length > 0 ? `${Math.min(...results.pareto_front.map(s => s.total_ghg_emissions_tons)).toFixed(1)}t` : '---'}
          unit="CO₂-eq"
          icon={Leaf}
          subtitle="Minimum carbon point"
        />
      </div>

      {/* 2D Pareto Front Scatter Chart */}
      <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
          <div>
            <h3 className="text-sm font-semibold text-ink-primary flex items-center gap-2">
              <Award className="w-4 h-4 text-sky-400" />
              <span>Pareto Optimal Frontier (Operational Cost vs Lifecycle GHG Emissions)</span>
            </h3>
            <p className="text-xs text-ink-muted">
              Select any candidate point on the non-dominated front to inspect vessel scheduling and CII grades.
            </p>
          </div>

          <div className="flex items-center gap-3 text-xs font-medium">
            <span className="flex items-center gap-1 text-ink-secondary">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" /> Grade A/B
            </span>
            <span className="flex items-center gap-1 text-ink-secondary">
              <span className="w-2.5 h-2.5 rounded-full bg-amber-400 inline-block" /> Grade C
            </span>
            <span className="flex items-center gap-1 text-ink-secondary">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-500 inline-block" /> Grade D/E
            </span>
          </div>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 30, bottom: 20, left: 10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis 
                type="number" 
                dataKey="x" 
                name="Cost" 
                unit=" $" 
                stroke="#64748B" 
                tick={{ fontSize: 11 }}
                tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`}
              />
              <YAxis 
                type="number" 
                dataKey="y" 
                name="GHG Emissions" 
                unit=" t" 
                stroke="#64748B" 
                tick={{ fontSize: 11 }}
              />
              <Tooltip 
                cursor={{ strokeDasharray: '3 3' }}
                content={({ payload }) => {
                  if (!payload || !payload.length) return null;
                  const data = payload[0].payload;
                  return (
                    <div className="bg-background border border-border-subtle p-3 rounded-lg shadow-xl text-xs font-sans">
                      <div className="flex items-center justify-between gap-4 font-medium text-ink-primary mb-1">
                        <span>Solution #{data.rank} {data.isKnee && '⭐ Balanced Plan'}</span>
                        <span className="px-1.5 py-0.5 rounded text-xs font-mono" style={{ backgroundColor: `${gradeColors[data.grade]}20`, color: gradeColors[data.grade] }}>
                          Grade {data.grade}
                        </span>
                      </div>
                      <p className="text-ink-secondary">Cost: <strong className="text-amber-400 font-mono">${data.x.toLocaleString()}</strong></p>
                      <p className="text-ink-secondary">Emissions: <strong className="text-emerald-400 font-mono">{data.y.toFixed(1)} t CO₂</strong></p>
                      <p className="text-ink-muted">Deployed: {data.vesselsCount} vessels ({data.capacity.toLocaleString()} t)</p>
                    </div>
                  );
                }}
              />
              <Scatter 
                data={paretoScatterData} 
                onClick={(node) => setSelectedSolution(node.sol)}
                className="cursor-pointer"
              >
                {paretoScatterData.map((entry, index) => (
                  <Cell 
                    key={`cell-${index}`} 
                    fill={entry.isKnee ? '#F59E0B' : (gradeColors[entry.grade] || '#0284C7')}
                    stroke={selectedSolution?.pareto_rank === entry.rank ? '#FFFFFF' : 'transparent'}
                    strokeWidth={2}
                    r={entry.isKnee ? 7 : 5}
                  />
                ))}
              </Scatter>
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Selected Solution Inspector & Vessel Breakdown Table */}
      {selectedSolution && (
        <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border-subtle pb-3">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-semibold text-ink-primary">
                  Fleet Deployment Schedule — Solution #{selectedSolution.pareto_rank}
                </h3>
                {results?.best_compromise_solution?.pareto_rank === selectedSolution.pareto_rank && (
                  <span className="px-2 py-0.5 rounded bg-amber-950/40 text-amber-400 border border-amber-800/60 text-xs font-semibold">
                    ⭐ Recommended Balanced Plan
                  </span>
                )}
              </div>
              <p className="text-xs text-ink-muted mt-0.5">
                Demand Fulfilled: <strong className="text-ink-primary font-mono">{selectedSolution.total_capacity_tons.toLocaleString()} / {cargoDemand.toLocaleString()} t</strong> ({selectedSolution.demand_satisfied_pct.toFixed(1)}%) | Overall Fleet CII: <strong className="text-emerald-400">Grade {selectedSolution.fleet_cii_rating}</strong>
              </p>
            </div>

            <button
              onClick={exportJSON}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-ink-primary border border-border-subtle text-xs font-medium transition"
            >
              <Download className="w-3.5 h-3.5 text-ink-muted" />
              <span>Export Plan JSON</span>
            </button>
          </div>

          <div className="overflow-x-auto rounded-lg border border-border-subtle">
            <table className="w-full text-left text-xs text-ink-secondary">
              <thead className="bg-slate-900 text-ink-muted uppercase font-mono text-xs">
                <tr>
                  <th className="p-3">Vessel Name</th>
                  <th className="p-3">Vessel Type</th>
                  <th className="p-3">DWT (t)</th>
                  <th className="p-3">Assigned SOG</th>
                  <th className="p-3">Fuel Type</th>
                  <th className="p-3">Fuel Consumed</th>
                  <th className="p-3">Bunker Cost</th>
                  <th className="p-3">Charter/Maint</th>
                  <th className="p-3">Shore Power</th>
                  <th className="p-3">GHG (t CO₂)</th>
                  <th className="p-3">CII Grade</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80 bg-slate-900/40 font-mono">
                {selectedSolution.deployed_vessels.map((v, i) => (
                  <tr key={i} className="hover:bg-slate-800/40">
                    <td className="p-3 font-sans font-semibold text-ink-primary">{v.vessel_name}</td>
                    <td className="p-3 font-sans text-ink-muted">{v.vessel_type}</td>
                    <td className="p-3 text-ink-primary">{v.dwt.toLocaleString()}</td>
                    <td className="p-3 text-ink-primary">{v.speed_knots} kts</td>
                    <td className="p-3 font-sans text-sky-400 font-medium">{v.fuel_type}</td>
                    <td className="p-3 text-ink-secondary">{v.fuel_consumption_tons.toFixed(2)} t</td>
                    <td className="p-3 text-amber-400">${v.fuel_cost_usd.toLocaleString()}</td>
                    <td className="p-3 text-ink-muted">${v.charter_cost_usd.toLocaleString()}</td>
                    <td className="p-3 font-sans">
                      {v.shore_power_used ? (
                        <span className="text-emerald-400 font-medium">Connected</span>
                      ) : (
                        <span className="text-slate-500">Off</span>
                      )}
                    </td>
                    <td className="p-3 text-emerald-400">{v.ghg_emissions_tons.toFixed(2)}</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded font-medium text-xs ${
                        v.cii_grade === 'A' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-amber-500/20 text-amber-400'
                      }`}>
                        Grade {v.cii_grade}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Optimization Run History */}
      {history.length > 0 && (
        <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-medium text-ink-primary">Optimization Run History</h3>
            <button
              type="button"
              onClick={() => {
                setHistory([]);
                localStorage.removeItem('qifc_opt_history');
              }}
              className="text-xs text-ink-muted hover:text-ink-primary"
            >
              Clear history
            </button>
          </div>
          <div className="overflow-x-auto rounded-lg border border-border-subtle">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900 text-ink-muted font-mono">
                <tr>
                  <th className="p-2.5">Time</th>
                  <th className="p-2.5">Route</th>
                  <th className="p-2.5">Distance</th>
                  <th className="p-2.5">Engine</th>
                  <th className="p-2.5">Solutions</th>
                  <th className="p-2.5">Min Cost</th>
                  <th className="p-2.5">Min GHG</th>
                  <th className="p-2.5">Balanced-plan CII</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80 font-mono">
                {history.map((h, idx) => (
                  <tr key={idx} className="hover:bg-slate-800/40">
                    <td className="p-2.5 text-ink-muted">{h.timestamp}</td>
                    <td className="p-2.5 font-sans text-ink-primary">{h.route}</td>
                    <td className="p-2.5 text-ink-secondary">{Number(h.distanceNm).toLocaleString()} nm</td>
                    <td className="p-2.5 text-sky-400">{h.algorithm}</td>
                    <td className="p-2.5 text-ink-primary">{h.solutions}</td>
                    <td className="p-2.5 text-amber-400">${Number(h.minCost).toLocaleString()}</td>
                    <td className="p-2.5 text-emerald-400">{h.minGhg} t</td>
                    <td className="p-2.5 text-ink-primary">Grade {h.kneeCii}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

    </div>
  );
}
