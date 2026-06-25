import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  ArrowLeft, Brain, Users, BadgeCheck, MapPin, Film, Loader2, Sparkles,
  TrendingUp, Zap, Wand2, ChevronRight,
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem('token');
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

const TIER_STYLE = {
  Low:    { color: 'border-emerald-500/50 bg-emerald-500/10 text-emerald-300', dot: 'bg-emerald-400' },
  Medium: { color: 'border-amber-500/50 bg-amber-500/10 text-amber-300',       dot: 'bg-amber-400' },
  High:   { color: 'border-orange-500/50 bg-orange-500/10 text-orange-300',    dot: 'bg-orange-400' },
  Ultra:  { color: 'border-rose-500/50 bg-rose-500/10 text-rose-300',          dot: 'bg-rose-400' },
};

const SAMPLE_SCRIPT = `Scene: A quiet morning. Rain drifted across the rooftops of the abandoned dojo. Hana stood by the door, breathing slowly, watching the dawn break.

Scene: "You came," Ren said, stepping into the courtyard. She didn't answer.

Scene: Then Hana moved — fast. She lunged forward, fists striking through the air. Ren parried, dashed sideways, and countered with a heel kick that cracked the bamboo behind him.

Scene: Hana SCREAMED, channeling everything she had. Explosions rippled. The sky split open. Light unleashed in waves. She charged forward in a final, devastating strike.`;

// ───────────────────────────────────────────────────────────────────────
// Sub-components
// ───────────────────────────────────────────────────────────────────────

const StatTile = ({ Icon, label, value, accent = 'cyan' }) => (
  <div className="rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur p-4">
    <div className={`flex items-center gap-2 text-${accent}-300`}>
      <Icon className="w-3.5 h-3.5" />
      <span className="text-[10px] uppercase tracking-wider">{label}</span>
    </div>
    <div className="text-2xl font-black text-white mt-1">{value}</div>
  </div>
);

const ChipList = ({ items, accent = 'cyan' }) => (
  <div className="flex flex-wrap gap-1.5">
    {items.map((x) => (
      <Badge key={x} variant="outline" className={`text-[10px] border-${accent}-500/40 text-${accent}-300 bg-${accent}-500/10`}>
        {x}
      </Badge>
    ))}
  </div>
);

const ActorMatchCard = ({ result, idx }) => {
  const pct = Math.round(result.score * 100);
  return (
    <div
      className="rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur p-4 hover:border-fuchsia-500/40 transition-colors"
      style={{ animation: 'siFadeUp 0.4s ease both', animationDelay: `${idx * 70}ms` }}
      data-testid={`match-${result.actor_id}`}
    >
      <div className="flex items-start justify-between mb-2 gap-2">
        <div className="min-w-0">
          <div className="text-[10px] uppercase tracking-wider text-fuchsia-300">{result.actor_id}</div>
          <h4 className="font-bold text-white text-base leading-tight truncate">{result.name}</h4>
        </div>
        <div className="text-right shrink-0">
          <div className="text-2xl font-black bg-gradient-to-br from-cyan-300 to-fuchsia-300 bg-clip-text text-transparent">{pct}</div>
          <div className="text-[9px] uppercase tracking-wider text-gray-500">fit</div>
        </div>
      </div>
      <div className="space-y-1.5 mb-3">
        {[
          { k: 'archetype_fit',     label: 'Archetype',   w: 0.40 },
          { k: 'personality_match', label: 'Personality', w: 0.25 },
          { k: 'visual_match',      label: 'Visual',      w: 0.20 },
          { k: 'evolution_score',   label: 'Evolution',   w: 0.15 },
        ].map((row) => (
          <div key={row.k} className="flex items-center gap-2 text-[10px]">
            <span className="text-gray-500 w-20">{row.label}</span>
            <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-cyan-400 to-fuchsia-500"
                style={{ width: `${(result.breakdown[row.k] || 0) * 100}%` }}
              />
            </div>
            <span className="text-gray-300 font-mono w-10 text-right">{result.breakdown[row.k]?.toFixed(2)}</span>
          </div>
        ))}
      </div>
      <ChipList items={result.archetypes} accent="fuchsia" />
      <p className="text-[10px] text-gray-500 mt-2 italic">{result.rationale}</p>
    </div>
  );
};

