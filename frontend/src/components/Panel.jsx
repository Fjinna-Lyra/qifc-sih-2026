import React from 'react';

export function Panel({ children, className = '', padding = 'p-5', subtle = false }) {
  const base = subtle ? 'bg-card-subtle border border-border-subtle' : 'bg-card border border-border-subtle shadow-card';
  return (
    <div className={`${base} rounded-xl ${padding} ${className}`}>
      {children}
    </div>
  );
}

export function SectionHeader({ title, subtitle, action }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div>
        <h2 className="text-xl sm:text-2xl font-medium text-ink-primary tracking-tight">{title}</h2>
        {subtitle && <p className="mt-1 text-sm text-ink-secondary">{subtitle}</p>}
      </div>
      {action && <div className="flex items-center gap-2">{action}</div>}
    </div>
  );
}
