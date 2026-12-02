import React, { useState, useEffect } from 'react';
import { 
  Gauge, 
  Flame, 
  Wind, 
  Compass, 
  Waves, 
  DollarSign, 
  ShieldCheck, 
  Upload, 
  Play, 
  RefreshCw,
  Sliders,
  Ship,
  Layers,
  FileSpreadsheet
} from 'lucide-react';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer, 
  Legend 
} from 'recharts';
import { api } from '../api/client';
import CIIGauge from '../components/CIIGauge';
import { estimateVoyageFuelAndGhg } from '../utils/physics';
import StatCard from '../components/StatCard';

export default function Predictor({ vessels, fuels, modelMetrics }) {
  const [loading, setLoading] = useState(false);
  const [prediction, setPrediction] = useState(null);
  const [sensitivityData, setSensitivityData] = useState([]);
  const [activeMode, setActiveMode] = useState('single');
  
  // Form State
  const [form, setForm] = useState({
    vessel_name: 'CPS Triton',
    vessel_type: 'Container Ship (Feeder)',
    dwt: 22000,
    speed_knots: 16.0,
    distance_nm: 2450.0,
    fuel_type: 'Methanol',
    weather_condition: 'Moderate',
    wave_height_m: 2.2,
    wind_speed_knots: 18.0,
    current_speed_knots: 0.4,
    draft_m: 8.5,
    seafloor_depth_m: 150.0,
  });

  // Batch CSV state
  const [batchFile, setBatchFile] = useState(null);
  const [batchResults, setBatchResults] = useState([]);
  const [batchLoading, setBatchLoading] = useState(false);

  // Sync preset selection
  const handleVesselPresetChange = (vName) => {
    const v = vessels?.find((item) => item.vessel_name === vName);
    if (v) {
      setForm((prev) => ({
        ...prev,
        vessel_name: v.vessel_name,
        vessel_type: v.vessel_type,
        dwt: v.dwt,
        speed_knots: v.design_speed,
      }));
    }
  };

  const handlePredict = async (currentForm = form) => {
    setLoading(true);
    try {
      const res = await api.predictFuel(currentForm);
      setPrediction(res);

      // Generate speed sensitivity curve data
      const speeds = [10, 12, 14, 16, 18, 20, 22, 24];
      const fuelMeta = fuels?.[currentForm.fuel_type];
      const curve = speeds.map((s) => {
        const { fuelTons, ghgTons } = estimateVoyageFuelAndGhg({
          dwt: currentForm.dwt,
          speedKnots: s,
          distanceNm: currentForm.distance_nm,
          lhvMjPerKg: fuelMeta?.lhv_mj_per_kg || 40.2,
          emissionFactorMj: fuelMeta?.emission_factor_mj || 0.085,
        });
        return {
          speed: s,
          fuel: Number(fuelTons.toFixed(1)),
          emissions: Number(ghgTons.toFixed(1)),
        };
      });
      setSensitivityData(curve);
    } catch (err) {
      console.error('Prediction error:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    handlePredict(form);
  }, []);

  const handleBatchUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBatchFile(file);
    setBatchLoading(true);

    const reader = new FileReader();
    reader.onload = async (event) => {
      try {
        const text = event.target.result;
        const lines = text.split('\n').filter((l) => l.trim() !== '');
        
        const voyages = [];
        for (let i = 1; i < Math.min(lines.length, 50); i++) {
          const cols = lines[i].split(',').map((c) => c.trim());
          if (cols.length >= 4) {
            voyages.push({
              vessel_name: cols[0] || `Vessel-${i}`,
              vessel_type: 'Container Ship (Feeder)',
              dwt: parseFloat(cols[1]) || 22000,
              speed_knots: parseFloat(cols[2]) || 15.0,
              distance_nm: parseFloat(cols[3]) || 1500.0,
              fuel_type: cols[4] || 'HFO',
              weather_condition: 'Moderate',
              wave_height_m: 2.0,
              wind_speed_knots: 15.0,
            });
          }
        }

        if (voyages.length > 0) {
          const results = await api.batchPredict(voyages);
          setBatchResults(results);
        }
      } catch (err) {
        console.error('Batch CSV error:', err);
      } finally {
        setBatchLoading(false);
      }
    };
    reader.readAsText(file);
  };

  return (
    <div className="space-y-6">
      
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl sm:text-2xl font-medium text-ink-primary  flex items-center gap-2">
            <Gauge className="w-5 h-5 text-sky-400" />
            <span>Hydrodynamic Propulsion &amp; Fuel Predictor</span>
          </h2>
          <p className="text-xs sm:text-sm text-ink-muted mt-0.5">
            Physics-informed CatBoost regressor (test R² = 0.995) computing voyage fuel, confidence bounds, and IMO CII compliance.
          </p>
        </div>

        <div className="flex items-center gap-1 bg-card p-1 rounded-lg border border-border-subtle">
          <button
            onClick={() => setActiveMode('single')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
              activeMode === 'single' ? 'bg-slate-800 text-ink-primary shadow-card border border-border-subtle' : 'text-ink-muted hover:text-ink-primary'
            }`}
          >
            Voyage Estimator
          </button>
          <button
            onClick={() => setActiveMode('batch')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
              activeMode === 'batch' ? 'bg-slate-800 text-ink-primary shadow-card border border-border-subtle' : 'text-ink-muted hover:text-ink-primary'
            }`}
          >
            Batch Fleet CSV
          </button>
        </div>
      </div>

      {activeMode === 'single' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          
          {/* Inputs Section */}
          <div className="lg:col-span-5 bg-card border border-border-subtle rounded-xl p-5 shadow-card space-y-4">
            <div className="flex items-center justify-between border-b border-border-subtle pb-3">
              <span className="text-xs font-medium  text-ink-muted">Voyage Configuration</span>
              <button
                onClick={() => handlePredict(form)}
                disabled={loading}
                className="flex items-center gap-1.5 text-xs text-sky-400 hover:text-sky-300 transition"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                <span>Recalculate</span>
              </button>
            </div>

            {/* Vessel Preset */}
            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1">Vessel Preset</label>
              <select
                value={form.vessel_name}
                onChange={(e) => handleVesselPresetChange(e.target.value)}
                className="w-full bg-slate-900 border border-border-subtle rounded-lg px-3 py-2 text-xs text-ink-primary focus:outline-none focus:border-sky-500"
              >
                {vessels?.map((v) => (
                  <option key={v.vessel_name} value={v.vessel_name}>
                    {v.vessel_name} — {v.vessel_type} ({v.dwt.toLocaleString()} DWT)
                  </option>
                ))}
              </select>
            </div>

            {/* Fuel Selection */}
            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1">Bunker Fuel Selection</label>
              <select
                value={form.fuel_type}
                onChange={(e) => setForm({ ...form, fuel_type: e.target.value })}
                className="w-full bg-slate-900 border border-border-subtle rounded-lg px-3 py-2 text-xs text-ink-primary focus:outline-none focus:border-sky-500"
              >
                {fuels && Object.keys(fuels).map((f) => (
                  <option key={f} value={f}>
                    {f} — {fuels[f].name} (LHV: {fuels[f].lhv_mj_per_kg} MJ/kg, {fuels[f].ghg_reduction_pct}% GHG Cut)
                  </option>
                ))}
              </select>
            </div>

            {/* DWT & Speed */}
            <div className="space-y-3 pt-1">
              <div>
                <div className="flex justify-between text-xs text-ink-secondary mb-1">
                  <span>Deadweight Tonnage (DWT)</span>
                  <span className="font-mono font-semibold text-ink-primary">{form.dwt.toLocaleString()} t</span>
                </div>
                <input
                  type="range"
                  min="2000"
                  max="100000"
                  step="1000"
                  value={form.dwt}
                  onChange={(e) => setForm({ ...form, dwt: parseFloat(e.target.value) })}
                  className="w-full accent-sky-500"
                />
              </div>

              <div>
                <div className="flex justify-between text-xs text-ink-secondary mb-1">
                  <span>Speed Over Ground (SOG)</span>
                  <span className="font-mono font-semibold text-ink-primary">{form.speed_knots.toFixed(1)} knots</span>
                </div>
                <input
                  type="range"
                  min="8.0"
                  max="24.0"
                  step="0.5"
                  value={form.speed_knots}
                  onChange={(e) => setForm({ ...form, speed_knots: parseFloat(e.target.value) })}
                  className="w-full accent-sky-500"
                />
              </div>

              <div>
                <div className="flex justify-between text-xs text-ink-secondary mb-1">
                  <span>Voyage Distance</span>
                  <span className="font-mono font-semibold text-ink-primary">{form.distance_nm.toLocaleString()} nm</span>
                </div>
                <input
                  type="range"
                  min="100"
                  max="12000"
                  step="100"
                  value={form.distance_nm}
                  onChange={(e) => setForm({ ...form, distance_nm: parseFloat(e.target.value) })}
                  className="w-full accent-sky-500"
                />
              </div>
            </div>

            {/* Environmental Conditions */}
            <div className="pt-2 border-t border-border-subtle space-y-3">
              <span className="text-xs font-medium  text-ink-muted block">Environmental State</span>
              
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-ink-muted mb-1">Weather Condition</label>
                  <select
                    value={form.weather_condition}
                    onChange={(e) => setForm({ ...form, weather_condition: e.target.value })}
                    className="w-full bg-slate-900 border border-border-subtle rounded-md p-1.5 text-xs text-ink-primary"
                  >
                    <option value="Calm">Calm (Beaufort 0-2)</option>
                    <option value="Moderate">Moderate (Beaufort 3-5)</option>
                    <option value="Stormy">Stormy (Beaufort 6-8)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-ink-muted mb-1">Significant Wave: {form.wave_height_m}m</label>
                  <input
                    type="range"
                    min="0"
                    max="8"
                    step="0.2"
                    value={form.wave_height_m}
                    onChange={(e) => setForm({ ...form, wave_height_m: parseFloat(e.target.value) })}
                    className="w-full accent-sky-500"
                  />
                </div>
              </div>
            </div>

            <button
              onClick={() => handlePredict(form)}
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 py-2.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-ink-primary font-medium text-xs shadow-card transition"
            >
              {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
              <span>{loading ? 'Evaluating Hydrodynamics...' : 'Compute Voyage Profile'}</span>
            </button>
          </div>

          {/* Results Display */}
          <div className="lg:col-span-7 space-y-5">
            
            {/* 4 Clean Metric Cards */}
            <div className="grid grid-cols-2 sm:grid-cols-2 gap-3">
              <StatCard
                title="Predicted Consumption"
                value={prediction ? prediction.predicted_fuel_tons.toFixed(2) : '---'}
                unit="Tons"
                icon={Flame}
                delta={prediction ? `95% CI: [${prediction.confidence_interval_tons[0].toFixed(1)}, ${prediction.confidence_interval_tons[1].toFixed(1)}] t` : ''}
              />
              <StatCard
                title="Lifecycle GHG Emissions"
                value={prediction ? prediction.lifecycle_ghg_emissions_tons.toFixed(2) : '---'}
                unit="t CO₂-eq"
                icon={ShieldCheck}
                delta={prediction ? `${(prediction.total_energy_mj / 1e6).toFixed(1)} GJ total energy` : ''}
              />
              <StatCard
                title="Estimated Bunker Cost"
                value={prediction ? `$${prediction.fuel_cost_usd.toLocaleString()}` : '---'}
                icon={DollarSign}
                subtitle={`@ $${fuels?.[form.fuel_type]?.cost_per_ton || 0}/ton (${form.fuel_type})`}
              />
              <StatCard
                title="Attained Carbon Intensity"
                value={prediction ? prediction.attained_cii.toFixed(2) : '---'}
                unit="g CO₂/DWT·nm"
                icon={Gauge}
                delta={prediction ? `Grade ${prediction.cii_grade} (${prediction.cii_compliant ? 'Compliant' : 'Non-Compliant'})` : ''}
                deltaType={prediction?.cii_compliant ? 'positive' : 'negative'}
              />
            </div>

            {/* IMO CII Rating Meter */}
            {prediction && (
              <CIIGauge
                grade={prediction.cii_grade}
                attained={prediction.attained_cii}
                required={prediction.required_cii}
                isCompliant={prediction.cii_compliant}
              />
            )}

            {/* Speed Sensitivity Curve Chart */}
            <div className="bg-card border border-border-subtle rounded-xl p-5 shadow-card">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h4 className="text-sm font-semibold text-ink-primary">Speed Sensitivity &amp; Power Law (P ∝ v³)</h4>
                  <p className="text-xs text-ink-muted">Hydrodynamic curve showing non-linear fuel scaling vs operating speed</p>
                </div>
                <span className="text-xs font-mono text-ink-secondary bg-slate-800 px-2 py-0.5 rounded border border-border-subtle">
                  {form.fuel_type}
                </span>
              </div>

              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={sensitivityData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                    <XAxis dataKey="speed" stroke="#64748B" unit=" kts" tick={{ fontSize: 11 }} />
                    <YAxis stroke="#64748B" unit=" t" tick={{ fontSize: 11 }} />
                    <Tooltip 
                      contentStyle={{ backgroundColor: '#0B0F19', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                      formatter={(val, name) => [`${val} tons`, name === 'fuel' ? 'Fuel Consumed' : 'GHG Emissions']}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                    <Line type="monotone" dataKey="fuel" stroke="#0284C7" strokeWidth={2.5} dot={{ fill: '#0284C7', r: 3 }} name="Fuel (tons)" />
                    <Line type="monotone" dataKey="emissions" stroke="#10B981" strokeWidth={2} strokeDasharray="4 4" name="GHG (t CO₂)" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

          </div>

        </div>
      ) : (
        /* Batch Evaluation Tab */
        <div className="bg-card border border-border-subtle rounded-xl p-6 shadow-card space-y-6">
          <div className="max-w-xl">
            <h3 className="text-base font-medium text-ink-primary mb-1">Batch Fleet Dataset Evaluation</h3>
            <p className="text-xs text-ink-muted mb-4">
              Upload a CSV file containing voyage logs with columns: <code className="text-ink-secondary font-mono bg-slate-900 px-1 py-0.5 rounded">vessel_name, dwt, speed_knots, distance_nm, fuel_type</code>
            </p>

            <label className="flex flex-col items-center justify-center p-6 border border-dashed border-border-subtle hover:border-slate-500 rounded-xl cursor-pointer bg-slate-900/40 hover:bg-slate-900/80 transition">
              <Upload className="w-7 h-7 text-ink-muted mb-2" />
              <span className="text-xs font-semibold text-ink-primary">Click to upload or drag &amp; drop CSV</span>
              <span className="text-xs text-slate-500 mt-1">Accepts standard .csv voyage logs</span>
              <input type="file" accept=".csv" onChange={handleBatchUpload} className="hidden" />
            </label>
          </div>

          {batchLoading && (
            <div className="flex items-center gap-2 text-sky-400 text-xs font-mono">
              <RefreshCw className="w-4 h-4 animate-spin" />
              <span>Running CatBoost inference across batch voyages...</span>
            </div>
          )}

          {batchResults.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-sm font-semibold text-ink-primary">Batch Prediction Output ({batchResults.length} Voyages)</h4>
              <div className="overflow-x-auto rounded-lg border border-border-subtle">
                <table className="w-full text-left text-xs text-ink-secondary">
                  <thead className="bg-slate-900 text-ink-muted uppercase font-mono text-xs">
                    <tr>
                      <th className="p-3">Vessel</th>
                      <th className="p-3">Fuel</th>
                      <th className="p-3">Predicted Fuel (t)</th>
                      <th className="p-3">95% CI</th>
                      <th className="p-3">Fuel Cost</th>
                      <th className="p-3">GHG (t CO₂)</th>
                      <th className="p-3">CII Grade</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80 bg-slate-900/40 font-mono">
                    {batchResults.map((r, i) => (
                      <tr key={i} className="hover:bg-slate-800/40">
                        <td className="p-3 font-sans font-semibold text-ink-primary">{r.vessel_name}</td>
                        <td className="p-3 font-sans">{r.fuel_type}</td>
                        <td className="p-3 text-ink-primary">{r.predicted_fuel_tons.toFixed(2)}</td>
                        <td className="p-3 text-ink-muted">[{r.confidence_interval_tons[0].toFixed(1)}, {r.confidence_interval_tons[1].toFixed(1)}]</td>
                        <td className="p-3 text-amber-400">${r.fuel_cost_usd.toLocaleString()}</td>
                        <td className="p-3 text-emerald-400">{r.lifecycle_ghg_emissions_tons.toFixed(2)}</td>
                        <td className="p-3">
                          <span className={`px-2 py-0.5 rounded font-medium text-xs ${
                            r.cii_grade === 'A' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-amber-500/20 text-amber-400'
                          }`}>
                            Grade {r.cii_grade}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

    </div>
  );
}
