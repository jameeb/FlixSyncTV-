import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import {
  Plus, Film, LogOut, User, Sparkles, FolderOpen, Radio, Download, Upload,
  TrendingUp, Wand2, Scissors, Shield, Tv, UserPlus, Clapperboard, Camera,
  Brain, Users, Image as ImageIcon, Layers, Scroll, BookOpen, Boxes, Activity,
  Cpu, ArrowRight, ChevronRight, Sparkle, Megaphone, BadgeCheck, Clock,
  Music, Zap, Eye,
} from 'lucide-react';
import AutoPilotModal from './dashboard/AutoPilotModal';
import { toast } from 'sonner';

// ─────────────────────────────────────────────────────────────────────────
// Master Pipeline (interactive — clicking deep-links to the tool)
// ─────────────────────────────────────────────────────────────────────────

const PIPELINE = [
  { key: 'idea', label: 'Idea / Script', Icon: Scroll, route: null },
  { key: 'script-intel', label: 'Script Intelligence', Icon: Brain, route: '/creator/script-intel' },
  { key: 'story', label: 'Story Structure', Icon: BookOpen, route: '/creator/sacarr-tools' },
  { key: 'cast', label: 'CinemaAIcast', Icon: Users, route: '/creator/script-intel' },
  { key: 'scene', label: 'Scene Planning', Icon: Layers, route: '/creator/season-maker' },
  { key: 'cinematic', label: 'Cinematic Brain', Icon: Camera, route: '/creator/cinematic-brain' },
  { key: 'storyboard', label: 'PictureBoardus', Icon: ImageIcon, route: '/creator/storyboard' },
  { key: 'production', label: 'CreatorOne', Icon: Sparkles, route: '/creator/fusion' },
  { key: 'finish', label: 'EasyEdit', Icon: Scissors, route: '/creator/easyedit' },
  { key: 'distribute', label: 'FlixSyncTV', Icon: Tv, route: '/flixsync' },
];

// ─────────────────────────────────────────────────────────────────────────
// Six canonical sections — every tile maps to canonical name + route
// ─────────────────────────────────────────────────────────────────────────

