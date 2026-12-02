import React, { useState, useEffect } from 'react';
import { 
  GitCompare, 
  Play, 
  RefreshCw, 
  TrendingDown, 
  Award, 
  Clock, 
  Layers, 
  Cpu, 
  CheckCircle2
} from 'lucide-react';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer, 
  Legend, 
  ScatterChart, 
  Scatter
} from 'recharts';
import { api } from '../api/client';
import StatCard from '../components/StatCard';
import PortMapSelector from '../components/PortMapSelector';

export default function Benchmark({ routes, ports = [] }) {
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);

  const [routeId, setRouteId] = useState('R-01');
  const [showMap, setShowMap] = useState(false);
  const [originPortId, setOriginPortId] = useState('CN-SHA');
  const [destPortId, setDestPortId] = useState('NL-RTM');
  const [customDistanceNm, setCustomDistanceNm] = useState(null);
  const [cargoDemand, setCargoDemand] = useState(70000);
  const [generations, setGenerations] = useState(35);
  const [popSize, setPopSize] = useState(30);

  const handleRunBenchmark = async () => {
    setLoading(true);
    try {
      const payload = {
        cargo_demand_tons: parseFloat(cargoDemand),
        route_id: routeId,
        generations: parseInt(generations),
        pop_size: parseInt(popSize),
      };
      const res = await api.runBenchmark(payload);
      setResults(res);
    } catch (err) {
      console.error('Benchmark error:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    handleRunBenchmark();
  }, []);

  const qData = results?.qiea;
  const nData = results?.nsga2;
  const comp = results?.comparison;

  const convergenceData = qData?.convergence_history?.generations?.map((gen, idx) => ({
    gen,
    qieaCost: qData.convergence_history.best_cost[idx],
    nsga2Cost: nData?.convergence_history?.best_cost[idx],
    qieaEmiss: qData.convergence_history.best_emissions[idx],
    nsga2Emiss: nData?.convergence_history?.best_emissions[idx],
  })) || [];

  const qParetoScatter = (qData?.pareto_solutions || []).map((s) => ({
    cost: s.total_cost_usd,
    emissions: s.total_ghg_emissions_tons,
    type: 'QIEA',
  }));

  const nParetoScatter = (nData?.pareto_solutions || []).map((s) => ({
    cost: s.total_cost_usd,
    emissions: s.total_ghg_emissions_tons,
    type: 'NSGA-II',
  }));

  return (
    <div className="space-y-6">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl sm:text-2xl font-medium text-ink-primary  flex items-center gap-2">
            <GitCompare className="w-5 h-5 text-sky-400" />
            <span>Algorithm Benchmarking: QIEA vs NSGA-II</span>
          </h2>
          <p className="text-xs sm:text-sm text-ink-muted mt-0.5">
            Head-to-head empirical validation evaluating generational convergence velocity, Schott spacing uniformity, and runtime.
          </p>
        </div>

        <button
          onClick={handleRunBenchmark}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-ink-primary font-medium text-xs shadow-card transition"
        >
          {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
          <span>{loading ? 'Running Benchmark Suite...' : 'Execute Comparative Suite'}</span>
        </button>
      </div>

      {/* Integrated Port Map */}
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

      {/* Benchmark Controls Bar */}
      <div className="bg-card border border-border-subtle rounded-xl p-4 shadow-card grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div>
          <label className="block text-xs font-medium text-ink-secondary mb-1">Corridor Route</label>
          <select
            value={routeId}
            onChange={(e) => {
              setRouteId(e.target.value);
              if (e.target.value === 'CUSTOM_MAP') setShowMap(true);
            }}
            className="w-full bg-slate-900 border border-border-subtle rounded-lg px-3 py-1.5 text-xs text-ink-primary"
          >
            <option value="CUSTOM_MAP">Open Port Map (2-Tap Selector)</option>
            {routes && Object.entries(routes).map(([k, r]) => (
              <option key={k} value={k}>{r.name}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => {
              const nxt = !showMap;
              setShowMap(nxt);
              if (nxt) setRouteId('CUSTOM_MAP');
            }}
            className="mt-2 w-full py-1 px-2.5 rounded-lg bg-card-hover border border-border-subtle text-xs text-ink-primary"
          >
            {showMap ? 'Close Port Map' : 'Open Port Map'}
          </button>
        </div>

        <div>
          <label className="block text-xs text-ink-secondary mb-1">Cargo Demand: {cargoDemand.toLocaleString()} t</label>
          <input
            type="range"
            min="20000"
            max="150000"
            step="5000"
            value={cargoDemand}
            onChange={(e) => setCargoDemand(parseFloat(e.target.value))}
            className="w-full accent-sky-500"
          />
        </div>

        <div>
          <label className="block text-xs text-ink-secondary mb-1">Generations: {generations}</label>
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

        <div>
          <label className="block text-xs text-ink-secondary mb-1">Population: {popSize}</label>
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
      </div>

      {/* Head-to-Head Scorecard Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="QIEA Execution Runtime"
          value={qData ? `${qData.runtime_seconds.toFixed(3)}s` : '---'}
          icon={Clock}
          delta={comp ? `${comp.qiea_speedup_pct > 0 ? `${comp.qiea_speedup_pct}% faster` : 'Comparable'} vs NSGA-II` : ''}
          subtitle={nData ? `NSGA-II: ${nData.runtime_seconds.toFixed(3)}s` : ''}
        />
        <StatCard
          title="Pareto Solution Density"
          value={qData ? `${qData.num_pareto_solutions} vs ${nData?.num_pareto_solutions || 0}` : '---'}
          unit="Points"
          icon={Layers}
          delta={qData && nData ? `${qData.num_pareto_solutions >= nData.num_pareto_solutions ? '+' : ''}${qData.num_pareto_solutions - nData.num_pareto_solutions} spread coverage` : ''}
          subtitle="Non-dominated yield"
        />
        <StatCard
          title="QIEA Lowest Cost"
          value={qData ? `$${qData.min_cost_usd.toLocaleString()}` : '---'}
          icon={Award}
          delta={comp ? `$${comp.qiea_cost_advantage_usd.toLocaleString()} OPEX advantage` : ''}
          subtitle={nData ? `NSGA-II: $${nData.min_cost_usd.toLocaleString()}` : ''}
        />
        <StatCard
          title="Schott Spacing Metric"
          value={qData ? qData.spacing_metric.toFixed(4) : '---'}
          icon={TrendingDown}
          delta={qData && nData ? (qData.spacing_metric <= nData.spacing_metric ? 'QIEA superior uniformity' : 'NSGA-II leading') : ''}
          subtitle={nData ? `NSGA-II: ${nData.spacing_metric.toFixed(4)}` : ''}
        />
      </div>

      {/* Generational Convergence Plots */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* Cost Convergence */}
        <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
          <h3 className="text-sm font-semibold text-ink-primary mb-1">Operational Cost Convergence ($)</h3>
          <p className="text-xs text-ink-muted mb-4">Generational progress in minimizing operational expenditure</p>

          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={convergenceData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="gen" stroke="#64748B" unit=" gen" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748B" tick={{ fontSize: 10 }} tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} />
                <Tooltip contentStyle={{ backgroundColor: '#0B0F19', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Line type="monotone" dataKey="qieaCost" stroke="#0284C7" strokeWidth={2.5} name="QIEA (Quantum)" dot={{ fill: '#0284C7', r: 3 }} />
                <Line type="monotone" dataKey="nsga2Cost" stroke="#F43F5E" strokeWidth={2} strokeDasharray="4 4" name="NSGA-II (Classical)" dot={{ fill: '#F43F5E', r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* GHG Convergence */}
        <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
          <h3 className="text-sm font-semibold text-ink-primary mb-1">Lifecycle GHG Emissions Convergence (t CO₂)</h3>
          <p className="text-xs text-ink-muted mb-4">Generational progress in minimizing voyage greenhouse emissions</p>

          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={convergenceData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="gen" stroke="#64748B" unit=" gen" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748B" unit=" t" tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0B0F19', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                <Line type="monotone" dataKey="qieaEmiss" stroke="#10B981" strokeWidth={2.5} name="QIEA (Quantum)" dot={{ fill: '#10B981', r: 3 }} />
                <Line type="monotone" dataKey="nsga2Emiss" stroke="#F59E0B" strokeWidth={2} strokeDasharray="4 4" name="NSGA-II (Classical)" dot={{ fill: '#F59E0B', r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

      </div>

      {/* Dual Pareto Front Overlay */}
      <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
        <h3 className="text-sm font-semibold text-ink-primary mb-1">Dual Pareto Optimal Frontier Overlay</h3>
        <p className="text-xs text-ink-muted mb-4">Comparing exploration coverage between quantum and genetic search</p>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 30, left: 20, bottom: 10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis 
                type="number" 
                dataKey="cost" 
                name="Cost" 
                unit=" $" 
                stroke="#64748B" 
                tick={{ fontSize: 11 }}
                tickFormatter={(v) => `$${(v/1000).toFixed(0)}k`} 
              />
              <YAxis 
                type="number" 
                dataKey="emissions" 
                name="GHG Emissions" 
                unit=" t" 
                stroke="#64748B" 
                tick={{ fontSize: 11 }}
              />
              <Tooltip 
                contentStyle={{ backgroundColor: '#0B0F19', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }} 
              />
              <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
              <Scatter name="QIEA Pareto Front" data={qParetoScatter} fill="#0284C7" line shape="circle" />
              <Scatter name="NSGA-II Pareto Front" data={nParetoScatter} fill="#F43F5E" line shape="triangle" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Analytical Comparison Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        <div className="bg-card border border-border-subtle rounded-xl p-4 shadow-card border-l-2 border-l-sky-500">
          <span className="font-semibold text-sky-400 text-xs block mb-1">Q-bit Amplitude Representation</span>
          <p className="text-ink-secondary leading-relaxed">
            By maintaining probability amplitudes [α, β] for combinatorial vessel deployment, QIEA preserves diversity without requiring large population sizes or artificial mutation heuristics.
          </p>
        </div>
        <div className="bg-card border border-border-subtle rounded-xl p-4 shadow-card border-l-2 border-l-emerald-500">
          <span className="font-semibold text-emerald-400 text-xs block mb-1">Rotation Gate Vector Guidance U(Δθ)</span>
          <p className="text-ink-secondary leading-relaxed">
            Dynamic phase updates rotate chromosome probabilities towards the non-dominated Pareto leaders, ensuring uniform spacing and rapid convergence.
          </p>
        </div>
      </div>

    </div>
  );
}
