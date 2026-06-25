import React, { useState, useEffect, useRef, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  ArrowLeft, Clapperboard, ImageIcon, Video, Music, Plus, X, Sparkles,
  Camera, Lightbulb, MapPin, Wand2, Film, Loader2, Play,
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem('token');
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

const KIND_META = {
  image: { Icon: ImageIcon, label: 'Image', accent: 'cyan', accept: 'image/png,image/jpeg,image/webp' },
  video: { Icon: Video, label: 'Video', accent: 'fuchsia', accept: 'video/mp4,video/quicktime,video/webm' },
  audio: { Icon: Music, label: 'Audio', accent: 'amber', accept: 'audio/mpeg,audio/wav,audio/mp4,audio/aac,audio/ogg' },
};

const ASPECT_RATIOS = [
  { v: '16:9', label: '16:9 · Cinema' },
  { v: '21:9', label: '21:9 · Ultra' },
  { v: '9:16', label: '9:16 · Vertical' },
  { v: '1:1', label: '1:1 · Square' },
  { v: 'auto', label: 'Auto' },
];

const PROMPT_FIELDS = [
  { key: 'subject', label: 'Subject', Icon: Sparkles, ph: 'A lone astronaut in a copper suit' },
  { key: 'action', label: 'Precise Action', Icon: Wand2, ph: 'plants a flag and turns slowly toward the horizon' },
  { key: 'environment', label: 'Environment / Scene', Icon: MapPin, ph: 'on a red dune crater under twin moons' },
  { key: 'lighting', label: 'Lighting & Tone', Icon: Lightbulb, ph: 'low-key rim light, deep ambient orange, soft volumetric haze' },
  { key: 'camera_movement', label: 'Camera Movement', Icon: Camera, ph: 'slow crane up, ending on a wide static frame' },
  { key: 'style_quality', label: 'Style / Quality', Icon: Film, ph: '35mm anamorphic, photoreal, shallow depth of field, 4K' },
];

const ACCENT_RING = {
  cyan: 'border-cyan-500/40 hover:border-cyan-400/70 hover:shadow-[0_0_30px_-10px_rgba(34,211,238,0.45)]',
  fuchsia: 'border-fuchsia-500/40 hover:border-fuchsia-400/70 hover:shadow-[0_0_30px_-10px_rgba(217,70,239,0.45)]',
  amber: 'border-amber-500/40 hover:border-amber-400/70 hover:shadow-[0_0_30px_-10px_rgba(245,158,11,0.45)]',
};

const ReferenceSlot = ({ kind, max, items, onAdd, onRemove, onInsert }) => {
  const { Icon, label, accent, accept } = KIND_META[kind];
  const inputRef = useRef(null);
  return (
    <div className="space-y-3" data-testid={`ref-section-${kind}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-gray-300">
          <Icon className={`w-4 h-4 text-${accent}-300`} /> {label} References
          <Badge variant="outline" className="ml-1 text-[10px] border-slate-700 text-gray-400">
            {items.length}/{max}
          </Badge>
        </div>
        <Button
          size="sm"
          variant="outline"
          disabled={items.length >= max}
          onClick={() => inputRef.current?.click()}
          className={`bg-slate-900/60 ${ACCENT_RING[accent]}`}
          data-testid={`add-${kind}-btn`}
        >
          <Plus className="w-3 h-3 mr-1" /> Upload
        </Button>
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onAdd(f);
            e.target.value = '';
          }}
          data-testid={`${kind}-file-input`}
        />
      </div>
      {items.length === 0 ? (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          className={`w-full rounded-xl border border-dashed bg-slate-900/30 backdrop-blur p-6 text-center text-xs text-gray-500 transition-colors ${ACCENT_RING[accent]}`}
          data-testid={`empty-${kind}-dropzone`}
        >
          Drop a {label.toLowerCase()} here · used to lock {kind === 'image' ? 'identity, wardrobe, or style' : kind === 'video' ? 'motion & camera path' : 'pacing & rhythm'}
        </button>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
          {items.map((it) => (
            <div
              key={it.file_id}
              className={`group relative rounded-lg border bg-slate-900/60 backdrop-blur p-2 ${ACCENT_RING[accent]}`}
              data-testid={`ref-item-${it.file_id}`}
            >
              <button
                type="button"
                onClick={() => onRemove(it.file_id)}
                className="absolute top-1 right-1 z-10 bg-black/70 rounded-full p-1 opacity-0 group-hover:opacity-100 transition-opacity"
                data-testid={`remove-ref-${it.file_id}`}
              >
                <X className="w-3 h-3 text-white" />
              </button>
              <div className={`flex items-center gap-2 mb-2 text-${accent}-300`}>
                <Icon className="w-3.5 h-3.5" />
                <span className="text-[10px] font-bold tracking-wider">{it.ref_tag}</span>
              </div>
              <p className="text-[10px] text-gray-500 truncate">{it.label}</p>
              <Button
                size="sm"
                variant="ghost"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => onInsert(it.ref_tag)}
                className="w-full mt-1 h-6 text-[10px] text-cyan-300 hover:text-cyan-200"
                data-testid={`insert-ref-${it.file_id}`}
              >
                Insert
              </Button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

const PromptField = ({ field, value, onChange, onAppendTag }) => {
  const { Icon } = field;
  const ref = useRef(null);
  // expose append for the parent (used when "Insert" is clicked while focused here)
  useEffect(() => {
    onAppendTag.current[field.key] = (tag) => {
      const v = (value || '').trim();
      onChange(field.key, v ? `${v} ${tag}` : tag);
    };
  });
  return (
    <div className="space-y-1" data-testid={`prompt-field-${field.key}`}>
      <label className="flex items-center gap-1.5 text-xs font-medium text-gray-400">
        <Icon className="w-3 h-3" /> {field.label}
      </label>
      <Textarea
        ref={ref}
        value={value}
        onChange={(e) => onChange(field.key, e.target.value)}
        placeholder={field.ph}
        rows={2}
        className="bg-slate-900/60 backdrop-blur border-slate-800 focus:border-cyan-500/60 text-sm resize-none"
        data-testid={`prompt-input-${field.key}`}
      />
    </div>
  );
};

export default function DirectorStudio() {
  const navigate = useNavigate();
  const [info, setInfo] = useState(null);
  const [refs, setRefs] = useState({ image: [], video: [], audio: [] });
  const [parts, setParts] = useState({
    subject: '', action: '', environment: '', lighting: '', camera_movement: '', style_quality: '',
  });
  const [aspectRatio, setAspectRatio] = useState('16:9');
  const [resolution, setResolution] = useState('1080p');
  const [duration, setDuration] = useState(5);
  const [mode, setMode] = useState('standard');
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState(null);
  const appendTagFns = useRef({});
  const lastFocused = useRef('subject');

  useEffect(() => {
    api.get('/api/director/info').then((r) => setInfo(r.data)).catch(() => {});
  }, []);

  const composedPreview = useMemo(() => {
    const order = ['subject', 'action', 'environment', 'lighting', 'camera_movement', 'style_quality'];
    const txt = order.map((k) => parts[k].trim()).filter(Boolean).join('. ');
    const refTags = [...refs.image, ...refs.video, ...refs.audio].map((r) => r.ref_tag).join(', ');
    return refTags ? `${txt || 'Untitled cinematic shot'} | refs: ${refTags}` : (txt || 'Untitled cinematic shot');
  }, [parts, refs]);

  const handleUpload = async (kind, file) => {
    const next = [...refs[kind]];
    if (next.length >= (info?.modalities?.[kind]?.max ?? 3)) {
      toast.warning(`Max ${kind} references reached.`);
      return;
    }
    const ref_index = next.length + 1;
    const form = new FormData();
    form.append('file', file);
    form.append('label', file.name);
    form.append('ref_index', String(ref_index));
    try {
      const r = await api.post('/api/director/upload', form, { headers: { 'Content-Type': 'multipart/form-data' } });
      setRefs((prev) => ({ ...prev, [kind]: [...prev[kind], r.data] }));
      toast.success(`${r.data.ref_tag} attached`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Upload failed');
    }
  };

  const handleRemove = (kind, file_id) => {
    setRefs((prev) => ({ ...prev, [kind]: prev[kind].filter((r) => r.file_id !== file_id) }));
  };

  const insertTag = (tag) => {
    const target = lastFocused.current || 'subject';
    const fn = appendTagFns.current[target];
    if (fn) fn(tag);
    else toast.info(`Tag ${tag} ready — focus a field to insert`);
  };

  const updatePart = (key, value) => {
    lastFocused.current = key;
    setParts((p) => ({ ...p, [key]: value }));
  };

  const generate = async () => {
    setGenerating(true);
    setResult(null);
    try {
      const allRefs = [...refs.image, ...refs.video, ...refs.audio].map(({ ref_tag, kind, file_id, url, label }) => ({
        ref_tag, kind, file_id, url, label,
      }));
      const r = await api.post('/api/director/generate', {
        prompt_parts: parts,
        references: allRefs,
        aspect_ratio: aspectRatio,
        resolution,
        duration_seconds: duration,
        mode,
      });
      setResult(r.data);
      toast.success('Render complete — preview ready.');
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Generation failed');
    } finally {
      setGenerating(false);
    }
  };

  const totalRefs = refs.image.length + refs.video.length + refs.audio.length;
  const canGenerate = !generating && (composedPreview !== 'Untitled cinematic shot' || totalRefs > 0);

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="director-studio-page">
      <style>{`
        @keyframes dsFadeUp { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
        @keyframes dsPulseGlow { 0%,100% { opacity: 0.35; } 50% { opacity: 0.6; } }
      `}</style>
      {/* Ambient lighting */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-fuchsia-600/10 blur-3xl" style={{ animation: 'dsPulseGlow 6s ease-in-out infinite' }} />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" />

      <div className="relative z-10 max-w-7xl mx-auto px-4 md:px-6 py-8">
        {/* Header */}
        <div className="flex items-center justify-between flex-wrap gap-4 mb-8" style={{ animation: 'dsFadeUp 0.5s ease both' }}>
          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="director-back-btn">
              <ArrowLeft className="w-4 h-4 mr-2" /> Creator One
            </Button>
          </div>
          <Badge className="bg-fuchsia-500/15 text-fuchsia-300 border border-fuchsia-500/40" data-testid="director-preview-badge">
            <Clapperboard className="w-3 h-3 mr-1" /> Preview Engine
          </Badge>
        </div>

        <div className="mb-10" style={{ animation: 'dsFadeUp 0.5s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-cyan-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
            Director Engine
          </h1>
          <p className="text-gray-400 mt-2 text-sm md:text-base max-w-2xl">
            {info?.tagline || 'Constraint-based cinematic generation. You give references; the camera obeys.'}
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* LEFT — References */}
          <div className="lg:col-span-4 space-y-6" style={{ animation: 'dsFadeUp 0.55s ease both' }}>
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-5">
              <ReferenceSlot
                kind="image"
                max={info?.modalities?.image?.max ?? 9}
                items={refs.image}
                onAdd={(f) => handleUpload('image', f)}
                onRemove={(id) => handleRemove('image', id)}
                onInsert={insertTag}
              />
              <div className="border-t border-slate-800" />
              <ReferenceSlot
                kind="video"
                max={info?.modalities?.video?.max ?? 3}
                items={refs.video}
                onAdd={(f) => handleUpload('video', f)}
                onRemove={(id) => handleRemove('video', id)}
                onInsert={insertTag}
              />
              <div className="border-t border-slate-800" />
              <ReferenceSlot
                kind="audio"
                max={info?.modalities?.audio?.max ?? 3}
                items={refs.audio}
                onAdd={(f) => handleUpload('audio', f)}
                onRemove={(id) => handleRemove('audio', id)}
                onInsert={insertTag}
              />
            </div>
          </div>

          {/* CENTER — Prompt Builder */}
          <div className="lg:col-span-5 space-y-4" style={{ animation: 'dsFadeUp 0.6s ease both' }}>
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold uppercase tracking-wider text-gray-300">Cinematic Prompt</h2>
                <Badge variant="outline" className="text-[10px] border-slate-700 text-gray-400">
                  6-part formula
                </Badge>
              </div>
              {PROMPT_FIELDS.map((f) => (
                <PromptField
                  key={f.key}
                  field={f}
                  value={parts[f.key]}
                  onChange={updatePart}
                  onAppendTag={appendTagFns}
                />
              ))}
              <div className="rounded-lg border border-slate-800 bg-black/40 p-3" data-testid="composed-preview">
                <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1">Composed prompt</div>
                <div className="text-xs text-gray-300 font-mono leading-relaxed whitespace-pre-wrap break-words">
                  {composedPreview}
                </div>
              </div>
            </div>
          </div>

          {/* RIGHT — Output settings + Generate + Result */}
          <div className="lg:col-span-3 space-y-4" style={{ animation: 'dsFadeUp 0.65s ease both' }}>
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-4">
              <h2 className="text-base font-semibold uppercase tracking-wider text-gray-300">Output</h2>

              <div className="space-y-2" data-testid="setting-aspect">
                <label className="text-xs text-gray-400">Aspect ratio</label>
                <div className="grid grid-cols-2 gap-1.5">
                  {ASPECT_RATIOS.map((a) => (
                    <button
                      key={a.v}
                      type="button"
                      onClick={() => setAspectRatio(a.v)}
                      className={`text-xs py-1.5 rounded-md border transition-colors ${
                        aspectRatio === a.v
                          ? 'border-cyan-400/70 bg-cyan-500/15 text-cyan-200'
                          : 'border-slate-800 text-gray-400 hover:border-slate-700'
                      }`}
                      data-testid={`aspect-${a.v.replace(':', 'x')}`}
                    >
                      {a.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-2" data-testid="setting-resolution">
                <label className="text-xs text-gray-400">Resolution</label>
                <div className="grid grid-cols-2 gap-1.5">
                  {['720p', '1080p'].map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => setResolution(r)}
                      className={`text-xs py-1.5 rounded-md border transition-colors ${
                        resolution === r
                          ? 'border-cyan-400/70 bg-cyan-500/15 text-cyan-200'
                          : 'border-slate-800 text-gray-400 hover:border-slate-700'
                      }`}
                      data-testid={`resolution-${r}`}
                    >
                      {r}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-2" data-testid="setting-duration">
                <label className="text-xs text-gray-400">Duration: {duration}s</label>
                <Input
                  type="range"
                  min={2}
                  max={15}
                  value={duration}
                  onChange={(e) => setDuration(Number(e.target.value))}
                  className="accent-cyan-400"
                  data-testid="duration-slider"
                />
              </div>

              <div className="space-y-2" data-testid="setting-mode">
                <label className="text-xs text-gray-400">Mode</label>
                <div className="grid grid-cols-2 gap-1.5">
                  {['standard', 'fast'].map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setMode(m)}
                      className={`text-xs py-1.5 rounded-md border capitalize transition-colors ${
                        mode === m
                          ? 'border-fuchsia-400/70 bg-fuchsia-500/15 text-fuchsia-200'
                          : 'border-slate-800 text-gray-400 hover:border-slate-700'
                      }`}
                      data-testid={`mode-${m}`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
              </div>

              <Button
                onClick={generate}
                disabled={!canGenerate}
                className="w-full bg-gradient-to-r from-fuchsia-600 to-cyan-500 text-white hover:opacity-90 font-semibold"
                data-testid="director-generate-btn"
              >
                {generating ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Rendering…</>
                ) : (
                  <><Sparkles className="w-4 h-4 mr-2" /> Direct the shot</>
                )}
              </Button>
              <p className="text-[10px] text-gray-500 leading-relaxed">
                Preview engine. Outputs are demo MP4s for UX validation — real cinematic render activates on deploy.
              </p>
            </div>

            {result && (
              <div className="rounded-2xl border border-cyan-500/30 bg-slate-900/60 backdrop-blur p-4 space-y-3" data-testid="director-result-card" style={{ animation: 'dsFadeUp 0.4s ease both' }}>
                <div className="flex items-center gap-2 text-xs text-cyan-300">
                  <Play className="w-3 h-3" /> Preview render
                </div>
                <video
                  src={`${API}${result.video_url}`}
                  controls
                  className="w-full rounded-lg bg-black"
                  data-testid="director-result-video"
                />
                <div className="text-[10px] text-gray-500 space-y-0.5">
                  <div>job · {result.job_id.slice(0, 8)}</div>
                  <div>{result.aspect_ratio} · {result.resolution} · {result.duration_seconds}s · {result.mode}</div>
                  <div>{result.references_used} reference{result.references_used === 1 ? '' : 's'} attached</div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
