import { useState, useEffect, useCallback } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import {
  Activity, ArrowLeft, Server, HardDrive, Clapperboard, Film, RefreshCw, ExternalLink,
} from 'lucide-react';
import GpuRotationCard from './studio/GpuRotationCard';

const STATUS_COLORS = {
  completed: 'text-emerald-300', ok: 'text-emerald-300',
  rendering: 'text-cyan-300', queued: 'text-cyan-300',
  fallback: 'text-amber-300', mocked: 'text-amber-300',
  failed: 'text-rose-400',
};

export default function StudioStatus() {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [nodes, setNodes] = useState(null);
  const [stages, setStages] = useState([]);
  const [vault, setVault] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [runs, setRuns] = useState([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    const results = await Promise.allSettled([
      api.get('/director/nodes'),
      api.get('/storage/config'),
      api.get('/director/jobs?limit=8'),
      api.get('/orchestrator/runs?limit=6'),
    ]);
    if (results[0].status === 'fulfilled') {
      setNodes(results[0].value.data.nodes);
      setStages(results[0].value.data.pipeline || []);
    }
    if (results[1].status === 'fulfilled') setVault(results[1].value.data);
    if (results[2].status === 'fulfilled') setJobs(results[2].value.data.jobs || []);
    if (results[3].status === 'fulfilled') setRuns(results[3].value.data.runs || []);
    setRefreshing(false);
  }, [api]);

  useEffect(() => {
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, [load]);

  const liveCount = nodes ? Object.values(nodes).filter((n) => n.attached).length : 0;
  const totalNodes = nodes ? Object.keys(nodes).length : 10;

  return (
    <div className="min-h-screen bg-slate-950 text-white px-6 py-5" data-testid="status-page">
      {/* Header */}
      <div className="flex items-center gap-3 mb-6">
        <Button
          variant="ghost" size="sm" onClick={() => navigate('/creator')}
          className="text-gray-400 hover:text-white h-8 px-2" data-testid="status-back-btn"
        >
          <ArrowLeft className="w-4 h-4 mr-1" /> Studio
        </Button>
        <Activity className="w-5 h-5 text-cyan-300" />
        <div>
          <h1 className="text-sm font-bold uppercase tracking-widest">System Status</h1>
          <p className="text-[10px] text-gray-500">CreatorOne v4.0 Engine Room · auto-refreshes every 15s</p>
        </div>
        <Button
          variant="ghost" size="sm" onClick={load}
          className="ml-auto text-gray-400 hover:text-white h-8 px-2" data-testid="status-refresh-btn"
        >
          <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
        </Button>
      </div>

      {/* Summary strip */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <SummaryCard icon={Server} label="Subsystem Nodes" value={`${liveCount}/${totalNodes} live`} accent={liveCount > 0 ? 'text-emerald-300' : 'text-amber-300'} testid="summary-nodes" />
        <SummaryCard icon={HardDrive} label="Asset Vault" value={vault?.configured ? 'Connected' : 'Not connected'} accent={vault?.configured ? 'text-emerald-300' : 'text-gray-500'} testid="summary-vault" />
        <SummaryCard icon={Clapperboard} label="Director Renders" value={`${jobs.length} recent`} accent="text-cyan-300" testid="summary-jobs" />
        <SummaryCard icon={Film} label="Auto-Pilot Reels" value={`${runs.length} recent`} accent="text-violet-300" testid="summary-runs" />
      </div>

      {/* GPU Rotation orchestrator */}
      <div className="mb-4">
        <GpuRotationCard api={api} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Node board */}
        <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/40 p-4" data-testid="status-node-board">
          <h2 className="text-[10px] uppercase tracking-widest text-gray-400 mb-3">Pipeline Subsystems</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {stages.map((stage) => {
              const node = nodes?.[stage.id];
              if (!node) return null;
              return (
                <div key={stage.id} className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2" data-testid={`status-node-${stage.id}`}>
                  <span className={`w-2 h-2 rounded-full shrink-0 ${node.attached ? 'bg-emerald-400' : 'bg-slate-600'}`} />
                  <div className="min-w-0">
                    <p className="text-[11px] font-semibold truncate">{stage.name}</p>
                    <p className="text-[9px] text-gray-500 truncate">{node.projects.map((p) => p.name).join(' · ')}</p>
                  </div>
                  <span className={`ml-auto text-[9px] uppercase tracking-wider shrink-0 ${node.attached ? 'text-emerald-300' : 'text-gray-600'}`}>
                    {node.attached ? 'Live' : 'Sim'}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Vault */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-4" data-testid="status-vault">
          <h2 className="text-[10px] uppercase tracking-widest text-gray-400 mb-3">Asset Vault</h2>
          <div className="flex items-center gap-2 mb-2">
            <span className={`w-2 h-2 rounded-full ${vault?.configured ? 'bg-emerald-400' : 'bg-slate-600'}`} />
            <span className="text-xs font-semibold">{vault?.configured ? 'Nextcloud connected' : 'Not connected'}</span>
          </div>
          {vault?.configured ? (
            <p className="text-[10px] text-gray-500 font-mono break-all">{vault.url}</p>
          ) : (
            <p className="text-[10px] text-gray-500">
              Renders, storyboards and enhancements will archive automatically once a Nextcloud vault is attached in Studio → Nodes.
            </p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-4">
        {/* Recent renders */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-4" data-testid="status-jobs">
          <h2 className="text-[10px] uppercase tracking-widest text-gray-400 mb-3">Recent Director Renders</h2>
          {jobs.length === 0 ? (
            <p className="text-[11px] text-gray-600">No renders yet.</p>
          ) : (
            <div className="space-y-1.5">
              {jobs.map((j) => (
                <div key={j.job_id} className="flex items-center gap-2 text-[10px] rounded-md bg-slate-950/60 px-2.5 py-1.5" data-testid={`status-job-${j.job_id}`}>
                  <span className="font-mono text-gray-500">{j.job_id.slice(0, 8)}</span>
                  <span className={`uppercase tracking-wider ${STATUS_COLORS[j.status] || 'text-gray-400'}`}>{j.status}</span>
                  {j.engine_mode && <span className="text-gray-600">{j.engine_mode}</span>}
                  <span className="ml-auto text-gray-600 truncate max-w-[160px]">{(j.prompt || j.composed_prompt || '').slice(0, 40)}</span>
                  {j.video_url && (
                    <a href={`${process.env.REACT_APP_BACKEND_URL}${j.video_url}`} target="_blank" rel="noreferrer" className="text-cyan-300 hover:text-cyan-200 shrink-0">
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent reels */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-4" data-testid="status-runs">
          <h2 className="text-[10px] uppercase tracking-widest text-gray-400 mb-3">Recent Auto-Pilot Reels</h2>
          {runs.length === 0 ? (
            <p className="text-[11px] text-gray-600">No reels yet.</p>
          ) : (
            <div className="space-y-1.5">
              {runs.map((r) => (
                <div key={r.run_id} className="flex items-center gap-2 text-[10px] rounded-md bg-slate-950/60 px-2.5 py-1.5" data-testid={`status-run-${r.run_id}`}>
                  <span className="font-semibold truncate max-w-[180px]">{r.title}</span>
                  <span className={`uppercase tracking-wider ${r.render_pending ? 'text-cyan-300' : r.final_video_url ? 'text-emerald-300' : 'text-amber-300'}`}>
                    {r.render_pending ? 'rendering' : r.final_video_url ? 'ready' : 'manifest'}
                  </span>
                  <span className="ml-auto text-gray-600">{r.stage_count} stages</span>
                  {r.final_video_url && (
                    <a href={`${process.env.REACT_APP_BACKEND_URL}${r.final_video_url}`} target="_blank" rel="noreferrer" className="text-cyan-300 hover:text-cyan-200 shrink-0">
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function SummaryCard({ icon: Icon, label, value, accent, testid }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/40 px-4 py-3 flex items-center gap-3" data-testid={testid}>
      <Icon className="w-4 h-4 text-gray-500" />
      <div>
        <p className="text-[9px] uppercase tracking-widest text-gray-500">{label}</p>
        <p className={`text-xs font-bold ${accent}`}>{value}</p>
      </div>
    </div>
  );
}