const SECTIONS = [
  {
    key: 'brain',
    label: 'Brain',
    Icon: Brain,
    accent: 'cyan',
    blurb: 'Think before you film — script breakdown, story structure, cinematic intent.',
    tiles: [
      { key: 'script-intel', name: 'Script Intelligence', sub: 'Genre · tone · scale', Icon: Brain, route: '/creator/script-intel', testid: 'tile-script-intel' },
      { key: 'budget',       name: 'AI Budget Engine',    sub: 'Cast · VFX · runtime', Icon: BadgeCheck, route: '/creator/script-intel', testid: 'tile-budget' },
      { key: 'cinematic',    name: 'Cinematic Brain',     sub: 'Camera · lens · light', Icon: Camera, route: '/creator/cinematic-brain', testid: 'tile-cinematic-brain' },
      { key: 'sacarr',       name: 'Story Framework',     sub: 'S.A.C.A.R.R.',          Icon: Sparkle, route: '/creator/sacarr-tools', testid: 'quick-sacarr-tools' },
    ],
  },
  {
    key: 'people',
    label: 'People',
    Icon: Users,
    accent: 'fuchsia',
    blurb: 'Digital actors, archetype matching, crowds, evolution memory.',
    tiles: [
      { key: 'cinemacast',    name: 'CinemaAIcast',       sub: 'Archetype · chemistry · scoring', Icon: Users, route: '/creator/script-intel', testid: 'tile-cinemacast' },
      { key: 'crowd',         name: 'Crowd System',       sub: 'Civilians · military · fantasy',  Icon: Boxes, route: '/creator/crowd', testid: 'tile-crowd' },
      { key: 'evolution',     name: 'Evolution Memory',   sub: 'AI improvement loop',             Icon: Activity, route: '/creator/evolution', testid: 'tile-evolution' },
      { key: 'onboarding',    name: 'Creator Onboarding', sub: 'Profile · setup',                 Icon: UserPlus, route: '/creator/onboarding', testid: 'quick-onboarding' },
    ],
  },
  {
    key: 'visuals',
    label: 'Visuals',
    Icon: ImageIcon,
    accent: 'amber',
    blurb: 'From boards to frames — storyboarding, images, multimodal cinema.',
    tiles: [
      { key: 'pictureboardus', name: 'PictureBoardus',     sub: 'AI storyboard frames',      Icon: ImageIcon, route: '/creator/storyboard', testid: 'tile-pictureboardus' },
      { key: 'enhance',        name: 'Enhancement System', sub: 'Upscale to 5K Cinema',      Icon: Sparkle, route: '/creator/enhance', testid: 'tile-enhance' },
      { key: 'pictureme',      name: 'PictureMe',          sub: 'Image & graphics',          Icon: Wand2, route: '/creator/picture-me', testid: 'picture-me-nav-btn' },
      { key: 'director',       name: 'Director Studio',    sub: 'Multimodal cinema',         Icon: Camera, route: '/creator/director', testid: 'director-studio-nav-btn' },
      { key: 'omnianime',      name: 'OmniAnime Studio',   sub: 'Autonomous anime OS',       Icon: Sparkles, route: '/creator/omnianime', testid: 'omnianime-studio-nav-btn' },
    ],
  },
  {
    key: 'production',
    label: 'Production',
    Icon: Sparkles,
    accent: 'violet',
    blurb: 'Virtual filming — scene generation, motion, continuity, long-form.',
    tiles: [
      { key: 'creatorone', name: 'CreatorOne Production', sub: 'Video generation engine',  Icon: Sparkles, route: '/creator/fusion', testid: 'creator-one-nav-btn' },
      { key: 'pipeline',   name: 'Pipeline Studio',       sub: 'Chain & orchestrate',      Icon: Cpu, route: '/creator/pipeline', testid: 'pipeline-nav-btn' },
      { key: 'moviemode',  name: 'Movie Mode',            sub: 'Long-form videos',         Icon: Film, route: '/creator/moviemode', testid: 'moviemode-nav-btn' },
      { key: 'reality',    name: 'Reality Show',          sub: 'AI drama maker',           Icon: Tv, route: '/creator/reality-show', testid: 'quick-reality-show' },
      { key: 'ai-tools',   name: 'AI Tools',              sub: 'Utility toolkit',          Icon: Wand2, route: '/creator/ai-tools', testid: 'quick-ai-tools' },
      { key: 'season',     name: 'Season Maker',          sub: 'Episodic planning',        Icon: FolderOpen, route: '/creator/season-maker', testid: 'season-maker-nav-btn' },
    ],
  },
  {
    key: 'finish',
    label: 'Finish',
    Icon: Scissors,
    accent: 'emerald',
    blurb: 'Edit · color · subtitles · export — the final mile.',
    tiles: [
      { key: 'easyedit',     name: 'EasyEdit',         sub: 'Post production',          Icon: Scissors, route: '/creator/easyedit', testid: 'easyedit-nav-btn' },
      { key: 'subtitles',    name: 'Subtitle Editor',  sub: 'Captions · timing',        Icon: Scroll, route: '/creator/subtitle-editor' },
      { key: 'export',       name: 'Export Center',    sub: 'Final delivery',           Icon: Download, route: '/creator/export', testid: 'export-btn' },
      { key: 'preview',      name: 'Workflow Preview', sub: 'Review before publish',    Icon: Clock, route: '/creator/preview' },
    ],
  },
  {
    key: 'distribution',
    label: 'Distribution',
    Icon: Tv,
    accent: 'rose',
    blurb: 'FlixSyncTV · CineVerse · live · monetization · awards.',
    tiles: [
      { key: 'flixsync',    name: 'FlixSyncTV',         sub: 'Stream library',           Icon: Tv, route: '/flixsync', testid: 'view-flixsync-btn' },
      { key: 'cineverse',   name: 'FlixSync CineVerse', sub: 'Virtual cinema plaza',     Icon: Film, route: '/cineverse' },
      { key: 'live',        name: 'Go Live',            sub: 'Live streaming',           Icon: Radio, route: '/creator/live', testid: 'quick-live' },
      { key: 'indie',       name: 'Indie Film Upload',  sub: 'Submit · analyze',         Icon: Clapperboard, route: '/creator/indie-film-upload', testid: 'quick-indie-film' },
      { key: 'awards',      name: 'Awards & Boosts',    sub: 'Track recognition',        Icon: TrendingUp, route: '/creator/awards', testid: 'awards-btn' },
      { key: 'monetize',    name: 'Monetization',       sub: 'Revenue dashboard',        Icon: Megaphone, route: '/creator/monetization', testid: 'quick-revenue' },
      { key: 'policy',      name: 'Content Policy',     sub: 'FS-AICCS-12.9',            Icon: Shield, route: '/content-policy', testid: 'quick-content-policy' },
      { key: 'security',    name: 'Security Monitor',   sub: 'Live defense',             Icon: Shield, route: '/creator/security-monitoring', testid: 'quick-security-monitoring' },
    ],
  },
];

