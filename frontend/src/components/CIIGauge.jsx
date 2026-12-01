import React from 'react';
import { ShieldCheck, AlertTriangle } from 'lucide-react';
import { Panel } from './Panel';

export default function CIIGauge({ grade = 'A', attained = 4.2, required = 5.8, isCompliant = true }) {
  const grades = [
    { label: 'A', desc: 'Superior', bg: 'bg-emerald-600 text-white' },
    { label: 'B', desc: 'Minor superior', bg: 'bg-emerald-500 text-slate-950' },
    { label: 'C', desc: 'Moderate target', bg: 'bg-amber-500 text-slate-950' },
    { label: 'D', desc: 'Minor inferior', bg: 'bg-orange-500 text-white' },
    { label: 'E', desc: 'Inferior', bg: 'bg-rose-600 text-white' },
  ];

  return (
    <Panel>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h4 className="text-sm font-medium text-ink-primary">IMO MEPC.337(76) CII classification</h4>
          <p className="text-xs text-ink-secondary mt-0.5">Carbon intensity indicator compliance rating</p>
        </div>

        <div
          className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium border ${
            isCompliant
              ? 'bg-emerald-950/30 text-[#4cc38a] border-emerald-800/40'
              : 'bg-rose-950/30 text-[#e5484d] border-rose-800/40'
          }`}
        >
          {isCompliant ? (
            <ShieldCheck className="w-4 h-4" strokeWidth={1.5} />
          ) : (
            <AlertTriangle className="w-4 h-4" strokeWidth={1.5} />
          )}
          <span>{isCompliant ? 'IMO compliant' : 'Corrective action required'}</span>
        </div>
      </div>

      {/* Grade Segmented Bar */}
      <div className="grid grid-cols-5 gap-2 my-4">
        {grades.map((g) => {
          const isSelected = grade?.toUpperCase() === g.label;
          return (
            <div
              key={g.label}
              className={`flex flex-col items-center justify-center p-3 rounded-lg border transition-[background-color,border-color] duration-150 ease-out ${
                isSelected
                  ? `${g.bg} border-transparent font-medium`
                  : 'bg-card-subtle border-border-subtle text-ink-muted'
              }`}
            >
              <span className="text-lg font-mono tabular-nums leading-none">{g.label}</span>
              <span className="text-xs mt-1">{g.desc}</span>
            </div>
          );
        })}
      </div>

      {/* Attained vs Reference Numbers */}
      <div className="grid grid-cols-2 gap-3 pt-4 border-t border-border-subtle text-xs">
        <div className="bg-card-subtle p-3 rounded-lg border border-border-subtle">
          <span className="text-ink-secondary block">Attained CII (g CO₂ / DWT·nm)</span>
          <span className="text-base font-medium font-mono tabular-nums text-ink-primary mt-1 block">
            {attained?.toFixed(2) || '0.00'}
          </span>
        </div>
        <div className="bg-card-subtle p-3 rounded-lg border border-border-subtle">
          <span className="text-ink-secondary block">Reference benchmark (g CO₂ / DWT·nm)</span>
          <span className="text-base font-medium font-mono tabular-nums text-ink-secondary mt-1 block">
            {required?.toFixed(2) || '0.00'}
          </span>
        </div>
      </div>
    </Panel>
  );
}
