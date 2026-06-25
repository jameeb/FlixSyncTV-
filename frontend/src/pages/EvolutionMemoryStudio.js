import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { ArrowLeft, Activity, TrendingUp, TrendingDown, Users, RefreshCw } from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem('token');
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

const MetricCard = ({ label, value, accent }) => (
  <div className="rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur p-4">
    <div className={`text-[10px] uppercase tracking-wider text-${accent}-300`}>{label}</div>
    <div className="text-3xl font-black text-white mt-1">{value}</div>
  </div>
);

export default function EvolutionMemoryStudio() {
  const navigate = useNavigate();
  const [info, setInfo] = useState(null);
  const [insights, setInsights] = useState(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [i, ins] = await Promise.all([
        api.get('/api/evolution/info'),
        api.get('/api/evolution/insights'),
      ]);
      setInfo(i.data);
      setInsights(ins.data);
    } catch (e) {
      toast.error('Could not load insights');
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const seedDemo = async () => {
    // Quick demo seed for the empty state — records two completions.
    try {
      await api.post('/api/evolution/record', {
        project_id: 'DEMO-001',
        project_title: 'The Bamboo Pact',
        actor_scores: [
          { actor_id: 'ACTOR004', name: 'Hana Tsubaki', score: 0.86 },
          { actor_id: 'ACTOR003', name: 'Renji Akaboshi', score: 0.79 },
        ],
        chemistry: [{ actor_ids: ['ACTOR003', 'ACTOR004'], chemistry: 0.88 }],
        camera_success: 0.82,
        audience_response: 0.76,
      });
      await api.post('/api/evolution/record', {
        project_id: 'DEMO-002',
        project_title: 'Iron Crown',
        actor_scores: [
          { actor_id: 'ACTOR002', name: 'Mira Solis', score: 0.91 },
          { actor_id: 'ACTOR004', name: 'Hana Tsubaki', score: 0.90 },
        ],
        chemistry: [{ actor_ids: ['ACTOR002', 'ACTOR004'], chemistry: 0.92 }],
        camera_success: 0.88,
        audience_response: 0.84,
      });
      toast.success('Demo data seeded.');
      await load();
    } catch (e) {
      toast.error('Seed failed');
    }
  };

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="evolution-page">
      <style>{`@keyframes evFade { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }`}</style>
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-violet-500/10 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" />

      <div className="relative z-10 max-w-6xl mx-auto px-6 py-8 space-y-6">
        <div className="flex items-center justify-between flex-wrap gap-3" style={{ animation: 'evFade 0.4s ease both' }}>
          <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="ev-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Creator One
          </Button>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={load} data-testid="ev-refresh-btn">
              <RefreshCw className={`w-4 h-4 mr-1 ${loading ? 'animate-spin' : ''}`} /> Refresh
            </Button>
            <Badge className="bg-violet-500/15 text-violet-300 border border-violet-500/40"><Activity className="w-3 h-3 mr-1" /> Improvement loop</Badge>
          </div>
        </div>

        <div style={{ animation: 'evFade 0.45s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-violet-300 via-white to-cyan-300 bg-clip-text text-transparent">
            Evolution Memory
          </h1>
          <p className="text-gray-400 mt-2 max-w-3xl">Every project teaches the next. Actor performance, chemistry, camera success, audience response — tracked to bias future productions.</p>
        </div>

        {/* Top-line metrics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3" data-testid="ev-metrics">
          <MetricCard label="Projects" value={insights?.record_count ?? 0} accent="violet" />
          <MetricCard label="Camera success" value={insights ? `${Math.round((insights.avg_camera_success || 0) * 100)}%` : '—'} accent="cyan" />
          <MetricCard label="Audience" value={insights ? `${Math.round((insights.avg_audience_response || 0) * 100)}%` : '—'} accent="fuchsia" />
          <MetricCard label="Top actors" value={insights?.top_actors?.length ?? 0} accent="amber" />
        </div>

        {insights?.record_count === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center" data-testid="ev-empty-state">
            <Activity className="w-10 h-10 text-violet-500/40 mx-auto mb-3" />
            <h3 className="text-lg font-semibold text-white mb-1">The memory is empty</h3>
            <p className="text-sm text-gray-400 mb-4 max-w-md mx-auto">{insights?.recommendation}</p>
            <Button onClick={seedDemo} className="bg-gradient-to-r from-violet-500 to-cyan-500 hover:opacity-90" data-testid="ev-seed-btn">
              Seed demo data
            </Button>
          </div>
        ) : (
          <>
            {/* Recommendation */}
            <div className="rounded-2xl border border-violet-500/30 bg-slate-900/60 backdrop-blur p-5" data-testid="ev-recommendation">
              <div className="text-[10px] uppercase tracking-wider text-violet-300">Director recommendation</div>
              <p className="text-base text-white mt-1">{insights?.recommendation}</p>
            </div>

            {/* Top actors */}
            <section className="space-y-3" data-testid="ev-actors">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300 flex items-center gap-2">
                <Users className="w-4 h-4 text-cyan-300" /> Top actors by avg score
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {insights?.top_actors?.slice(0, 8).map((a, i) => (
                  <div key={a.actor_id} className="rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur p-4" data-testid={`ev-actor-${a.actor_id}`} style={{ animation: 'evFade 0.4s ease both', animationDelay: `${i * 50}ms` }}>
                    <div className="flex items-center justify-between mb-2">
                      <div>
                        <div className="font-bold text-white">{a.name || a.actor_id}</div>
                        <div className="text-[10px] text-gray-500">{a.role_count} role{a.role_count === 1 ? '' : 's'} · best {Math.round(a.best_score * 100)}%</div>
                      </div>
                      <div className="text-right">
                        <div className="text-2xl font-black text-cyan-300">{Math.round(a.avg_score * 100)}</div>
                        <div className="text-[9px] uppercase tracking-wider text-gray-500">avg</div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 text-[11px]">
                      {a.evolution_delta > 0 ? (
                        <span className="flex items-center gap-1 text-emerald-300"><TrendingUp className="w-3 h-3" /> +{(a.evolution_delta * 100).toFixed(1)}%</span>
                      ) : a.evolution_delta < 0 ? (
                        <span className="flex items-center gap-1 text-rose-300"><TrendingDown className="w-3 h-3" /> {(a.evolution_delta * 100).toFixed(1)}%</span>
                      ) : (
                        <span className="text-gray-500">flat</span>
                      )}
                      <span className="text-gray-500">since first appearance</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Chemistry */}
            {insights?.top_chemistry_pairs?.length > 0 && (
              <section className="space-y-3" data-testid="ev-chemistry">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Top chemistry pairs</h2>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {insights.top_chemistry_pairs.map((p, i) => (
                    <div key={i} className="rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur p-4 flex items-center justify-between" data-testid={`ev-pair-${i}`}>
                      <div className="text-sm text-gray-300 font-mono truncate">{p.actor_ids.join(' × ')}</div>
                      <div className="flex items-center gap-2">
                        <Badge variant="outline" className="border-slate-700 text-gray-400 text-[10px]">{p.samples} sample{p.samples === 1 ? '' : 's'}</Badge>
                        <div className="text-xl font-black text-fuchsia-300">{Math.round(p.avg_chemistry * 100)}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </div>
    </div>
  );
}
