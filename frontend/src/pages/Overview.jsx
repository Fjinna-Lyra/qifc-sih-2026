import React from 'react';
import { ArrowRight, ArrowUpRight, Navigation, Ship } from 'lucide-react';
import StatCard from '../components/StatCard';
import { Panel } from '../components/Panel';

export default function Overview({ setActiveTab, healthData, routes, vessels, fuels }) {
  const corridors = routes ? Object.entries(routes) : [];
  const candidateFleet = vessels || [];

  const r2Pct = ((healthData?.model_test_r2 || 0.9948) * 100).toFixed(2);

  // Best well-to-wake GHG cut vs HFO, read from the backend's fuel catalogue.
  const bestFuel = Object.entries(fuels || {}).reduce(
    (best, [key, f]) => ((f.ghg_reduction_pct ?? 0) > (best?.pct ?? -1) ? { key, pct: f.ghg_reduction_pct } : best),
    null
  );

  return (
    <div className="space-y-6">
      {/* Operations Header */}
      <Panel padding="p-6">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <h1 className="text-2xl sm:text-3xl font-medium text-ink-primary tracking-tight">
              Fleet operations &amp; propulsion optimization
            </h1>
            <p className="mt-2 text-sm text-ink-secondary leading-relaxed">
              Multi-objective deployment planning using Quantum-Inspired Evolutionary Optimization (QIEA) alongside CatBoost hydrodynamic fuel prediction for IMO 2030 CII compliance.
            </p>
          </div>

          {/* Primary + Secondary Action */}
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => setActiveTab('optimizer')}
              className="flex items-center gap-2 px-4 py-2.5 rounded-lg bg-maritime-600 hover:bg-maritime-500 text-white font-medium text-xs transition-colors duration-150"
            >
              <span>Run fleet optimizer</span>
              <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('predictor')}
              className="flex items-center gap-2 px-4 py-2.5 rounded-lg bg-card-hover hover:border-border-active text-ink-primary border border-border-subtle font-medium text-xs transition-colors duration-150"
            >
              <span>Propulsion calculator</span>
            </button>
          </div>
        </div>
      </Panel>

      {/* KPI Metric Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Predictor accuracy"
          value={`${r2Pct}%`}
          unit="R²"
          delta="RMSE 11.79 t"
          subtitle="6,440 voyages"
        />
        <StatCard
          title="Max fuel abatement"
          value={bestFuel ? `${bestFuel.pct}%` : '—'}
          unit="Well-to-wake"
          delta={bestFuel ? `Best: ${bestFuel.key}` : 'Loading fuels'}
          subtitle="vs HFO baseline"
        />
        <StatCard
          title="IMO CII standard"
          value="MEPC.337"
          unit="(76)"
          delta="Grades A to E"
          deltaType="neutral"
          subtitle="2030 baseline"
        />
        <StatCard
          title="Optimization engine"
          value="QIEA"
          unit="NumPy"
          delta="Q-bit amplitudes"
          deltaType="neutral"
          subtitle="Pareto frontier"
        />
      </div>

      {/* Corridors and Fleet Section */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Designated Shipping Corridors */}
        <Panel className="lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-medium text-ink-primary flex items-center gap-2">
                <Navigation className="w-4 h-4 text-maritime-400" strokeWidth={1.5} />
                <span>Active green shipping corridors</span>
              </h3>
              <p className="text-xs text-ink-secondary mt-1">
                Pre-configured operational routes with port shore-power availability
              </p>
            </div>
            <span className="text-xs font-mono tabular-nums text-ink-muted">
              {corridors.length} corridors
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {corridors.map(([rId, r]) => (
              <button
                type="button"
                key={rId}
                onClick={() => setActiveTab('optimizer')}
                className="text-left bg-card-subtle hover:bg-card-hover p-4 rounded-lg border border-border-subtle hover:border-border-active transition-colors duration-150 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-mono text-maritime-400">{rId}</span>
                    <span className="text-xs font-mono tabular-nums text-ink-muted">
                      {r.distance_nm.toLocaleString()} nm
                    </span>
                  </div>

                  <h4 className="text-sm font-medium text-ink-primary mt-2">{r.name}</h4>
                  <p className="text-xs text-ink-secondary mt-0.5">
                    {r.origin} → {r.destination}
                  </p>
                </div>

                <div className="mt-3 pt-2.5 border-t border-border-subtle flex items-center justify-between text-xs">
                  <span className="text-ink-muted">
                    Sea state: <span className="text-ink-secondary">{r.dominant_weather}</span>
                  </span>
                  <span className={r.shore_power_avail_origin ? 'text-[#4cc38a]' : 'text-ink-muted'}>
                    {r.shore_power_avail_origin ? 'Shore power' : 'No grid berth'}
                  </span>
                </div>
              </button>
            ))}
          </div>
        </Panel>

        {/* Fleet Specification Summary */}
        <Panel className="flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-1">
              <h3 className="text-sm font-medium text-ink-primary flex items-center gap-2">
                <Ship className="w-4 h-4 text-maritime-400" strokeWidth={1.5} />
                <span>Candidate fleet</span>
              </h3>
              <span className="text-xs font-mono tabular-nums text-ink-muted">
                {candidateFleet.length} vessels
              </span>
            </div>
            <p className="text-xs text-ink-secondary mb-4">
              Commercial vessel pool configured for dual-fuel evaluation
            </p>

            <div className="space-y-2">
              {candidateFleet.slice(0, 5).map((v, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between p-3 rounded-lg bg-card-subtle border border-border-subtle text-xs"
                >
                  <div>
                    <span className="font-medium text-ink-primary block">{v.vessel_name}</span>
                    <span className="text-xs text-ink-muted">{v.vessel_type}</span>
                  </div>
                  <div className="text-right font-mono tabular-nums">
                    <span className="text-ink-primary block">{v.dwt?.toLocaleString()} DWT</span>
                    <span className="text-ink-muted">{v.design_speed} kts</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => setActiveTab('scenarios')}
            className="mt-4 w-full flex items-center justify-center gap-2 py-2 px-3 rounded-lg bg-card-hover hover:border-border-active text-xs font-medium text-ink-primary border border-border-subtle transition-colors duration-150"
          >
            <span>View marine fuel matrix</span>
            <ArrowUpRight className="w-3.5 h-3.5 text-ink-muted" strokeWidth={1.5} />
          </button>
        </Panel>
      </div>

      {/* Pipeline Architecture */}
      <Panel>
        <h3 className="text-sm font-medium text-ink-primary mb-3">
          Optimization &amp; prediction pipeline
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          <div className="bg-card-subtle p-4 rounded-lg border border-border-subtle">
            <span className="font-medium text-ink-primary block mb-1">1. Hydrodynamic regressor</span>
            <p className="text-ink-secondary leading-relaxed">
              CatBoost model estimating voyage consumption from Admiralty hull scaling, weather, and fuel energy density.
            </p>
          </div>
          <div className="bg-card-subtle p-4 rounded-lg border border-border-subtle">
            <span className="font-medium text-ink-primary block mb-1">2. Quantum QIEA engine</span>
            <p className="text-ink-secondary leading-relaxed">
              Q-bit amplitudes [α, β] and dynamic rotation gates U(Δθ) extracting the cost vs GHG Pareto frontier.
            </p>
          </div>
          <div className="bg-card-subtle p-4 rounded-lg border border-border-subtle">
            <span className="font-medium text-ink-primary block mb-1">3. IMO CII compliance</span>
            <p className="text-ink-secondary leading-relaxed">
              Evaluation of attained carbon intensity against MEPC.337(76) reference lines across grades A through E.
            </p>
          </div>
          <div className="bg-card-subtle p-4 rounded-lg border border-border-subtle">
            <span className="font-medium text-ink-primary block mb-1">4. Decarbonization pathways</span>
            <p className="text-ink-secondary leading-relaxed">
              Alternative marine fuels (LNG, Methanol, Ammonia, Liquid H₂) and port shore-power cold-ironing models.
            </p>
          </div>
        </div>
      </Panel>
    </div>
  );
}