const ACCENT_BORDER = {
  cyan:     'border-cyan-500/30 hover:border-cyan-400/70 hover:shadow-[0_0_30px_-12px_rgba(34,211,238,0.5)]',
  fuchsia:  'border-fuchsia-500/30 hover:border-fuchsia-400/70 hover:shadow-[0_0_30px_-12px_rgba(217,70,239,0.5)]',
  amber:    'border-amber-500/30 hover:border-amber-400/70 hover:shadow-[0_0_30px_-12px_rgba(245,158,11,0.5)]',
  violet:   'border-violet-500/30 hover:border-violet-400/70 hover:shadow-[0_0_30px_-12px_rgba(139,92,246,0.5)]',
  emerald:  'border-emerald-500/30 hover:border-emerald-400/70 hover:shadow-[0_0_30px_-12px_rgba(16,185,129,0.5)]',
  rose:     'border-rose-500/30 hover:border-rose-400/70 hover:shadow-[0_0_30px_-12px_rgba(244,63,94,0.5)]',
};

const ACCENT_GLOW = {
  cyan:    'from-cyan-500/15 to-blue-600/10',
  fuchsia: 'from-fuchsia-500/15 to-purple-600/10',
  amber:   'from-amber-500/15 to-orange-600/10',
  violet:  'from-violet-500/15 to-indigo-600/10',
  emerald: 'from-emerald-500/15 to-teal-600/10',
  rose:    'from-rose-500/15 to-pink-600/10',
};

const ACCENT_TEXT = {
  cyan: 'text-cyan-300', fuchsia: 'text-fuchsia-300', amber: 'text-amber-300',
  violet: 'text-violet-300', emerald: 'text-emerald-300', rose: 'text-rose-300',
};

// ─────────────────────────────────────────────────────────────────────────
// Sub-components
// ─────────────────────────────────────────────────────────────────────────

const PipelineNode = ({ node, idx, isLast, onClick }) => {
  const { Icon, label, comingSoon } = node;
  const interactive = !!node.route && !comingSoon;
  return (
    <div className="flex items-center shrink-0" style={{ animation: `cosFadeRight 0.45s ease both`, animationDelay: `${idx * 50}ms` }}>
      <button
        type="button"
        onClick={() => onClick(node)}
        disabled={!interactive}
        className={`group flex flex-col items-center gap-2 px-3 py-2 rounded-xl transition-all ${
          interactive
            ? 'hover:bg-cyan-500/10 cursor-pointer'
            : 'cursor-default opacity-80'
        }`}
        data-testid={`pipeline-node-${node.key}`}
      >
        <div className={`relative w-12 h-12 rounded-lg border flex items-center justify-center transition-colors ${
          interactive
            ? 'border-cyan-500/40 bg-slate-900/70 group-hover:border-cyan-400/80 group-hover:shadow-[0_0_25px_-8px_rgba(34,211,238,0.6)]'
            : 'border-slate-800 bg-slate-900/40'
        }`}>
          <Icon className={`w-5 h-5 ${interactive ? 'text-cyan-300' : 'text-gray-500'}`} />
          {comingSoon && (
            <span className="absolute -top-1.5 -right-1.5 text-[8px] bg-amber-500/90 text-black px-1 py-px rounded-full font-bold">soon</span>
          )}
        </div>
        <div className="text-[10px] text-center font-medium text-gray-300 max-w-[88px] leading-tight">
          {label}
        </div>
      </button>
      {!isLast && <ChevronRight className="w-3.5 h-3.5 text-slate-700 mx-0.5 shrink-0" />}
    </div>
  );
};

