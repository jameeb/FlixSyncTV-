import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  ArrowLeft, Image as ImageIcon, Loader2, Camera, Layers,
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem('token');
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

const STYLES = [
  'cinematic, photoreal, film grain',
  'anime, cell-shaded, 2.5D',
  'ink wash, monochrome',
  'noir, low key lighting',
  'kaiju concept art',
];

const RESOLUTIONS = ['1920x1080', '2560x1440', '3840x2160', '2560x1080', '3440x1440', '5120x2160'];

export default function PictureBoardusStudio() {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [scene, setScene] = useState('');
  const [style, setStyle] = useState(STYLES[0]);
  const [resolution, setResolution] = useState('3840x2160');
  const [busy, setBusy] = useState(false);
  const [board, setBoard] = useState(null);

  useEffect(() => { api.get('/api/storyboard/info').catch(() => {}); }, []);

  const generate = async () => {
    if (!scene.trim() || !title.trim()) { toast.warning('Add a title and scene first.'); return; }
    setBusy(true);
    setBoard(null);
    try {
      const r = await api.post('/api/storyboard/breakdown', { scene_title: title, scene_text: scene, art_style: style, resolution });
      setBoard(r.data);
      toast.success(`${r.data.frame_count} storyboard frames generated`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Storyboard failed');
    } finally { setBusy(false); }
  };

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="pictureboardus-page">
      <style>{`@keyframes pbFade { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }`}</style>
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-amber-500/10 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-fuchsia-600/10 blur-3xl" />

      <div className="relative z-10 max-w-7xl mx-auto px-6 py-8 space-y-6">
        <div className="flex items-center justify-between flex-wrap gap-3" style={{ animation: 'pbFade 0.4s ease both' }}>
          <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="pb-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Creator One
          </Button>
          <Badge className="bg-amber-500/15 text-amber-300 border border-amber-500/40"><ImageIcon className="w-3 h-3 mr-1" /> Pipeline · Stage 7</Badge>
        </div>

        <div style={{ animation: 'pbFade 0.45s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-amber-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
            PictureBoardus
          </h1>
          <p className="text-gray-400 mt-2 max-w-3xl">Scene → shot breakdown → camera selection → prompt → frame. The storyboard for every beat.</p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-3">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-3">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Scene</h3>
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Scene title (e.g., Final Battle)"
                className="bg-slate-900/60 border-slate-800 focus:border-amber-500/60 text-sm"
                data-testid="pb-title-input"
              />
              <Textarea
                value={scene}
                onChange={(e) => setScene(e.target.value)}
                placeholder="What happens in this scene?"
                rows={6}
                className="bg-slate-900/60 border-slate-800 focus:border-amber-500/60 text-sm resize-none"
                data-testid="pb-scene-input"
              />
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Art Style</div>
                <div className="space-y-1">
                  {STYLES.map((s) => (
                    <button key={s} type="button" onClick={() => setStyle(s)} className={`w-full text-left text-xs px-2 py-1.5 rounded-md border transition-colors ${style === s ? 'border-amber-400/70 bg-amber-500/15 text-amber-200' : 'border-slate-800 text-gray-400 hover:border-slate-700'}`} data-testid={`pb-style-${s.split(',')[0].replace(/\s+/g, '-')}`}>
                      {s}
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-2">
                <div className="text-[10px] uppercase tracking-wider text-gray-500">Resolution</div>
                <div className="grid grid-cols-3 gap-1">
                  {RESOLUTIONS.map((r) => (
                    <button key={r} type="button" onClick={() => setResolution(r)} className={`text-[10px] py-1.5 rounded-md border transition-colors ${resolution === r ? 'border-amber-400/70 bg-amber-500/15 text-amber-200' : 'border-slate-800 text-gray-400 hover:border-slate-700'}`} data-testid={`pb-res-${r}`}>
                      {r}
                    </button>
                  ))}
                </div>
              </div>
              <Button onClick={generate} disabled={busy || !scene.trim() || !title.trim()} className="w-full bg-gradient-to-r from-amber-500 to-fuchsia-600 hover:opacity-90 font-semibold" data-testid="pb-generate-btn">
                {busy ? <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Boarding…</> : <><Layers className="w-4 h-4 mr-2" /> Generate Storyboard</>}
              </Button>
              <p className="text-[10px] text-gray-500 leading-relaxed">Preview engine. Frames are placeholder thumbnails — PictureMe wiring activates on deploy.</p>
            </div>
          </div>

          <div className="lg:col-span-8">
            {!board && !busy && (
              <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center text-sm text-gray-500" data-testid="pb-empty-state">
                <ImageIcon className="w-10 h-10 text-amber-500/40 mx-auto mb-3" />
                Brief a scene; receive a 4-frame storyboard locked to lens and movement.
              </div>
            )}
            {board && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4" data-testid="pb-board">
                {board.frames.map((f, i) => (
                  <div key={f.shot_id} className="rounded-2xl border border-slate-800 bg-slate-900/40 overflow-hidden hover:border-amber-500/40 transition-colors" style={{ animation: 'pbFade 0.4s ease both', animationDelay: `${i * 80}ms` }} data-testid={`pb-frame-${i}`}>
                    <div className="relative aspect-video bg-black overflow-hidden">
                      <img src={f.image_url} alt={f.shot_label} className="w-full h-full object-cover opacity-90" />
                      <div className="absolute top-2 left-2 px-2 py-1 rounded bg-black/70 text-[10px] text-amber-200 font-bold">#{i + 1} · {f.shot_label}</div>
                      <div className="absolute bottom-2 right-2 px-2 py-1 rounded bg-black/70 text-[10px] text-gray-300">{f.resolution}</div>
                    </div>
                    <div className="p-3 space-y-2">
                      <div className="flex flex-wrap gap-1.5">
                        <Badge variant="outline" className="text-[10px] border-cyan-500/40 text-cyan-300">{f.lens_mm}</Badge>
                        <Badge variant="outline" className="text-[10px] border-fuchsia-500/40 text-fuchsia-300 capitalize">{f.framing}</Badge>
                        <Badge variant="outline" className="text-[10px] border-amber-500/40 text-amber-300 capitalize">{f.movement}</Badge>
                        <Badge variant="outline" className="text-[10px] border-slate-700 text-gray-400 capitalize">{f.emotion}</Badge>
                      </div>
                      <p className="text-[10px] text-gray-500 font-mono line-clamp-2">{f.prompt}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
