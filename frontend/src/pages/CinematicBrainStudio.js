import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Textarea } from '@/components/ui/textarea';
import {
  ArrowLeft, Camera, Aperture, Loader2, Film, Zap, Sparkles,
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem('token');
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

const GENRES = ['Action', 'Drama', 'Horror', 'Kaiju', 'Sci-Fi', 'Romance', 'Thriller', 'Comedy', 'Mystery', 'Fantasy'];
const EMOTIONS = ['fear', 'awe', 'tension', 'rage', 'neutral', 'joy', 'sadness', 'love', 'power', 'menace'];
const SCALES = ['intimate', 'personal', 'wide', 'epic', 'vast'];

const LENS_COLORS = {
  '18-24mm': 'border-rose-500/40 text-rose-300 bg-rose-500/10',
  '24-35mm': 'border-orange-500/40 text-orange-300 bg-orange-500/10',
  '35-50mm': 'border-amber-500/40 text-amber-300 bg-amber-500/10',
  '50-85mm': 'border-cyan-500/40 text-cyan-300 bg-cyan-500/10',
  '85-200mm':'border-fuchsia-500/40 text-fuchsia-300 bg-fuchsia-500/10',
};

const Chip = ({ active, children, onClick }) => (
  <button
    type="button"
    onClick={onClick}
    className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors ${
      active ? 'border-cyan-400/70 bg-cyan-500/15 text-cyan-200' : 'border-slate-800 text-gray-400 hover:border-slate-600'
    }`}
  >
    {children}
  </button>
);

export default function CinematicBrainStudio() {
  const navigate = useNavigate();
  const [info, setInfo] = useState(null);
  const [scene, setScene] = useState('');
  const [genre, setGenre] = useState('Action');
  const [emotion, setEmotion] = useState('tension');
  const [scale, setScale] = useState('personal');
  const [planning, setPlanning] = useState(false);
  const [plan, setPlan] = useState(null);

  useEffect(() => { api.get('/api/cinematic-brain/info').then(r => setInfo(r.data)).catch(() => {}); }, []);

  const generate = async () => {
    if (!scene.trim()) { toast.warning('Describe the scene first.'); return; }
    setPlanning(true);
    setPlan(null);
    try {
      const r = await api.post('/api/cinematic-brain/plan', { scene_text: scene, genre, emotion, scale });
      setPlan(r.data);
      toast.success(`Lens locked: ${r.data.recommended_lens.range}`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Planning failed');
    } finally { setPlanning(false); }
  };

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="cinematic-brain-page">
      <style>{`
        @keyframes cbFade { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
      `}</style>
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-fuchsia-600/10 blur-3xl" />

      <div className="relative z-10 max-w-7xl mx-auto px-6 py-8 space-y-6">
        <div className="flex items-center justify-between flex-wrap gap-3" style={{ animation: 'cbFade 0.4s ease both' }}>
          <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="cb-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Creator One
          </Button>
          <Badge className="bg-cyan-500/15 text-cyan-300 border border-cyan-500/40"><Aperture className="w-3 h-3 mr-1" /> Pipeline · Stage 6</Badge>
        </div>

        <div style={{ animation: 'cbFade 0.45s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-cyan-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
            Cinematic Brain
          </h1>
          <p className="text-gray-400 mt-2 max-w-3xl">Camera, lens, movement, composition — directed by intent. Describe a scene; receive a shot list locked to lens, framing, and emotional target.</p>
        </div>

        {/* Lens System */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5" data-testid="lens-system">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300 mb-3">Lens System</h2>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
            {(info?.lens_system || []).map((l) => (
              <div key={l.range} className={`rounded-xl border p-3 ${LENS_COLORS[l.range] || 'border-slate-800'}`} data-testid={`lens-${l.range}`}>
                <div className="text-base font-bold text-white">{l.range}</div>
                <div className="text-[10px] uppercase tracking-wider opacity-70 mt-1">{l.tags.join(' · ')}</div>
                <div className="text-[10px] mt-2 text-gray-400">{l.use_for.join(', ')}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Input + result */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 space-y-3">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-3">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Scene Brief</h3>
              <Textarea
                value={scene}
                onChange={(e) => setScene(e.target.value)}
                placeholder="Describe a scene — who, what, where, the beat."
                rows={6}
                className="bg-slate-900/60 border-slate-800 focus:border-cyan-500/60 text-sm resize-none"
                data-testid="cb-scene-input"
              />
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Genre</div>
                <div className="flex flex-wrap gap-1.5">
                  {GENRES.map(g => <Chip key={g} active={genre === g} onClick={() => setGenre(g)}>{g}</Chip>)}
                </div>
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Emotion</div>
                <div className="flex flex-wrap gap-1.5">
                  {EMOTIONS.map(e => <Chip key={e} active={emotion === e} onClick={() => setEmotion(e)}>{e}</Chip>)}
                </div>
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Scale</div>
                <div className="flex flex-wrap gap-1.5">
                  {SCALES.map(s => <Chip key={s} active={scale === s} onClick={() => setScale(s)}>{s}</Chip>)}
                </div>
              </div>
              <Button onClick={generate} disabled={planning || !scene.trim()} className="w-full bg-gradient-to-r from-cyan-500 to-fuchsia-600 hover:opacity-90 font-semibold" data-testid="cb-plan-btn">
                {planning ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Directing…</> : <><Camera className="w-4 h-4 mr-2" /> Direct the scene</>}
              </Button>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-4">
            {!plan && !planning && (
              <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center text-sm text-gray-500" data-testid="cb-empty-state">
                <Aperture className="w-10 h-10 text-cyan-500/40 mx-auto mb-3" />
                Brief a scene; receive lens, camera plan, and full shot list.
              </div>
            )}
            {plan && (
              <>
                <div className="rounded-2xl border border-cyan-500/30 bg-slate-900/60 backdrop-blur p-5" data-testid="cb-plan-card">
                  <div className="flex items-center justify-between flex-wrap gap-3 mb-3">
                    <div>
                      <div className="text-[10px] uppercase tracking-wider text-cyan-300">Lens</div>
                      <div className="text-2xl font-black text-white">{plan.recommended_lens.range}</div>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {plan.recommended_lens.tags.map(t => <Badge key={t} variant="outline" className="border-fuchsia-500/40 text-fuchsia-300 capitalize">{t}</Badge>)}
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3 mt-2">
                    <div className="text-xs">
                      <div className="text-gray-500 uppercase tracking-wider text-[10px] mb-1">Camera moves</div>
                      <div className="text-gray-300">{plan.camera_rules.movement.join(' · ')}</div>
                    </div>
                    <div className="text-xs">
                      <div className="text-gray-500 uppercase tracking-wider text-[10px] mb-1">Composition</div>
                      <div className="text-gray-300">{plan.composition_principle}</div>
                    </div>
                  </div>
                  <p className="text-[11px] text-gray-400 mt-3 italic">{plan.director_notes}</p>
                </div>

                <div className="space-y-2" data-testid="cb-shot-list">
                  {plan.shots.map((s, i) => (
                    <div key={s.shot_id} className="rounded-xl border border-slate-800 bg-slate-900/40 p-3 hover:border-cyan-500/40 transition-colors" data-testid={`shot-${i + 1}`} style={{ animation: 'cbFade 0.35s ease both', animationDelay: `${i * 60}ms` }}>
                      <div className="flex items-center justify-between gap-3 flex-wrap mb-1">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="text-[10px] text-gray-500 font-mono">#{i + 1}</span>
                          <span className="font-semibold text-white truncate">{s.shot_label}</span>
                        </div>
                        <div className="flex gap-1.5 flex-wrap">
                          <Badge variant="outline" className={`text-[10px] ${LENS_COLORS[s.lens_mm]}`}>{s.lens_mm}</Badge>
                          <Badge variant="outline" className="text-[10px] border-slate-700 text-gray-400 capitalize">{s.framing}</Badge>
                          <Badge variant="outline" className="text-[10px] border-fuchsia-500/40 text-fuchsia-300 capitalize">{s.movement}</Badge>
                        </div>
                      </div>
                      <p className="text-[11px] text-gray-400 italic">{s.notes}</p>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