const ToolTile = ({ tile, accent, onClick }) => {
  const { Icon, name, sub, comingSoon } = tile;
  return (
    <button
      type="button"
      onClick={() => onClick(tile)}
      className={`group relative text-left rounded-xl border bg-slate-900/40 backdrop-blur p-4 transition-all ${ACCENT_BORDER[accent]} ${
        comingSoon ? 'opacity-75' : ''
      }`}
      data-testid={tile.testid || `tile-${tile.key}`}
    >
      <div className={`absolute inset-0 rounded-xl bg-gradient-to-br ${ACCENT_GLOW[accent]} opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none`} />
      <div className="relative flex items-start justify-between mb-3">
        <div className={`p-2 rounded-lg bg-gradient-to-br ${ACCENT_GLOW[accent]} border border-slate-800`}>
          <Icon className={`w-5 h-5 ${ACCENT_TEXT[accent]}`} />
        </div>
        {comingSoon ? (
          <Badge variant="outline" className="text-[10px] border-amber-500/40 text-amber-300 bg-amber-500/10">Soon</Badge>
        ) : (
          <ArrowRight className={`w-4 h-4 ${ACCENT_TEXT[accent]} opacity-0 group-hover:opacity-100 transition-opacity`} />
        )}
      </div>
      <div className="relative">
        <div className="font-semibold text-white text-sm">{name}</div>
        <div className="text-[11px] text-gray-400 mt-0.5">{sub}</div>
      </div>
    </button>
  );
};

const SectionBlock = ({ section, onTileClick }) => {
  const { Icon, label, blurb, accent, tiles } = section;
  return (
    <section className="space-y-4" data-testid={`section-${section.key}`} style={{ animation: 'cosFadeUp 0.5s ease both' }}>
      <div className="flex items-end justify-between gap-4 flex-wrap">
        <div className="flex items-center gap-3">
          <div className={`p-2.5 rounded-xl bg-gradient-to-br ${ACCENT_GLOW[accent]} border border-slate-800`}>
            <Icon className={`w-5 h-5 ${ACCENT_TEXT[accent]}`} />
          </div>
          <div>
            <h2 className="text-xl font-bold text-white tracking-tight">{label}</h2>
            <p className="text-xs text-gray-400">{blurb}</p>
          </div>
        </div>
        <Badge variant="outline" className="text-[10px] border-slate-800 text-gray-500">
          {tiles.length} tools
        </Badge>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
        {tiles.map((t) => <ToolTile key={t.key} tile={t} accent={accent} onClick={onTileClick} />)}
      </div>
    </section>
  );
};

// ─────────────────────────────────────────────────────────────────────────
// Main
// ─────────────────────────────────────────────────────────────────────────

