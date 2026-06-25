import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { ArrowLeft, Zap, Loader2, Maximize2 } from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem('token');
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

const QUALITIES = [
  { v: 'balanced',  label: 'Balanced',  desc: 'Fast, even results' },
  { v: 'detail',    label: 'Detail',    desc: 'Sharper micro-detail' },
  { v: 'cinematic', label: 'Cinematic', desc: 'Color grade + grain' },
];

const TIER_COLOR = {
  standard: 'border-emerald-500/40 text-emerald-300 bg-emerald-500/10',
  high: 'border-amber-500/40 text-amber-300 bg-amber-500/10',
  ultra: 'border-fuchsia-500/40 text-fuchsia-300 bg-fuchsia-500/10',
};

export default function EnhancementStudio() {
  const navigate = useNavigate();
  const [info, setInfo] = useState(null);
  const [source, setSource] = useState('');
  const [aspect, setAspect] = useState('16:9');
  const [target, setTarget] = useState('4K');
  const [quality, setQuality] = useState('cinematic');
  const [sharpness, setSharpness] = useState(0.6);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => { api.get('/api/enhance/info').then(r => setInfo(r.data)).catch(() => {}); }, []);

  const enhance = async () => {
    if (!source.trim()) { toast.warning('Provide a source URL.'); return; }
    setBusy(true);
    setResult(null);
    try {
      const r = await api.post('/api/enhance/process', { source_url: source, target_label: target, aspect, quality, sharpness });
      setResult(r.data);
      toast.success(`Enhanced to ${r.data.output_resolution}`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Enhancement failed');
    } finally { setBusy(false); }
  };

  const resolutions = info?.resolutions?.[aspect] || [];

  // Reset target when aspect changes if not present
  useEffect(() => {
    if (resolutions.length && !resolutions.some(r => r.label === target)) {
      setTarget(resolutions[resolutions.length - 1].label);
    }
  }, [aspect, resolutions, target]);

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="enhancement-page">
      <style>{`@keyframes enFade { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }`}</style>
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-emerald-500/10 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" />

      <div className="relative z-10 max-w-6xl mx-auto px-6 py-8 space-y-6">
        <div className="flex items-center justify-between flex-wrap gap-3" style={{ animation: 'enFade 0.4s ease both' }}>
          <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="en-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Creator One
          </Button>
          <Badge className="bg-emerald-500/15 text-emerald-300 border border-emerald-500/40"><Zap className="w-3 h-3 mr-1" /> Pipeline · Stage 10</Badge>
        </div>

        <div style={{ animation: 'enFade 0.45s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-emerald-300 via-white to-cyan-300 bg-clip-text text-transparent">
            Enhancement System
          </h1>
          <p className="text-gray-400 mt-2 max-w-3xl">Upscale to cinema. 16:9 and 21:9 ladders from 1080p up to 5K Cinema. Minimum output 1080p+.</p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-4" data-testid="en-input-card">
              <Input
                value={source}
                onChange={(e) => setSource(e.target.value)}
                placeholder="Source URL (image or video)"
                className="bg-slate-900/60 border-slate-800 focus:border-emerald-500/60 text-sm"
                data-testid="en-source-input"
              />
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Aspect</div>
                <div className="grid grid-cols-2 gap-2">
                  {['16:9', '21:9'].map(a => (
                    <button key={a} type="button" onClick={() => setAspect(a)} className={`py-2 text-sm rounded-md border transition-colors ${aspect === a ? 'border-emerald-400/70 bg-emerald-500/15 text-emerald-200' : 'border-slate-800 text-gray-400 hover:border-slate-700'}`} data-testid={`en-aspect-${a.replace(':', 'x')}`}>
                      {a}
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Target Resolution</div>
                <div className="grid grid-cols-1 gap-1.5">
                  {resolutions.map(r => (
                    <button key={r.label} type="button" onClick={() => setTarget(r.label)} className={`text-left text-xs px-3 py-2 rounded-md border transition-colors ${target === r.label ? `${TIER_COLOR[r.tier]} border-2` : 'border-slate-800 text-gray-400 hover:border-slate-700'}`} data-testid={`en-target-${r.label.replace(/\s+/g, '-')}`}>
                      <span className="font-semibold">{r.label}</span> · <span className="opacity-70">{r.w}×{r.h}</span>
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Quality</div>
                <div className="grid grid-cols-3 gap-1.5">
                  {QUALITIES.map(q => (
                    <button key={q.v} type="button" onClick={() => setQuality(q.v)} className={`text-xs py-2 rounded-md border transition-colors ${quality === q.v ? 'border-cyan-400/70 bg-cyan-500/15 text-cyan-200' : 'border-slate-800 text-gray-400 hover:border-slate-700'}`} data-testid={`en-quality-${q.v}`}>
                      <div className="font-semibold">{q.label}</div>
                      <div className="text-[9px] opacity-70">{q.desc}</div>
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Sharpness: {sharpness.toFixed(2)}</div>
                <input type="range" min="0" max="1" step="0.05" value={sharpness} onChange={(e) => setSharpness(parseFloat(e.target.value))} className="w-full accent-emerald-400" data-testid="en-sharpness" />
              </div>
              <Button onClick={enhance} disabled={busy || !source.trim()} className="w-full bg-gradient-to-r from-emerald-500 to-cyan-600 hover:opacity-90 font-semibold" data-testid="en-enhance-btn">
                {busy ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Enhancing…</> : <><Maximize2 className="w-4 h-4 mr-2" /> Enhance</>}
              </Button>
            </div>
          </div>

          <div className="lg:col-span-7">
            {!result && !busy && (
              <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center text-sm text-gray-500" data-testid="en-empty-state">
                <Zap className="w-10 h-10 text-emerald-500/40 mx-auto mb-3" />
                Choose your output ladder and run the enhancement.
              </div>
            )}
            {result && (
              <div className="rounded-2xl border border-emerald-500/30 bg-slate-900/60 backdrop-blur p-5 space-y-4" data-testid="en-result-card">
                <div className="flex items-center justify-between flex-wrap gap-3">
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-emerald-300">Output</div>
                    <div className="text-2xl font-black text-white">{result.output_resolution}</div>
                    <div className="text-xs text-gray-400">{result.target_label} · {result.aspect}</div>
                  </div>
                  <Badge variant="outline" className="border-cyan-500/40 text-cyan-300">{result.quality}</Badge>
                </div>
                <div className="text-xs text-gray-400 font-mono break-all bg-black/30 p-2 rounded">{result.output_url}</div>
                <div className="text-xs text-gray-500">~{result.estimated_seconds}s render estimate</div>
                {result.notes?.length > 0 && (
                  <ul className="space-y-1 text-[11px] text-gray-400">
                    {result.notes.map((n, i) => <li key={i}>· {n}</li>)}
                  </ul>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