// ───────────────────────────────────────────────────────────────────────
// Page
// ───────────────────────────────────────────────────────────────────────

export default function ScriptIntelligenceStudio() {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [script, setScript] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState(null);

  const [roleBrief, setRoleBrief] = useState('');
  const [matching, setMatching] = useState(false);
  const [casting, setCasting] = useState(null);

  const loadSample = () => {
    setTitle('The Bamboo Pact');
    setScript(SAMPLE_SCRIPT);
  };

  const analyze = async () => {
    if (!script.trim()) {
      toast.warning('Paste a script first.');
      return;
    }
    setAnalyzing(true);
    setAnalysis(null);
    setCasting(null);
    try {
      const r = await api.post('/api/script-intel/analyze', { title: title || 'Untitled', script });
      setAnalysis(r.data);
      toast.success(`Script Intelligence: ${r.data.primary_genre} · ${r.data.budget.tier} budget`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Analysis failed');
    } finally {
      setAnalyzing(false);
    }
  };

  const findCast = async () => {
    if (!roleBrief.trim()) {
      toast.warning('Describe the role first.');
      return;
    }
    setMatching(true);
    setCasting(null);
    try {
      const r = await api.post('/api/cast/match', { role_brief: roleBrief, top_n: 4 });
      setCasting(r.data);
      toast.success(`CinemaAIcast: ${r.data.detected_archetype} role · ${r.data.results.length} matches`);
    } catch (e) {
      toast.error(e.response?.data?.detail || 'Cast match failed');
    } finally {
      setMatching(false);
    }
  };

  const tier = analysis?.budget?.tier;
  const tierStyle = tier ? TIER_STYLE[tier] : null;

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="script-intel-page">
      <style>{`
        @keyframes siFadeUp { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
        @keyframes siGlow { 0%,100% { opacity: 0.35; } 50% { opacity: 0.6; } }
      `}</style>

      {/* Ambient */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" style={{ animation: 'siGlow 7s ease-in-out infinite' }} />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-fuchsia-600/10 blur-3xl" />

      <div className="relative z-10 max-w-7xl mx-auto px-4 md:px-6 py-8">
        {/* Header */}
        <div className="flex items-center justify-between flex-wrap gap-4 mb-8" style={{ animation: 'siFadeUp 0.5s ease both' }}>
          <Button variant="ghost" size="sm" onClick={() => navigate('/creator')} data-testid="script-intel-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Creator One Cinema Studios
          </Button>
          <Badge className="bg-cyan-500/15 text-cyan-300 border border-cyan-500/40">
            <Brain className="w-3 h-3 mr-1" /> Pipeline · Stage 1–4
          </Badge>
        </div>

        <div className="mb-8" style={{ animation: 'siFadeUp 0.55s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-cyan-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
            Script Intelligence
          </h1>
          <p className="text-gray-400 mt-2 text-sm md:text-base max-w-3xl">
            Drop a script. Get genre, tone, themes, characters, locations, format, and the production-tier budget. Then cast the roles with CinemaAIcast.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* LEFT — Script input */}
          <div className="lg:col-span-5 space-y-4" style={{ animation: 'siFadeUp 0.55s ease both' }}>
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Script</h2>
                <Button size="sm" variant="ghost" onClick={loadSample} className="text-cyan-300 hover:text-cyan-200 text-xs" data-testid="load-sample-script-btn">
                  Load sample
                </Button>
              </div>
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Project title (optional)"
                className="bg-slate-900/60 border-slate-800 focus:border-cyan-500/60 text-sm"
                data-testid="script-title-input"
              />
              <Textarea
                value={script}
                onChange={(e) => setScript(e.target.value)}
                placeholder={'Paste your script. Use "Scene:" markers or blank lines between scenes.'}
                rows={14}
                className="bg-slate-900/60 border-slate-800 focus:border-cyan-500/60 text-sm font-mono resize-none"
                data-testid="script-analyze-input"
              />
              <Button
                onClick={analyze}
                disabled={analyzing || !script.trim()}
                className="w-full bg-gradient-to-r from-cyan-500 to-fuchsia-600 hover:opacity-90 font-semibold"
                data-testid="analyze-script-btn"
              >
                {analyzing ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Analyzing…</>
                ) : (
                  <><Brain className="w-4 h-4 mr-2" /> Analyze Script</>
                )}
              </Button>
              <p className="text-[10px] text-gray-500 leading-relaxed">
                Heuristic analysis · runs in the browser-to-API roundtrip · zero LLM cost.
              </p>
            </div>
          </div>

          {/* RIGHT — Analysis output */}
          <div className="lg:col-span-7 space-y-4">
            {!analysis && !analyzing && (
              <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center text-sm text-gray-500" data-testid="script-empty-state">
                <Brain className="w-10 h-10 text-cyan-500/40 mx-auto mb-3" />
                Paste a script and press <span className="text-cyan-300">Analyze Script</span> to see the breakdown.
              </div>
            )}

            {analysis && (
              <>
                {/* Summary card */}
                <div className="rounded-2xl border border-cyan-500/30 bg-slate-900/60 backdrop-blur p-5" data-testid="script-summary-card">
                  <div className="flex items-center justify-between flex-wrap gap-3 mb-3">
                    <div>
                      <div className="text-[10px] uppercase tracking-wider text-cyan-300">Project</div>
                      <div className="text-xl font-bold text-white">{analysis.title}</div>
                    </div>
                    <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full border ${tierStyle.color}`} data-testid="budget-tier-badge">
                      <span className={`w-2 h-2 rounded-full ${tierStyle.dot} animate-pulse`} />
                      <span className="text-xs font-bold">{tier} BUDGET</span>
                    </div>
                  </div>
                  <p className="text-sm text-gray-300 leading-relaxed">{analysis.summary}</p>
                </div>

                {/* Stat grid */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3" data-testid="script-stats">
                  <StatTile Icon={Film} label="Format" value={analysis.format} accent="cyan" />
                  <StatTile Icon={Sparkles} label="Genre" value={analysis.primary_genre} accent="fuchsia" />
                  <StatTile Icon={Users} label="Characters" value={analysis.character_count} accent="amber" />
                  <StatTile Icon={MapPin} label="Locations" value={analysis.location_count} accent="emerald" />
                </div>

                {/* Tone + themes */}
                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-3">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-2">Tone</div>
                      <ChipList items={analysis.tone} accent="cyan" />
                    </div>
                    <div>
                      <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-2">Themes</div>
                      <ChipList items={analysis.themes} accent="fuchsia" />
                    </div>
                  </div>
                </div>

                {/* Budget breakdown */}
                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5" data-testid="budget-card">
                  <div className="flex items-center gap-2 mb-3">
                    <BadgeCheck className="w-4 h-4 text-amber-300" />
                    <h3 className="text-sm font-semibold uppercase tracking-wider text-gray-300">AI Budget Engine</h3>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-3">
                    <div>
                      <div className="text-[10px] uppercase text-gray-500">Tier</div>
                      <div className="text-base font-bold text-white">{analysis.budget.tier}</div>
                    </div>
                    <div>
                      <div className="text-[10px] uppercase text-gray-500">Cast est.</div>
                      <div className="text-base font-bold text-white">{analysis.budget.cast_size_estimate}</div>
                    </div>
                    <div>
                      <div className="text-[10px] uppercase text-gray-500">VFX</div>
                      <div className="text-base font-bold text-white capitalize">{analysis.budget.vfx_intensity}</div>
                    </div>
                    <div>
                      <div className="text-[10px] uppercase text-gray-500">Shoot days</div>
                      <div className="text-base font-bold text-white">{analysis.budget.estimated_shoot_days}</div>
                    </div>
                  </div>
                  <div className="text-[10px] uppercase text-gray-500 mb-1">Factors</div>
                  <ChipList items={analysis.budget.factors} accent="amber" />
                </div>

                {/* Characters */}
                {analysis.characters.length > 0 && (
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5" data-testid="characters-card">
                    <div className="flex items-center gap-2 mb-3">
                      <Users className="w-4 h-4 text-fuchsia-300" />
                      <h3 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Detected Characters</h3>
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
                      {analysis.characters.map((c) => (
                        <button
                          key={c.name}
                          type="button"
                          onClick={() => setRoleBrief(`${c.name} — please describe this role's archetype, traits, and key performance needs (action / drama / etc.).`)}
                          className="text-left rounded-lg border border-slate-800 hover:border-fuchsia-500/40 bg-slate-900/40 p-3 group transition-colors"
                          data-testid={`character-${c.name}`}
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-white text-sm truncate">{c.name}</span>
                            <ChevronRight className="w-3.5 h-3.5 text-gray-600 group-hover:text-fuchsia-300" />
                          </div>
                          <span className="text-[10px] text-gray-500">{c.mentions} mentions · cast →</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </div>

        {/* ── CinemaAIcast section ── */}
        <div className="mt-12" style={{ animation: 'siFadeUp 0.6s ease both' }}>
          <div className="flex items-center gap-3 mb-3">
            <div className="p-2.5 rounded-xl bg-gradient-to-br from-fuchsia-500/20 to-purple-600/15 border border-fuchsia-500/30">
              <Users className="w-5 h-5 text-fuchsia-300" />
            </div>
            <div>
              <h2 className="text-2xl font-bold text-white tracking-tight">CinemaAIcast</h2>
              <p className="text-xs text-gray-400">Match digital actors to roles · archetype · personality · visual · evolution.</p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5 space-y-3" data-testid="cast-input-card">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Role Brief</h3>
                <Textarea
                  value={roleBrief}
                  onChange={(e) => setRoleBrief(e.target.value)}
                  placeholder={'e.g. A young heroine warrior, fierce and resolute. Must handle action and emotional drama.'}
                  rows={6}
                  className="bg-slate-900/60 border-slate-800 focus:border-fuchsia-500/60 text-sm font-mono resize-none"
                  data-testid="role-brief-input"
                />
                <Button
                  onClick={findCast}
                  disabled={matching || !roleBrief.trim()}
                  className="w-full bg-gradient-to-r from-fuchsia-600 to-purple-600 hover:opacity-90 font-semibold"
                  data-testid="find-cast-btn"
                >
                  {matching ? (
                    <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Matching…</>
                  ) : (
                    <><Wand2 className="w-4 h-4 mr-2" /> Cast this role</>
                  )}
                </Button>
                <p className="text-[10px] text-gray-500 leading-relaxed">
                  Tip: click any detected character above to pre-fill this brief.
                </p>
              </div>
            </div>

            <div className="lg:col-span-7">
              {!casting && !matching && (
                <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/20 p-10 text-center text-sm text-gray-500" data-testid="cast-empty-state">
                  <Users className="w-10 h-10 text-fuchsia-500/40 mx-auto mb-3" />
                  Describe a role and CinemaAIcast will rank actors from the digital roster.
                </div>
              )}
              {casting && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-fuchsia-500/30 bg-slate-900/60 backdrop-blur p-4 flex flex-wrap items-center gap-3" data-testid="cast-detection-card">
                    <Badge variant="outline" className="border-fuchsia-500/40 text-fuchsia-300 capitalize">
                      <Zap className="w-3 h-3 mr-1" /> {casting.detected_archetype}
                    </Badge>
                    {casting.required_performance.map((p) => (
                      <Badge key={p} variant="outline" className="border-cyan-500/40 text-cyan-300 capitalize">
                        {p}
                      </Badge>
                    ))}
                    {casting.detected_traits.map((t) => (
                      <Badge key={t} variant="outline" className="border-amber-500/40 text-amber-300 capitalize">
                        {t}
                      </Badge>
                    ))}
                    <Badge variant="outline" className="border-slate-700 text-gray-400 ml-auto">
                      <TrendingUp className="w-3 h-3 mr-1" /> {casting.results.length} matches
                    </Badge>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3" data-testid="cast-results">
                    {casting.results.map((r, i) => <ActorMatchCard key={r.actor_id} result={r} idx={i} />)}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