const CreatorDashboard = () => {
  const { user, logout, api } = useAuth();
  const navigate = useNavigate();
  const [projects, setProjects] = useState([]);
  const [showNewProject, setShowNewProject] = useState(false);
  const [newProject, setNewProject] = useState({ title: '', description: '' });
  const [showAutoPilot, setShowAutoPilot] = useState(false);

  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    try {
      const res = await api.get('/creator/projects');
      setProjects(res.data || []);
    } catch (err) {
      if (err.response?.status !== 401 && err.response?.status !== 404) {
        console.error('Failed to load projects:', err);
      }
      setProjects([]);
    }
  };

  const handleCreateProject = async (e) => {
    e.preventDefault();
    try {
      await api.post('/creator/projects', newProject);
      toast.success('Project created!');
      setShowNewProject(false);
      setNewProject({ title: '', description: '' });
      loadProjects();
    } catch (err) {
      toast.error('Failed to create project');
    }
  };

  const handleTileClick = (tile) => {
    if (tile.comingSoon || !tile.route) {
      toast.info(`${tile.name} — coming soon to Creator One Cinema Studios.`);
      return;
    }
    navigate(tile.route);
  };

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="creator-cinema-studios-page">
      <style>{`
        @keyframes cosFadeUp { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }
        @keyframes cosFadeRight { from { opacity: 0; transform: translateX(-12px); } to { opacity: 1; transform: translateX(0); } }
        @keyframes cosGlow { 0%,100% { opacity: 0.35; } 50% { opacity: 0.6; } }
      `}</style>

      {/* Ambient lighting */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[1100px] h-[500px] rounded-full bg-fuchsia-600/10 blur-3xl" style={{ animation: 'cosGlow 7s ease-in-out infinite' }} />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[700px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" />

      {/* ── Header ── */}
      <header className="relative z-10 border-b border-slate-900 bg-slate-950/60 backdrop-blur" data-testid="cinema-header">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center flex-wrap gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-gradient-to-br from-fuchsia-500/20 to-cyan-500/20 border border-cyan-500/30">
              <Clapperboard className="w-5 h-5 text-cyan-300" />
            </div>
            <div className="leading-tight">
              <div className="text-base font-black bg-gradient-to-r from-cyan-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
                Creator One Cinema Studios
              </div>
              <div className="text-[10px] uppercase tracking-[0.18em] text-gray-500">Web-based AI cinema production</div>
            </div>
          </div>
          <div className="flex items-center gap-1 flex-wrap">
            <Button variant="ghost" size="sm" onClick={() => navigate('/')} data-testid="home-btn">
              <Film className="w-4 h-4 mr-1" /> Home
            </Button>
            <Button variant="ghost" size="sm" onClick={() => navigate('/flixsync')} data-testid="view-flixsync-btn">
              <Tv className="w-4 h-4 mr-1" /> FlixSyncTV
            </Button>
            <Button variant="ghost" size="sm" onClick={() => navigate('/cineverse')}>
              <Film className="w-4 h-4 mr-1" /> CineVerse
            </Button>
            <Button variant="ghost" size="sm" onClick={() => navigate('/account')} data-testid="account-btn">
              <User className="w-4 h-4 mr-1" /> Account
            </Button>
            <Button variant="ghost" size="sm" onClick={logout} data-testid="logout-btn">
              <LogOut className="w-4 h-4 mr-1" /> Logout
            </Button>
          </div>
        </div>
      </header>

      <main className="relative z-10 max-w-7xl mx-auto px-6 py-10 space-y-12">
        {/* ── Hero ── */}
        <div style={{ animation: 'cosFadeUp 0.5s ease both' }}>
          <div className="flex items-center justify-between flex-wrap gap-4 mb-3">
            <div>
              <p className="text-xs uppercase tracking-[0.25em] text-cyan-300 mb-2">Welcome back, {user?.email?.split('@')[0] || 'Director'}</p>
              <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-cyan-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
                Build a film.<br />End to end.
              </h1>
              <p className="text-gray-400 mt-3 text-sm md:text-base max-w-2xl">
                Script analysis · digital casting · cinematic direction · storyboard · production · post · delivery. A unified pipeline from idea to FlixSyncTV.
              </p>
            </div>
            <Button
              onClick={() => setShowNewProject(true)}
              className="bg-gradient-to-r from-fuchsia-600 to-cyan-500 hover:opacity-90 font-semibold shadow-[0_0_40px_-10px_rgba(217,70,239,0.55)]"
              data-testid="quick-new-project"
            >
              <Plus className="w-4 h-4 mr-2" /> New Production
            </Button>
          </div>
        </div>

        {/* ── Studio Workspace — 3-pane Cinema Studios wireframe ── */}
        <section
          className="rounded-2xl border border-cyan-500/30 bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 backdrop-blur p-5 shadow-[0_0_60px_-20px_rgba(34,211,238,0.4)]"
          data-testid="studio-workspace-wireframe"
        >
          <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
            <div className="flex items-center gap-2">
              <Clapperboard className="w-4 h-4 text-cyan-300" />
              <h2 className="text-sm font-semibold uppercase tracking-wider text-cyan-300">Studio Workspace</h2>
            </div>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setShowAutoPilot(true)}
                className="border-cyan-500/40 hover:border-cyan-400 text-cyan-200 h-8"
                data-testid="auto-pilot-btn"
              >
                <Wand2 className="w-3.5 h-3.5 mr-1.5" />
                Auto-Pilot · 10 stages
              </Button>
              <Button
                size="sm"
                onClick={() => navigate('/creator/studio')}
                className="bg-gradient-to-r from-cyan-600 to-fuchsia-600 hover:from-cyan-500 hover:to-fuchsia-500 h-8"
                data-testid="open-studio-btn"
              >
                <Sparkle className="w-3.5 h-3.5 mr-1.5" />
                Open Studio
              </Button>
            </div>
          </div>

          {/* Title bar */}
          <button
            type="button"
            onClick={() => navigate('/creator/studio')}
            className="block w-full bg-slate-900/70 border border-slate-800 rounded-t-xl px-4 py-2.5 text-center hover:bg-slate-900 transition-colors"
            data-testid="studio-title-bar"
          >
            <span className="text-sm font-black tracking-wide bg-gradient-to-r from-cyan-300 via-white to-fuchsia-300 bg-clip-text text-transparent">
              Creator One Cinema Studios
            </span>
          </button>

          {/* 3 panes */}
          <div className="grid grid-cols-1 md:grid-cols-3 border-x border-slate-800 divide-y md:divide-y-0 md:divide-x divide-slate-800">
            <button
              type="button"
              onClick={() => navigate('/creator/studio')}
              className="group p-5 text-left hover:bg-fuchsia-500/5 transition-colors"
              data-testid="studio-pane-cast"
            >
              <Users className="w-5 h-5 text-fuchsia-300 mb-3 group-hover:scale-110 transition-transform" />
              <div className="text-xs uppercase tracking-wider text-gray-400 mb-1">Cast</div>
              <div className="text-base font-bold text-white">CinemaAIcast Panel</div>
              <div className="text-[11px] text-gray-500 mt-1">Archetype matching · chemistry · scoring</div>
            </button>

            <button
              type="button"
              onClick={() => navigate('/creator/studio')}
              className="group p-5 text-left hover:bg-amber-500/5 transition-colors"
              data-testid="studio-pane-storyboard"
            >
              <ImageIcon className="w-5 h-5 text-amber-300 mb-3 group-hover:scale-110 transition-transform" />
              <div className="text-xs uppercase tracking-wider text-gray-400 mb-1">Storyboard</div>
              <div className="text-base font-bold text-white">PictureBoardus Workspace</div>
              <div className="text-[11px] text-gray-500 mt-1">Frame · shot · camera · lens</div>
            </button>

            <button
              type="button"
              onClick={() => navigate('/creator/studio')}
              className="group p-5 text-left hover:bg-violet-500/5 transition-colors"
              data-testid="studio-pane-preview"
            >
              <Eye className="w-5 h-5 text-violet-300 mb-3 group-hover:scale-110 transition-transform" />
              <div className="text-xs uppercase tracking-wider text-gray-400 mb-1">Preview</div>
              <div className="text-base font-bold text-white">CreatorOne Preview Window</div>
              <div className="text-[11px] text-gray-500 mt-1">Render · review · iterate</div>
            </button>
          </div>

          {/* Bottom toolbar */}
          <div className="bg-slate-900/70 border border-slate-800 rounded-b-xl px-2 py-2.5 grid grid-cols-3 divide-x divide-slate-800">
            <button
              type="button"
              onClick={() => navigate('/creator/studio')}
              className="flex items-center justify-center gap-2 text-xs text-gray-300 hover:text-cyan-300 transition-colors py-1"
              data-testid="studio-toolbar-cinematics"
            >
              <Camera className="w-3.5 h-3.5" /> Cinematics
            </button>
            <button
              type="button"
              onClick={() => navigate('/creator/studio')}
              className="flex items-center justify-center gap-2 text-xs text-gray-300 hover:text-emerald-300 transition-colors py-1"
              data-testid="studio-toolbar-audio"
            >
              <Music className="w-3.5 h-3.5" /> Audio
            </button>
            <button
              type="button"
              onClick={() => navigate('/creator/studio')}
              className="flex items-center justify-center gap-2 text-xs text-gray-300 hover:text-rose-300 transition-colors py-1"
              data-testid="studio-toolbar-effects"
            >
              <Zap className="w-3.5 h-3.5" /> Effects
            </button>
          </div>
        </section>

        {/* ── Master Pipeline ── */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-5" data-testid="master-pipeline">
          <div className="flex items-center justify-between flex-wrap gap-2 mb-4">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300">Master Pipeline</h2>
            <p className="text-[10px] text-gray-500">click any node to jump to that stage</p>
          </div>
          <div className="overflow-x-auto -mx-2 px-2">
            <div className="flex items-start gap-1 min-w-max pb-2">
              {PIPELINE.map((n, i) => (
                <PipelineNode
                  key={n.key}
                  node={n}
                  idx={i}
                  isLast={i === PIPELINE.length - 1}
                  onClick={(node) => {
                    if (node.comingSoon || !node.route) {
                      toast.info(`${node.label} — coming soon.`);
                      return;
                    }
                    navigate(node.route);
                  }}
                />
              ))}
            </div>
          </div>
        </section>

        {/* ── Six canonical sections ── */}
        {SECTIONS.map((s) => <SectionBlock key={s.key} section={s} onTileClick={handleTileClick} />)}

        {/* ── Projects ── */}
        <section className="space-y-5" data-testid="projects-section">
          <div className="flex justify-between items-end flex-wrap gap-3">
            <div>
              <h2 className="text-2xl font-bold text-white tracking-tight">My Productions</h2>
              <p className="text-xs text-gray-400">Manage your cinematic projects.</p>
            </div>
            <Button
              onClick={() => setShowNewProject(true)}
              className="bg-gradient-to-r from-fuchsia-600 to-cyan-500 hover:opacity-90"
              data-testid="new-project-btn"
            >
              <Plus className="w-4 h-4 mr-2" /> New Project
            </Button>
          </div>

          {projects.length === 0 ? (
            <div className="text-center py-16 rounded-2xl border border-dashed border-slate-800 bg-slate-900/20" data-testid="empty-projects">
              <FolderOpen className="w-16 h-16 text-gray-600 mx-auto mb-3" />
              <h3 className="text-xl font-semibold text-gray-300 mb-1">No productions yet</h3>
              <p className="text-gray-500 text-sm mb-5">Create your first project to get started</p>
              <Button
                onClick={() => setShowNewProject(true)}
                className="bg-gradient-to-r from-fuchsia-600 to-cyan-500 hover:opacity-90"
                data-testid="create-first-project-btn"
              >
                <Plus className="w-4 h-4 mr-2" /> Create Project
              </Button>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4" data-testid="projects-grid">
              {projects.map((project) => (
                <button
                  key={project.id}
                  type="button"
                  className="group text-left rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur p-4 hover:border-cyan-500/50 hover:shadow-[0_0_30px_-12px_rgba(34,211,238,0.5)] transition-all"
                  onClick={() => navigate(`/creator/project/${project.id}`)}
                  data-testid={`project-card-${project.id}`}
                >
                  <div className="aspect-video bg-gradient-to-br from-fuchsia-900/30 via-slate-900 to-cyan-900/30 rounded-lg mb-3 flex items-center justify-center border border-slate-800">
                    <Film className="w-10 h-10 text-cyan-300/70" />
                  </div>
                  <h3 className="text-base font-semibold text-white mb-1 truncate">{project.title}</h3>
                  <p className="text-gray-400 text-xs mb-3 line-clamp-2">{project.description}</p>
                  <Badge
                    variant="outline"
                    className={`text-[10px] ${
                      project.status === 'published'
                        ? 'border-emerald-500/40 text-emerald-300 bg-emerald-500/10'
                        : 'border-slate-700 text-gray-400'
                    }`}
                  >
                    {project.status === 'published' ? 'Published' : 'Private'}
                  </Badge>
                </button>
              ))}
            </div>
          )}
        </section>
      </main>

      {/* ── New Project Modal (unchanged behaviour) ── */}
      <Dialog open={showNewProject} onOpenChange={setShowNewProject}>
        <DialogContent className="bg-slate-900 border-slate-700" data-testid="new-project-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">Create New Production</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreateProject} className="space-y-4">
            <div>
              <Label htmlFor="title" className="text-gray-300">Project Title</Label>
              <Input
                id="title"
                placeholder="My Awesome Series"
                value={newProject.title}
                onChange={(e) => setNewProject({ ...newProject, title: e.target.value })}
                className="bg-slate-800 border-slate-700 text-white"
                required
                data-testid="project-title-input"
              />
            </div>
            <div>
              <Label htmlFor="description" className="text-gray-300">Description</Label>
              <Textarea
                id="description"
                placeholder="Describe your production..."
                value={newProject.description}
                onChange={(e) => setNewProject({ ...newProject, description: e.target.value })}
                className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
                data-testid="project-description-input"
              />
            </div>
            <Button type="submit" className="w-full bg-gradient-to-r from-fuchsia-600 to-cyan-500 hover:opacity-90" data-testid="create-project-submit-btn">
              Create Project
            </Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Auto-Pilot Orchestrator */}
      <AutoPilotModal open={showAutoPilot} onOpenChange={setShowAutoPilot} />
    </div>
  );
};

export default CreatorDashboard;
