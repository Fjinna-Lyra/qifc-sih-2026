import React from 'react';
import { Panel } from './Panel';

export default function StatCard({
  title,
  value,
  unit,
  delta,
  deltaType = 'positive',
  subtitle,
}) {
  const deltaColor =
    deltaType === 'positive'
      ? 'text-[#4cc38a]'
      : deltaType === 'neutral'
      ? 'text-ink-secondary'
      : 'text-[#e5484d]';

  return (
    <Panel className="flex flex-col justify-between transition-[border-color] duration-150 ease-out hover:border-border-active">
      <div>
        <span className="text-xs font-normal text-ink-secondary">{title}</span>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-2xl sm:text-3xl font-medium text-ink-primary font-mono tabular-nums leading-none">
            {value}
          </span>
          {unit && <span className="text-xs text-ink-muted">{unit}</span>}
        </div>
      </div>

      {(delta || subtitle) && (
        <div className="mt-4 pt-3 border-t border-border-subtle flex items-center justify-between gap-2 text-xs">
          {delta && <span className={`font-mono tabular-nums ${deltaColor}`}>{delta}</span>}
          {subtitle && <span className="text-ink-muted truncate">{subtitle}</span>}
        </div>
      )}
    </Panel>
  );
}
