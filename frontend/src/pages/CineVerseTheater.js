import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import axios from 'axios';
import { withSession } from '@/lib/session';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import {
  ArrowLeft, Users, Crown, Volume2, VolumeX, Armchair, Radio, Lock, Film
} from 'lucide-react';
import { THEATER_ICONS } from '@/pages/CineVersePlaza';
import { openInteractive } from '@/lib/interactive3d';

const API = process.env.REACT_APP_BACKEND_URL;
const api = withSession(axios.create({ baseURL: API }));
api.interceptors.request.use((cfg) => {
  return cfg;
});

const SYNC_INTERVAL_MS = 10000;
const DRIFT_TOLERANCE_S = 4;

const PremiumGate = ({ detail, navigate }) => (
  <div className="min-h-screen bg-[#05060f] text-white flex items-center justify-center p-6" data-testid="theater-premium-gate">
    <div className="max-w-md text-center space-y-5 bg-slate-900/60 backdrop-blur-md border border-yellow-700/40 rounded-2xl p-10">
      <Lock className="w-12 h-12 text-yellow-500 mx-auto" />
      <h2 className="text-2xl font-bold">Premium Theater</h2>
      <p className="text-gray-400 text-sm">{detail?.message || 'This theater is reserved for FlixSyncTV Premium subscribers.'}</p>
      <div className="flex gap-3 justify-center">
        <Button variant="outline" onClick={() => navigate('/cineverse')} data-testid="gate-back-btn">
          <ArrowLeft className="w-4 h-4 mr-2" /> Plaza
        </Button>
        <Button
          onClick={() => navigate('/subscribe')}
          className="bg-gradient-to-r from-yellow-500 to-amber-600 text-black hover:opacity-90"
          data-testid="gate-upgrade-btn"
        >
          <Crown className="w-4 h-4 mr-2" /> Upgrade to Premium
        </Button>
      </div>
    </div>
  </div>
);

const QueueStrip = ({ queue, nowPlayingId }) => (
  <div className="space-y-2" data-testid="theater-queue">
    <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider">Tonight&apos;s Program</h3>
    <div className="flex gap-3 overflow-x-auto pb-2">
      {queue.map((c) => (
        <div
          key={c.id}
          className={`min-w-[200px] rounded-xl border p-3 backdrop-blur transition-colors
            ${c.id === nowPlayingId ? 'border-cyan-400/60 bg-cyan-500/10' : 'border-slate-800 bg-slate-900/50'}`}
          data-testid={`queue-item-${c.id}`}
        >
          <div className="flex items-center gap-2 mb-1">
            {c.id === nowPlayingId && (
              <span className="relative flex h-2 w-2 shrink-0">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-500 opacity-75" />
                <span className="relative inline-flex rounded-full h-2 w-2 bg-red-500" />
              </span>
            )}
            <span className="font-semibold text-sm truncate">{c.title}</span>
          </div>
          <p className="text-xs text-gray-500 line-clamp-2">{c.description}</p>
          <div className="flex gap-1 mt-2">
            {c.is_hd && <Badge variant="outline" className="text-[10px] border-cyan-500/40 text-cyan-300">HD</Badge>}
            <Badge variant="outline" className="text-[10px] border-slate-700 text-gray-400">
              {Math.ceil(c.duration_seconds / 60)} min
            </Badge>
          </div>
        </div>
      ))}
    </div>
  </div>
);

