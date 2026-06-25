import React, { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Textarea } from '@/components/ui/textarea';
import { Input } from '@/components/ui/input';
import {
  ArrowLeft, Brain, Cpu, Layers, Wand2, Film, Sparkles, Activity, ShieldCheck,
  Network, BarChart3, Box, Camera, Play, Loader2, Zap, Cloud,
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem('token');
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

// ───────────────────────────────────────────────────────────────────────
// Aesthetic constants
// ───────────────────────────────────────────────────────────────────────

const LAYER_ICONS = {
  director: Brain,
  intelligence: Cpu,
  creation: Wand2,
  animation: Activity,
  syncmaster: Sparkles,
  renderer: Film,
  post: Layers,
  infra: Cloud,
  orchestration: Network,
  security: ShieldCheck,
  monitoring: BarChart3,
};

const MODE_META = {
  calm: {
    label: 'Calm',
    accent: 'emerald',
    color: 'from-emerald-500/30 to-teal-600/20',
    description: 'Soft tones · minimal motion · gentle pacing.',
    art: 'https://images.unsplash.com/photo-1518709268805-4e9042af2176?w=900&q=70&auto=format',
  },
  dialogue: {
    label: 'Dialogue',
    accent: 'sky',
    color: 'from-sky-500/30 to-indigo-600/20',
    description: 'Face-focused detail · intimate framing · pauses.',
    art: 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=900&q=70&auto=format',
  },
  action: {
    label: 'Action',
    accent: 'orange',
    color: 'from-orange-500/30 to-red-600/20',
    description: 'Smears · impact frames · camera shake · particles.',
    art: 'https://images.unsplash.com/photo-1612036782180-6f0822045d23?w=900&q=70&auto=format',
  },
  climax: {
    label: 'Climax',
    accent: 'fuchsia',
    color: 'from-fuchsia-500/30 to-rose-600/20',
    description: 'Stylization override · maximum FX · dramatic light.',
    art: 'https://images.unsplash.com/photo-1535930891776-0c2dfb7fda1a?w=900&q=70&auto=format',
  },
  live_action: {
    label: 'Live-Action',
    accent: 'cyan',
    color: 'from-cyan-500/30 to-blue-600/20',
    description: 'Real-time camera tracking · HDR · cinematic depth.',
    art: 'https://images.unsplash.com/photo-1485846234645-a62644f84728?w=900&q=70&auto=format',
  },
};

const EMOTION_COLOR = {
  neutral: 'bg-slate-700/40 text-slate-300 border-slate-700',
  joy: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  sadness: 'bg-blue-500/15 text-blue-300 border-blue-500/40',
  rage: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
  fear: 'bg-purple-500/15 text-purple-300 border-purple-500/40',
  tension: 'bg-orange-500/15 text-orange-300 border-orange-500/40',
  awe: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
};

const TYPE_COLOR = {
  calm:        'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  dialogue:    'bg-sky-500/15 text-sky-300 border-sky-500/40',
  action:      'bg-orange-500/15 text-orange-300 border-orange-500/40',
  climax:      'bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/40',
  live_action: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
};

const SAMPLE_SCRIPT = `Scene: A quiet morning. Rain drifted across the rooftops of the abandoned dojo. Hana stood by the door, breathing slowly, watching the dawn break.

Scene: "You came," Ren said, stepping into the courtyard. She didn't answer. A long silence held between them.

Scene: Then Hana moved — fast. She lunged forward, fists striking through the air. Ren parried, dashed sideways, and countered with a heel kick that cracked the bamboo behind him.

Scene: Hana SCREAMED, channeling everything she had. The sky split open. Light unleashed in waves. She charged forward in a final, devastating strike.`;

// ───────────────────────────────────────────────────────────────────────
// Sub-components
// ───────────────────────────────────────────────────────────────────────

const TabButton = ({ id, label, Icon, active, onClick }) => (
  <button
    type="button"
    onClick={onClick}
    className={`flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium transition-all ${
      active
        ? 'bg-gradient-to-r from-fuchsia-600/30 to-cyan-500/30 border border-cyan-400/50 text-white shadow-[0_0_25px_-8px_rgba(34,211,238,0.45)]'
        : 'border border-slate-800 text-gray-400 hover:border-slate-700 hover:text-gray-200'
    }`}
    data-testid={`omni-tab-${id}`}
  >
    <Icon className="w-4 h-4" /> {label}
  </button>
);

const LayerCard = ({ layer, idx }) => {
  const Icon = LAYER_ICONS[layer.key] || Box;
  return (
    <div
      className="rounded-2xl border border-slate-800 bg-slate-900/50 backdrop-blur p-5 hover:border-cyan-500/40 hover:shadow-[0_0_30px_-12px_rgba(34,211,238,0.5)] transition-all"
      style={{ animation: `oaFadeUp 0.45s ease both`, animationDelay: `${idx * 50}ms` }}
      data-testid={`omni-layer-${layer.key}`}
    >
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-gradient-to-br from-fuchsia-500/20 to-cyan-500/20 border border-cyan-500/30">
            <Icon className="w-5 h-5 text-cyan-300" />
          </div>
          <div>
            <h3 className="font-bold text-white text-base leading-tight">{layer.name}</h3>
            <p className="text-[10px] uppercase tracking-wider text-fuchsia-300/80">{layer.role}</p>
          </div>
        </div>
        <span className="flex items-center gap-1 text-[10px] text-gray-500">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" /> live
        </span>
      </div>
      <p className="text-xs text-gray-400 leading-relaxed mb-3">{layer.purpose}</p>
      <div className="flex flex-wrap gap-1.5">
        {layer.subsystems.map((s) => (
          <Badge key={s} variant="outline" className="text-[10px] border-slate-700 text-gray-300 bg-black/30">
            {s}
          </Badge>
        ))}
      </div>
    </div>
  );
};

const ModeCard = ({ modeKey, meta, modeCfg, active, onSelect }) => (
  <button
    type="button"
    onClick={() => onSelect(modeKey)}
    className={`group relative overflow-hidden rounded-2xl border text-left transition-all ${
      active
        ? 'border-cyan-400/70 shadow-[0_0_45px_-10px_rgba(34,211,238,0.55)] scale-[1.02]'
        : 'border-slate-800 hover:border-slate-600'
    }`}
    data-testid={`omni-mode-${modeKey}`}
  >
    <div className="relative h-32 w-full overflow-hidden">
      <img
        src={meta.art}
        alt={meta.label}
        className="absolute inset-0 w-full h-full object-cover opacity-60 group-hover:opacity-80 group-hover:scale-105 transition-all duration-700"
        onError={(e) => { e.currentTarget.style.display = 'none'; }}
      />
      <div className={`absolute inset-0 bg-gradient-to-br ${meta.color}`} />
      <div className="absolute inset-0 bg-gradient-to-t from-[#05060f] via-transparent to-transparent" />
      <div className="absolute top-3 right-3">
        {active && <Badge className="bg-cyan-500/30 text-cyan-200 border-cyan-400/50 backdrop-blur">Active</Badge>}
      </div>
    </div>
    <div className="p-4 bg-slate-900/70 backdrop-blur space-y-2">
      <div className="flex items-center justify-between">
        <h4 className="font-bold text-white">{meta.label}</h4>
        <span className="text-[10px] text-gray-500">{modeCfg?.layers?.length || 0} layers</span>
      </div>
      <p className="text-[11px] text-gray-400 leading-relaxed">{meta.description}</p>
    </div>
  </button>
);

const RenderLayerRow = ({ layer, isActive, idx }) => (
  <div
    className={`flex items-center gap-3 p-3 rounded-lg border transition-all ${
      isActive
        ? 'border-cyan-400/50 bg-cyan-500/10'
        : 'border-slate-800 bg-slate-900/30 opacity-50'
    }`}
    data-testid={`render-layer-${layer.key}`}
  >
    <div
      className={`w-7 h-7 rounded-md flex items-center justify-center text-[10px] font-bold ${
        isActive ? 'bg-cyan-500/30 text-cyan-200' : 'bg-slate-800 text-gray-500'
      }`}
    >
      {idx + 1}
    </div>
    <div className="flex-1 min-w-0">
      <div className={`font-semibold text-sm ${isActive ? 'text-white' : 'text-gray-500'}`}>{layer.name}</div>
      <div className="text-[10px] text-gray-500 truncate">{layer.tag}</div>
    </div>
    {isActive && <Zap className="w-3.5 h-3.5 text-cyan-300" />}
  </div>
);

const SceneRow = ({ scene, idx }) => (
  <div
    className="rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur p-4 hover:border-fuchsia-500/40 transition-colors"
    style={{ animation: `oaFadeUp 0.4s ease both`, animationDelay: `${idx * 60}ms` }}
    data-testid={`scene-row-${scene.index}`}
  >
    <div className="flex items-center justify-between mb-2 gap-2 flex-wrap">
      <div className="flex items-center gap-2 min-w-0">
        <div className="text-[10px] text-gray-500 font-mono">#{scene.index}</div>
        <h4 className="font-semibold text-white truncate">{scene.title}</h4>
      </div>
      <div className="flex items-center gap-1.5">
        <Badge variant="outline" className={`text-[10px] capitalize ${TYPE_COLOR[scene.type]}`}>
          {scene.type.replace('_', ' ')}
        </Badge>
        <Badge variant="outline" className={`text-[10px] capitalize ${EMOTION_COLOR[scene.emotion]}`}>
          {scene.emotion}
        </Badge>
        <Badge variant="outline" className="text-[10px] border-slate-700 text-gray-400">
          {scene.duration_seconds}s
        </Badge>
      </div>
    </div>
    <p className="text-xs text-gray-400 line-clamp-2 mb-2">{scene.snippet}</p>
    <div className="flex items-center justify-between text-[10px] text-gray-500 flex-wrap gap-2">
      <div className="flex items-center gap-2">
        <span className="text-gray-400">Intensity</span>
        <div className="w-24 h-1.5 bg-slate-800 rounded-full overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-cyan-400 to-fuchsia-500"
            style={{ width: `${scene.intensity * 100}%` }}
          />
        </div>
        <span className="font-mono text-gray-300">{scene.intensity}</span>
      </div>
      <div className="flex items-center gap-2">
        {scene.focus_character && (
          <span className="text-gray-400">focus · <span className="text-cyan-300">{scene.focus_character}</span></span>
        )}
        <Badge variant="outline" className="text-[10px] border-slate-700 text-gray-400 uppercase">
          {scene.pipeline_intensity}
        </Badge>
      </div>
    </div>
  </div>
);

// ───────────────────────────────────────────────────────────────────────
// Main page
// ───────────────────────────────────────────────────────────────────────

export default function OmniAnimeStudio() {
  const navigate = useNavigate();
  const [info, setInfo] = useState(null);
  const [tab, setTab] = useState('pipeline'); // pipeline | director | renderer
  const [script, setScript] = useState('');
  const [title, setTitle] = useState('Untitled Episode');
  const [plan, setPlan] = useState(null);
  const [planning, setPlanning] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [result, setResult] = useState(null);
  const [activeMode, setActiveMode] = useState('action');

  useEffect(() => {
    api.get('/api/omnianime/info').then((r) => setInfo(r.data)).catch(() => {});
  }, []);

  const renderLayers = info?.render_layers || [];
  const modeCfg = info?.scene_modes?.[activeMode];
  const activeLayerKeys = useMemo(() => new Set(modeCfg?.layers || []), [modeCfg]);

  const handleAnalyze = async () => {
    if (!script.trim()) {
      toast.warning('Paste a script first.');
      return;
    }
    setPlanning(true);
    setPlan(null);
    setResult(null);
    try {
      const r = await api.post('/api/omnianime/plan', { script, title });
      setPlan(r.data);
      toast.success(`AutoDirector AI mapped ${r.data.scene_count} scenes.`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Scene plan failed');
    } finally {
      setPlanning(false);
    }
  };

  const handleRender = async () => {
    if (!plan) return;
    setRendering(true);
    setResult(null);
    try {
      const r = await api.post('/api/omnianime/render', {
        episode_id: plan.episode_id,
        title: plan.title,
        scenes: plan.scenes,
        aspect_ratio: '16:9',
        duration_seconds: 10,
      });
      setResult(r.data);
      toast.success('Preview render complete.');
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Render failed');
    } finally {
      setRendering(false);
    }
  };

  const loadSample = () => {
    setTitle('The Bamboo Pact');
    setScript(SAMPLE_SCRIPT);
  };

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="omnianime-studio-page">
      <style>{`
        @keyframes oaFadeUp { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
        @keyframes oaGlow { 0%,100% { opacity: 0.35; } 50% { opacity: 0.6; } }
      `}</style>

      {/* Ambient lighting */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1200px] h-[600px] rounded-full bg-fuchsia-600/10 blur-3xl" style={{ animation: 'oaGlow 7s ease-in-out infinite' }} />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[800px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" />
      <div className="pointer-events-none absolute top-1/3 -left-40 w-[500px] h-[500px] rounded-full bg-emerald-500/5 blur-3xl" />

      <div className="relative z-10 max-w-7xl mx-auto px-4 md:px-6 py-8">
        {/* Header */}
        <div className="flex items-center justify-between flex-wrap gap-4 mb-8" style={{ animation: 'oaFadeUp 0.5s ease both' }}>
          <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="omnianime-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Creator One
          </Button>
          <Badge className="bg-fuchsia-500/15 text-fuchsia-300 border border-fuchsia-500/40" data-testid="omnianime-preview-badge">
            <Sparkles className="w-3 h-3 mr-1" /> Autonomous · Preview Engine
          </Badge>
        </div>

        <div className="mb-8" style={{ animation: 'oaFadeUp 0.55s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-emerald-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
            OmniAnime Studio
          </h1>
          <p className="text-gray-400 mt-2 text-sm md:text-base max-w-3xl">
            {info?.identity || 'Autonomous anime production OS — scene-aware, modular, parallel, adaptive, creator-controlled.'}
          </p>
        </div>

        {/* Tabs */}
        <div className="flex flex-wrap gap-2 mb-8" data-testid="omni-tab-bar">
          <TabButton id="pipeline" label="Pipeline" Icon={Network} active={tab === 'pipeline'} onClick={() => setTab('pipeline')} />
          <TabButton id="director" label="Auto-Director" Icon={Brain} active={tab === 'director'} onClick={() => setTab('director')} />
          <TabButton id="renderer" label="Adaptive Renderer" Icon={Film} active={tab === 'renderer'} onClick={() => setTab('renderer')} />
        </div>

        {/* ── PIPELINE ── */}
        {tab === 'pipeline' && (
          <div className="space-y-6" data-testid="omni-tab-content-pipeline">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 flex items-center justify-between flex-wrap gap-4">
              <div>
                <div className="text-xs uppercase tracking-wider text-fuchsia-300">Core Principle</div>
                <div className="text-base font-semibold text-white mt-1">
                  Scene-Aware · Modular · Parallel · Adaptive · Creator-Controlled
                </div>
              </div>
              <div className="flex gap-2 flex-wrap">
                {Object.entries(info?.production_speeds || {}).map(([k, v]) => (
                  <div key={k} className="rounded-lg bg-black/40 border border-slate-800 px-3 py-2 text-center">
                    <div className="text-[10px] uppercase tracking-wider text-gray-500">{k.replace('_', ' ')}</div>
                    <div className="text-xs text-cyan-300 font-mono">{v}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {(info?.layers || []).map((l, i) => (
                <LayerCard key={l.key} layer={l} idx={i} />
              ))}
            </div>
          </div>
        )}

        {/* ── AUTO-DIRECTOR ── */}
        {tab === 'director' && (
          <div className="space-y-6" data-testid="omni-tab-content-director">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* LEFT — Script input */}
              <div className="lg:col-span-5 space-y-4" style={{ animation: 'oaFadeUp 0.5s ease both' }}>
                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Script</h2>
                    <Button size="sm" variant="ghost" onClick={loadSample} className="text-cyan-300 hover:text-cyan-200 text-xs" data-testid="load-sample-btn">
                      Load sample
                    </Button>
                  </div>
                  <Input
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Episode title"
                    className="bg-slate-900/60 border-slate-800 focus:border-cyan-500/60 text-sm"
                    data-testid="episode-title-input"
                  />
                  <Textarea
                    value={script}
                    onChange={(e) => setScript(e.target.value)}
                    placeholder={'Paste a script. Mark scenes with "Scene:" or split by blank lines.\n\nExample:\nScene: A quiet morning. Hana stood by the door...'}
                    rows={14}
                    className="bg-slate-900/60 border-slate-800 focus:border-cyan-500/60 text-sm font-mono resize-none"
                    data-testid="script-input"
                  />
                  <Button
                    onClick={handleAnalyze}
                    disabled={planning || !script.trim()}
                    className="w-full bg-gradient-to-r from-fuchsia-600 to-cyan-500 hover:opacity-90 font-semibold"
                    data-testid="analyze-btn"
                  >
                    {planning ? (
                      <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> AutoDirector analyzing…</>
                    ) : (
                      <><Brain className="w-4 h-4 mr-2" /> Direct the episode</>
                    )}
                  </Button>
                  <p className="text-[10px] text-gray-500 leading-relaxed">
                    AutoDirector AI maps your script into scenes — detecting type, emotion, intensity, pacing, and active render layers.
                  </p>
                </div>
              </div>

              {/* RIGHT — Plan results */}
              <div className="lg:col-span-7 space-y-4">
                {!plan && !planning && (
                  <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center text-sm text-gray-500" data-testid="director-empty-state">
                    <Brain className="w-10 h-10 text-fuchsia-500/40 mx-auto mb-3" />
                    Paste a script and press <span className="text-cyan-300">Direct the episode</span> to see the scene plan.
                  </div>
                )}

                {plan && (
                  <>
                    <div className="rounded-2xl border border-cyan-500/30 bg-slate-900/60 backdrop-blur p-5 flex flex-wrap items-center justify-between gap-3" data-testid="plan-summary">
                      <div>
                        <div className="text-[10px] uppercase tracking-wider text-cyan-300">Episode plan</div>
                        <div className="text-lg font-bold text-white">{plan.title}</div>
                        <div className="text-xs text-gray-400 mt-0.5">
                          {plan.scene_count} scenes · {plan.total_duration_seconds}s total · AutoDirector ON
                        </div>
                      </div>
                      <Button
                        onClick={handleRender}
                        disabled={rendering}
                        className="bg-gradient-to-r from-emerald-500 to-cyan-500 hover:opacity-90 font-semibold"
                        data-testid="render-episode-btn"
                      >
                        {rendering ? (
                          <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Rendering…</>
                        ) : (
                          <><Play className="w-4 h-4 mr-2" /> Render preview</>
                        )}
                      </Button>
                    </div>

                    <div className="space-y-3" data-testid="scene-list">
                      {plan.scenes.map((s, i) => <SceneRow key={s.id} scene={s} idx={i} />)}
                    </div>

                    {result && (
                      <div className="rounded-2xl border border-emerald-500/30 bg-slate-900/60 backdrop-blur p-4 space-y-3" data-testid="omni-result-card">
                        <div className="flex items-center gap-2 text-xs text-emerald-300">
                          <Play className="w-3 h-3" /> Preview render — {result.scene_count} scenes
                        </div>
                        <video
                          src={`${API}${result.video_url}`}
                          controls
                          className="w-full rounded-lg bg-black"
                          data-testid="omni-result-video"
                        />
                        <div className="text-[10px] text-gray-500 font-mono break-words">
                          {result.composed_summary}
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          </div>
        )}

        {/* ── ADAPTIVE RENDERER ── */}
        {tab === 'renderer' && (
          <div className="space-y-6" data-testid="omni-tab-content-renderer">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5">
              <div className="flex items-center justify-between flex-wrap gap-2 mb-1">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Scene Modes</h2>
                <p className="text-[11px] text-gray-500">Pick a mode — see which of the 9 render layers activate.</p>
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
              {Object.entries(MODE_META).map(([k, meta]) => (
                <ModeCard
                  key={k}
                  modeKey={k}
                  meta={meta}
                  modeCfg={info?.scene_modes?.[k]}
                  active={activeMode === k}
                  onSelect={setActiveMode}
                />
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div className="lg:col-span-7" style={{ animation: 'oaFadeUp 0.5s ease both' }}>
                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-2">
                  <div className="flex items-center justify-between mb-2">
                    <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300">OmniAnimerender · 9-Layer Stack</h2>
                    <Badge variant="outline" className="text-[10px] border-cyan-500/40 text-cyan-300 capitalize">
                      {MODE_META[activeMode].label} mode
                    </Badge>
                  </div>
                  <div className="space-y-2">
                    {renderLayers.map((l, i) => (
                      <RenderLayerRow key={l.key} layer={l} isActive={activeLayerKeys.has(l.key)} idx={i} />
                    ))}
                  </div>
                </div>
              </div>

              <div className="lg:col-span-5 space-y-4" style={{ animation: 'oaFadeUp 0.55s ease both' }}>
                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5">
                  <div className="text-[10px] uppercase tracking-wider text-fuchsia-300 mb-1">{MODE_META[activeMode].label}</div>
                  <p className="text-sm text-gray-300 leading-relaxed mb-4">{MODE_META[activeMode].description}</p>
                  <div className="space-y-2">
                    <div className="text-[10px] uppercase tracking-wider text-gray-500">Active layers</div>
                    <div className="flex flex-wrap gap-1.5">
                      {(modeCfg?.layers || []).map((k) => {
                        const layer = renderLayers.find((l) => l.key === k);
                        if (!layer) return null;
                        return (
                          <Badge key={k} className="bg-cyan-500/15 text-cyan-200 border border-cyan-500/40 text-[10px]">
                            {layer.name}
                          </Badge>
                        );
                      })}
                    </div>
                    <div className="text-[10px] uppercase tracking-wider text-gray-500 mt-3">Flags</div>
                    <div className="flex gap-1.5">
                      <Badge variant="outline" className={`text-[10px] ${modeCfg?.fx ? 'border-orange-500/40 text-orange-300' : 'border-slate-800 text-gray-600'}`}>
                        FX {modeCfg?.fx ? 'ON' : 'off'}
                      </Badge>
                      <Badge variant="outline" className={`text-[10px] ${modeCfg?.stylization ? 'border-fuchsia-500/40 text-fuchsia-300' : 'border-slate-800 text-gray-600'}`}>
                        Stylization {modeCfg?.stylization ? 'ON' : 'off'}
                      </Badge>
                    </div>
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5">
                  <div className="flex items-center gap-2 text-xs text-gray-400 mb-2">
                    <Camera className="w-3.5 h-3.5 text-cyan-300" />
                    <span className="uppercase tracking-wider">Shot Director</span>
                  </div>
                  <p className="text-xs text-gray-400 leading-relaxed">
                    Picks camera angles, transitions, and framing per scene. Close-ups for dialogue, dynamic tracking for action, dramatic crane for climax.
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
