import React, { useState, useEffect } from 'react';
import Navbar from './components/Navbar';
import Overview from './pages/Overview';
import Optimizer from './pages/Optimizer';
import Scenarios from './pages/Scenarios';
import Benchmark from './pages/Benchmark';
import Predictor from './pages/Predictor';
import { api } from './api/client';
import { AlertCircle, RefreshCw } from 'lucide-react';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [apiStatus, setApiStatus] = useState('connecting');
  const [healthData, setHealthData] = useState(null);
  const [fuels, setFuels] = useState(null);
  const [vessels, setVessels] = useState([]);
  const [routes, setRoutes] = useState({});
  const [ports, setPorts] = useState([]);
  const [connections, setConnections] = useState([]);
  const [error, setError] = useState(null);

  const initData = async () => {
    try {
      setApiStatus('connecting');
      const health = await api.getHealth();
      setHealthData(health);
      setApiStatus('online');

      const [fuelsData, vesselsData, routesData, portsData, connData] = await Promise.all([
        api.getFuels(),
        api.getVessels(),
        api.getRoutes(),
        api.getPorts(),
        api.getPortConnections()
      ]);

      setFuels(fuelsData);
      setVessels(vesselsData);
      setRoutes(routesData);
      setPorts(portsData);
      setConnections(connData);
      setError(null);
    } catch (err) {
      console.warn('Backend connection issue, will retry:', err);
      setApiStatus('offline');
      setError('FastAPI backend offline on port 8000. Start with: python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000');
    }
  };

  useEffect(() => {
    initData();
    const interval = setInterval(initData, 20000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-background text-ink-primary font-sans">
      
      {/* Top Navigation */}
      <Navbar 
        activeTab={activeTab} 
        setActiveTab={setActiveTab} 
        apiStatus={apiStatus}
        modelMetrics={healthData}
      />

      {/* Offline API Notification Banner */}
      {apiStatus === 'offline' && (
        <div className="bg-amber-950/30 border-b border-amber-800/50 px-4 py-2 text-xs text-amber-300 flex items-center justify-between">
          <div className="flex items-center gap-2 max-w-5xl mx-auto">
            <AlertCircle className="w-4 h-4 flex-shrink-0 text-amber-400" />
            <span>FastAPI backend is offline. Start the service using: <code className="font-mono bg-black/40 px-1 py-0.5 rounded text-amber-200">python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload</code></span>
          </div>
          <button 
            onClick={initData}
            className="flex items-center gap-1 text-[11px] bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-700/50 transition"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Retry</span>
          </button>
        </div>
      )}

      {/* Main Content Viewport */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {activeTab === 'overview' && (
          <Overview 
            setActiveTab={setActiveTab}
            healthData={healthData}
            routes={routes}
            vessels={vessels}
            ports={ports}
            fuels={fuels}
          />
        )}

        {activeTab === 'optimizer' && (
          <Optimizer
            routes={routes}
            fuels={fuels}
            ports={ports}
          />
        )}

        {activeTab === 'scenarios' && (
          <Scenarios 
            fuels={fuels}
            vessels={vessels}
            routes={routes}
            ports={ports}
          />
        )}

        {activeTab === 'benchmark' && (
          <Benchmark 
            routes={routes}
            ports={ports}
          />
        )}

        {activeTab === 'predictor' && (
          <Predictor 
            vessels={vessels}
            fuels={fuels}
            modelMetrics={healthData}
          />
        )}
      </main>

      {/* Clean Enterprise Footer */}
      <footer className="border-t border-slate-800 bg-[#0B0F19] py-5 text-xs text-slate-400">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="font-medium text-slate-300">Maritime Green Fleet Decarbonization Platform</span>
            <span className="text-slate-500">•</span>
            <span className="text-slate-400">Smart India Hackathon 2026 (PS 26138)</span>
          </div>
          <div className="flex items-center gap-3 font-mono text-[11px] text-slate-400">
            <span>FastAPI: :8000</span>
            <span>Streamlit: :8501</span>
            <span>React: :5173</span>
          </div>
        </div>
      </footer>

    </div>
  );
}
