import React from 'react';
import {
  Ship,
  Cpu,
  Flame,
  GitCompare,
  Gauge,
  LayoutGrid,
  ExternalLink,
  Terminal,
} from 'lucide-react';

export default function Navbar({ activeTab, setActiveTab, apiStatus }) {
  const navItems = [
    { id: 'overview', label: 'Overview', icon: LayoutGrid },
    { id: 'optimizer', label: 'Optimizer', icon: Cpu },
    { id: 'scenarios', label: 'Fuel scenarios', icon: Flame },
    { id: 'benchmark', label: 'Benchmark', icon: GitCompare },
    { id: 'predictor', label: 'Predictor', icon: Gauge },
  ];

  const isOnline = apiStatus === 'online';

  return (
    <header className="sticky top-0 z-50 bg-background/95 backdrop-blur border-b border-border-subtle">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Brand Wordmark */}
          <button
            type="button"
            className="flex items-center gap-3 text-left group select-none"
            onClick={() => setActiveTab('overview')}
          >
            <div className="w-8 h-8 rounded-lg bg-card-hover border border-border-subtle flex items-center justify-center text-maritime-400">
              <Ship className="w-4 h-4" strokeWidth={1.5} />
            </div>
            <div>
              <span className="text-sm font-medium text-ink-primary block leading-tight">
                QIFC Maritime
              </span>
              <span className="text-xs text-ink-muted block leading-tight">
                Fleet optimization &amp; propulsion
              </span>
            </div>
          </button>

          {/* Segmented Navigation */}
          <nav className="hidden md:flex items-center gap-1 bg-card p-1 rounded-lg border border-border-subtle">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className={`flex items-center gap-2 px-3 py-1.5 rounded-md text-xs font-medium transition-[background-color,color,border-color] duration-150 ease-out ${
                    isActive
                      ? 'bg-card-hover text-ink-primary border border-border-active shadow-card'
                      : 'text-ink-secondary hover:text-ink-primary border border-transparent'
                  }`}
                >
                  <Icon
                    className={`w-4 h-4 ${isActive ? 'text-maritime-400' : 'text-ink-muted'}`}
                    strokeWidth={1.5}
                  />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Status & Utility Links */}
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs font-mono text-ink-secondary bg-card border border-border-subtle">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  isOnline ? 'bg-[#4cc38a]' : 'bg-amber-400'
                }`}
              />
              <span>{isOnline ? 'API online' : 'API offline'}</span>
            </div>

            <a
              href="http://localhost:8501"
              target="_blank"
              rel="noreferrer"
              className="hidden lg:flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs text-ink-secondary hover:text-ink-primary bg-card border border-border-subtle hover:border-border-active transition-colors duration-150"
              title="Open Streamlit console"
            >
              <span>Streamlit</span>
              <ExternalLink className="w-3.5 h-3.5 text-ink-muted" strokeWidth={1.5} />
            </a>

            <a
              href="http://localhost:8000/docs"
              target="_blank"
              rel="noreferrer"
              className="hidden sm:flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs text-ink-primary bg-card-hover border border-border-subtle hover:border-border-active transition-colors duration-150"
              title="Open Swagger API docs"
            >
              <Terminal className="w-3.5 h-3.5 text-ink-muted" strokeWidth={1.5} />
              <span>API docs</span>
            </a>
          </div>
        </div>
      </div>

      {/* Mobile Tab Strip */}
      <div className="flex md:hidden overflow-x-auto px-4 py-2 border-t border-border-subtle bg-deepest gap-2">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setActiveTab(item.id)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs whitespace-nowrap transition-colors duration-150 ${
                isActive
                  ? 'bg-card-hover text-ink-primary font-medium border border-border-active'
                  : 'text-ink-secondary'
              }`}
            >
              <Icon className="w-3.5 h-3.5" strokeWidth={1.5} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>
    </header>
  );
}