export default function CineVerseTheater() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const currentContentIdRef = useRef(null);
  const [theater, setTheater] = useState(null);
  const [queue, setQueue] = useState([]);
  const [sync, setSync] = useState(null);
  const [gateDetail, setGateDetail] = useState(null);
  const [muted, setMuted] = useState(true);
  const [loading, setLoading] = useState(true);

  const applySync = useCallback((s) => {
    setSync(s);
    const v = videoRef.current;
    if (!v || !s?.now_playing) return;
    if (currentContentIdRef.current !== s.now_playing.id) {
      // New content — React will remount the <video> via key={id}; just remember and seek when ready.
      currentContentIdRef.current = s.now_playing.id;
      const seekTo = s.position_seconds || 0;
      const onLoaded = () => { try { v.currentTime = seekTo; v.play().catch(() => {}); } catch (_e) { /* noop */ } };
      v.addEventListener('loadedmetadata', onLoaded, { once: true });
    } else if (Math.abs(v.currentTime - s.position_seconds) > DRIFT_TOLERANCE_S) {
      v.currentTime = s.position_seconds;
    }
  }, []);

  // Load theater + join/leave + poll sync
  useEffect(() => {
    let pollId;
    let joined = false;
    api.get(`/api/cineverse/theaters/${slug}`)
      .then((res) => {
        setTheater(res.data.theater);
        setQueue(res.data.queue || []);
        applySync(res.data.sync);
        return api.post(`/api/cineverse/theaters/${slug}/join`);
      })
      .then((res) => {
        joined = true;
        if (res?.data) setSync((prev) => prev ? { ...prev, viewer_count: res.data.viewer_count } : prev);
        pollId = setInterval(() => {
          api.get(`/api/cineverse/theaters/${slug}/sync`).then((r) => applySync(r.data)).catch(() => {});
        }, SYNC_INTERVAL_MS);
      })
      .catch((err) => {
        if (err.response?.status === 402) {
          setGateDetail(err.response.data?.detail);
        } else if (err.response?.status === 404) {
          toast.error('Theater not found');
          navigate('/cineverse');
        } else {
          toast.error('Failed to enter theater');
        }
      })
      .finally(() => setLoading(false));

    return () => {
      if (pollId) clearInterval(pollId);
      if (joined) api.post(`/api/cineverse/theaters/${slug}/leave`).catch(() => {});
    };
  }, [slug, applySync, navigate]);

  if (gateDetail) return <PremiumGate detail={gateDetail} navigate={navigate} />;
  if (loading || !theater) {
    return (
      <div className="min-h-screen bg-[#05060f] text-white flex items-center justify-center" data-testid="theater-loading">
        <div className="text-gray-400 animate-pulse">Dimming the lights…</div>
      </div>
    );
  }

  const Icon = THEATER_ICONS[theater.icon] || Film;
  const nowPlaying = sync?.now_playing;

  return (
    <div className="min-h-screen bg-[#05060f] text-white relative overflow-hidden" data-testid={`cineverse-theater-page-${slug}`}>
      {/* Themed ambient glow */}
      <div className={`pointer-events-none absolute -top-32 left-1/2 -translate-x-1/2 w-[1000px] h-[400px] rounded-full bg-gradient-to-br ${theater.color_theme} opacity-20 blur-3xl`} />

      <div className="relative z-10 max-w-6xl mx-auto px-4 md:px-6 py-6 space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => navigate('/cineverse')} data-testid="theater-back-btn">
              <ArrowLeft className="w-4 h-4 mr-2" /> Plaza
            </Button>
            <Icon className="w-7 h-7 text-white/80" />
            <div>
              <h1 className="text-xl md:text-2xl font-bold leading-tight">{theater.name}</h1>
              <p className="text-xs text-gray-400">{theater.description}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {theater.motion_seats && (
              <Badge className="bg-black/50 text-cyan-300 border border-cyan-500/40">
                <Armchair className="w-3 h-3 mr-1" /> Motion Seats
              </Badge>
            )}
            <Badge className="bg-slate-900/80 text-gray-200 border border-slate-700" data-testid="theater-viewer-count">
              <Users className="w-3 h-3 mr-1" /> {sync?.viewer_count ?? 0} watching
            </Badge>
            <Badge className="bg-red-500/15 text-red-400 border border-red-500/40">
              <Radio className="w-3 h-3 mr-1 animate-pulse" /> LIVE SYNC
            </Badge>
          </div>
        </div>

        {/* 21:9 Screen */}
        <div className="relative rounded-2xl overflow-hidden border border-slate-800 shadow-[0_0_80px_-20px_rgba(34,211,238,0.25)] bg-black">
          <div className="aspect-[21/9] w-full bg-black flex items-center justify-center">
            {nowPlaying ? (
              <video
                ref={videoRef}
                key={nowPlaying.id}
                src={nowPlaying.video_url}
                className="w-full h-full object-contain"
                autoPlay
                muted={muted}
                playsInline
                data-testid="theater-video-player"
              />
            ) : (
              <div className="text-gray-500 text-sm">The screen is dark. Check back soon.</div>
            )}
          </div>
          {/* Screen overlay controls */}
          <div className="absolute bottom-0 inset-x-0 p-4 bg-gradient-to-t from-black/90 to-transparent flex items-end justify-between">
            <div>
              {nowPlaying && (
                <>
                  <div className="font-bold text-lg" data-testid="theater-now-playing-title">{nowPlaying.title}</div>
                  <div className="text-xs text-gray-400 max-w-xl line-clamp-1">{nowPlaying.description}</div>
                </>
              )}
            </div>
            <div className="flex gap-2">
            {nowPlaying && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => openInteractive(api, '/api/blender/interactive', {
                  view: 'theater', url: new URL(nowPlaying.video_url, API || window.location.origin).href,
                  start: videoRef.current?.currentTime || 0, title: nowPlaying.title,
                }).catch(() => toast.error('Could not open the 3D theater'))}
                className="border-slate-700 bg-black/50 backdrop-blur text-xs"
                data-testid="theater-3d-btn"
              >
                3D / VR
              </Button>
            )}
              <Button
              variant="outline"
              size="sm"
              onClick={() => {
                const next = !muted;
                setMuted(next);
                if (videoRef.current) videoRef.current.muted = next;
              }}
              className="border-slate-700 bg-black/50 backdrop-blur"
              data-testid="theater-mute-btn"
            >
              {muted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
            </Button>
            </div>
          </div>
        </div>

        {/* Program queue */}
        <QueueStrip queue={queue} nowPlayingId={nowPlaying?.id} />
      </div>
    </div>
  );
}
