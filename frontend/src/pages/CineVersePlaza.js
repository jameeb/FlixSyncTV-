import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import {
  Mountain, Zap, Sparkles, Theater, Ghost, Smile, Palette, Film, BookOpen,
  Crown, ArrowLeft, Users, Armchair, Lock, Play
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({ baseURL: API });
api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem('token');
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

export const THEATER_ICONS = {
  Mountain, Zap, Sparkles, Theater, Ghost, Smile, Palette, Film, BookOpen, Crown,
};

const TheaterCard = ({ theater, index, onEnter }) => {
  const Icon = THEATER_ICONS[theater.icon] || Film;
  const locked = !theater.accessible;
  return (
    <button
      onClick={() => onEnter(theater)}
      className={`group relative text-left rounded-2xl overflow-hidden border transition-all duration-300
        ${locked
          ? 'border-yellow-700/40 hover:border-yellow-500/70'
          : 'border-slate-800 hover:border-cyan-400/60 hover:shadow-[0_0_40px_-8px_rgba(34,211,238,0.35)]'}
        bg-slate-900/60 backdrop-blur-md hover:-translate-y-1`}
      style={{ animation: `cvFadeUp 0.5s ease both`, animationDelay: `${index * 70}ms` }}
      data-testid={`theater-card-${theater.slug}`}
    >
      {/* Marquee */}
      <div className={`relative h-36 bg-gradient-to-br ${theater.color_theme} flex items-center justify-center`}>
        <div className="absolute inset-0 opacity-30" style={{ backgroundImage: 'radial-gradient(circle at 30% 20%, rgba(255,255,255,0.25), transparent 50%)' }} />
        <Icon className="w-14 h-14 text-white/80 drop-shadow-[0_0_18px_rgba(255,255,255,0.5)] group-hover:scale-110 transition-transform duration-300" />
        {theater.premium_exclusive && (
          <Badge className="absolute top-3 right-3 bg-yellow-500/90 text-black border-0">
            <Crown className="w-3 h-3 mr-1" /> Premium
          </Badge>
        )}
        {theater.motion_seats && (
          <Badge className="absolute top-3 left-3 bg-black/50 text-cyan-300 border border-cyan-500/40 backdrop-blur">
            <Armchair className="w-3 h-3 mr-1" /> Motion Seats
          </Badge>
        )}
      </div>
      {/* Info */}
      <div className="p-4 space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="font-bold text-lg text-white">{theater.name}</h3>
          {locked ? (
            <Lock className="w-4 h-4 text-yellow-500" data-testid={`theater-locked-${theater.slug}`} />
          ) : (
            <span className="flex items-center gap-1 text-xs text-gray-400">
              <Users className="w-3 h-3" /> {theater.viewer_count}
            </span>
          )}
        </div>
        <p className="text-xs text-gray-400 line-clamp-2">{theater.description}</p>
        {theater.now_playing && (
          <div className="flex items-center gap-2 pt-1 text-xs text-cyan-300">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-500 opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-red-500" />
            </span>
            <Play className="w-3 h-3" />
            <span className="truncate font-medium">{theater.now_playing}</span>
          </div>
        )}
      </div>
    </button>
  );
};

export default function CineVersePlaza() {
  const navigate = useNavigate();
  const [theaters, setTheaters] = useState([]);
  const [isPremium, setIsPremium] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/api/cineverse/theaters')
      .then((res) => {
        setTheaters(res.data.theaters || []);
        setIsPremium(!!res.data.is_premium_user);
      })
      .catch(() => toast.error('Failed to load CineVerse theaters'))
      .finally(() => setLoading(false));
  }, []);

  const handleEnter = (theater) => {
    if (!theater.accessible) {
      toast.warning(`${theater.name} is reserved for FlixSyncTV Premium subscribers.`);
      navigate('/subscribe');
      return;
    }
    navigate(`/cineverse/${theater.slug}`);
  };

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid="cineverse-plaza-page">
      <style>{`
        @keyframes cvFadeUp { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
        @keyframes cvGlow { 0%,100% { opacity: 0.35; } 50% { opacity: 0.65; } }
      `}</style>
      {/* Ambient lobby glow */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[900px] h-[500px] rounded-full bg-cyan-500/10 blur-3xl" style={{ animation: 'cvGlow 6s ease-in-out infinite' }} />
      <div className="pointer-events-none absolute bottom-0 right-0 w-[600px] h-[400px] rounded-full bg-purple-600/10 blur-3xl" />

      <div className="relative z-10 max-w-7xl mx-auto px-6 py-10">
        {/* Header */}
        <div className="flex items-center justify-between flex-wrap gap-4 mb-3">
          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => navigate('/')} data-testid="cineverse-back-btn">
              <ArrowLeft className="w-4 h-4 mr-2" /> Home
            </Button>
          </div>
          {isPremium ? (
            <Badge className="bg-yellow-500/20 text-yellow-300 border border-yellow-500/40" data-testid="plaza-premium-badge">
              <Crown className="w-3 h-3 mr-1" /> Premium Access
            </Badge>
          ) : (
            <Button
              size="sm"
              onClick={() => navigate('/subscribe')}
              className="bg-gradient-to-r from-yellow-500 to-amber-600 text-black hover:opacity-90 rounded-full"
              data-testid="plaza-upgrade-btn"
            >
              <Crown className="w-3 h-3 mr-1" /> Unlock Prestige
            </Button>
          )}
        </div>

        <div className="mb-10" style={{ animation: 'cvFadeUp 0.5s ease both' }}>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight bg-gradient-to-r from-cyan-300 via-white to-purple-300 bg-clip-text text-transparent">
            FlixSync CineVerse
          </h1>
          <p className="text-gray-400 mt-2 text-sm md:text-base max-w-2xl">
            The Virtual Cinema Plaza. 10 themed theaters · synchronized playback · 21:9 cinematic format.
            Walk in, sit down — the show is already rolling.
          </p>
        </div>

        {loading ? (
          <div className="text-gray-400" data-testid="plaza-loading">Opening the plaza…</div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
            {theaters.map((t, i) => (
              <TheaterCard key={t.slug} theater={t} index={i} onEnter={handleEnter} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
