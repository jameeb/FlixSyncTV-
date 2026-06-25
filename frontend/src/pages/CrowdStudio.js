import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { ArrowLeft, Users, Loader2, Boxes } from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem('token');
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

const SCALE_LABELS = {
  small:   { color: 'border-emerald-500/40 text-emerald-300 bg-emerald-500/10', desc: '10–50 units' },
  medium:  { color: 'border-amber-500/40 text-amber-300 bg-amber-500/10',       desc: '50–200 units' },
  large:   { color: 'border-orange-500/40 text-orange-300 bg-orange-500/10',    desc: '200–1k units' },
  massive: { color: 'border-rose-500/40 text-rose-300 bg-rose-500/10',          desc: '1k–10k units' },
};

const TYPE_ICONS = {
  CROWD001: '🏙', CROWD002: '🪖', CROWD003: '🔥', CROWD004: '⚔', CROWD005: '🛸',
};

export default function CrowdStudio() {
  const navigate = useNavigate();
  const [types, setTypes] = useState([]);
  const [crowdId, setCrowdId] = useState('CROWD001');
  const [scale, setScale] = useState('medium');
  const [environment, setEnvironment] = useState('city street');
  const [behavior, setBehavior] = useState('neutral');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => { api.get('/api/crowd/info').then(r => setTypes(r.data.types || [])).catch(() => {}); }, []);

  const configure = async () => {
    setBusy(true);
    setResult(null);
    try {
      const r = await api.post('/api/crowd/configure', { crowd_id: crowdId, scale, environment, behavior });
      setResult(r.data);
      toast.success(`${r.data.name} · ${r.data.estimated_count} units`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Crowd configure failed');
    } finally { setBusy(false); }
  };

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="crowd-page">
      <style>{`@keyframes crFade { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }`}</style>
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-orange-500/10 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-fuchsia-600/10 blur-3xl" />

      <div className="relative z-10 max-w-6xl mx-auto px-6 py-8 space-y-6">
        <div className="flex items-center justify-between flex-wrap gap-3" style={{ animation: 'crFade 0.4s ease both' }}>
          <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="cr-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Creator One
          </Button>
          <Badge className="bg-orange-500/15 text-orange-300 border border-orange-500/40"><Users className="w-3 h-3 mr-1" /> Pipeline · Crowd</Badge>
        </div>

        <div style={{ animation: 'crFade 0.45s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-orange-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
            Crowd System
          </h1>
          <p className="text-gray-400 mt-2 max-w-3xl">Civilians, military, riots, fantasy, sci-fi — scaled small to massive. Group-based generation with deterministic placement.</p>
        </div>

        {/* Type picker */}
        <section className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3" data-testid="crowd-types">
          {types.map(t => (
            <button
              key={t.id}
              type="button"
              onClick={() => setCrowdId(t.id)}
              className={`group rounded-2xl border bg-slate-900/40 backdrop-blur p-4 text-left transition-all ${crowdId === t.id ? 'border-orange-400/70 shadow-[0_0_30px_-10px_rgba(249,115,22,0.55)] scale-[1.02]' : 'border-slate-800 hover:border-slate-600'}`}
              data-testid={`crowd-type-${t.id}`}
            >
              <div className="text-3xl mb-2">{TYPE_ICONS[t.id] || '👥'}</div>
              <div className="text-[10px] uppercase tracking-wider text-gray-500">{t.id}</div>
              <div className="font-bold text-white">{t.name}</div>
              <div className="text-[10px] text-gray-400 mt-1">{t.wardrobe}</div>
              <div className="flex flex-wrap gap-1 mt-2">
                {t.tags.slice(0, 2).map(tag => (
                  <Badge key={tag} variant="outline" className="text-[9px] border-slate-700 text-gray-400">{tag}</Badge>
                ))}
              </div>
            </button>
          ))}
        </section>

        {/* Configure + result */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-4">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Configure</h3>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Scale</div>
                <div className="grid grid-cols-2 gap-1.5">
                  {Object.keys(SCALE_LABELS).map(s => (
                    <button key={s} type="button" onClick={() => setScale(s)} className={`text-xs py-2 rounded-md border transition-colors capitalize ${scale === s ? `${SCALE_LABELS[s].color} border-2` : 'border-slate-800 text-gray-400 hover:border-slate-700'}`} data-testid={`crowd-scale-${s}`}>
                      <div className="font-semibold">{s}</div>
                      <div className="text-[9px] opacity-70">{SCALE_LABELS[s].desc}</div>
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Environment</div>
                <Input value={environment} onChange={(e) => setEnvironment(e.target.value)} className="bg-slate-900/60 border-slate-800 focus:border-orange-500/60 text-sm" data-testid="crowd-environment-input" />
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Behavior</div>
                <Input value={behavior} onChange={(e) => setBehavior(e.target.value)} className="bg-slate-900/60 border-slate-800 focus:border-orange-500/60 text-sm" data-testid="crowd-behavior-input" />
              </div>
              <Button onClick={configure} disabled={busy} className="w-full bg-gradient-to-r from-orange-500 to-fuchsia-600 hover:opacity-90 font-semibold" data-testid="crowd-configure-btn">
                {busy ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Configuring…</> : <><Boxes className="w-4 h-4 mr-2" /> Configure Crowd</>}
              </Button>
            </div>
          </div>

          <div className="lg:col-span-7">
            {!result && !busy && (
              <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center text-sm text-gray-500" data-testid="crowd-empty-state">
                <Users className="w-10 h-10 text-orange-500/40 mx-auto mb-3" />
                Pick a crowd type and scale to receive a placement plan.
              </div>
            )}
            {result && (
              <div className="rounded-2xl border border-orange-500/30 bg-slate-900/60 backdrop-blur p-5 space-y-4" data-testid="crowd-result-card">
                <div className="flex items-center justify-between flex-wrap gap-3">
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-orange-300">Configuration</div>
                    <div className="text-2xl font-black text-white">{result.name}</div>
                    <div className="text-xs text-gray-400">{result.crowd_id} · {result.scale}</div>
                  </div>
                  <div className="text-right">
                    <div className="text-2xl font-black text-white">{result.estimated_count}</div>
                    <div className="text-[10px] uppercase tracking-wider text-gray-500">units</div>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs">
                  <div><div className="text-gray-500 text-[10px] uppercase">Render</div><div className="text-cyan-300 font-mono">~{result.render_cost_minutes}m</div></div>
                  <div><div className="text-gray-500 text-[10px] uppercase">VRAM</div><div className="text-fuchsia-300 font-mono">{result.vram_gb}GB</div></div>
                  <div><div className="text-gray-500 text-[10px] uppercase">Wardrobe</div><div className="text-gray-300 truncate">{result.wardrobe}</div></div>
                </div>
                <div>
                  <div className="text-[10px] uppercase text-gray-500 mb-2">Placement density (rows × cols)</div>
                  <div className="grid grid-cols-6 gap-1.5">
                    {result.placement_grid.flat().map((d, i) => (
                      <div key={i} className="aspect-square rounded flex items-center justify-center text-[10px] font-mono text-white" style={{ background: `rgba(249, 115, 22, ${Math.min(0.85, d / 15)})` }}>
                        {d}
                      </div>
                    ))}
                  </div>
                </div>
                {result.notes?.length > 0 && (
                  <ul className="space-y-1 text-[11px] text-gray-400">{result.notes.map((n, i) => <li key={i}>· {n}</li>)}</ul>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
