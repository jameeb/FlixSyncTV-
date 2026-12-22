// A FlixSyncTV title: details, episodes / chapters, trailer, and in-app playback (HLS) or the panel reader.
import { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import Hls from 'hls.js';
import { useAuth } from '@/App';
import { BACKEND_URL, apiError, btnCls, btn2Cls } from './ui';
import { PosterImg } from './Destinations';

export default function TitlePage() {
  const { api } = useAuth();
  const { titleId } = useParams();
  const [t, setT] = useState(null);
  const [play, setPlay] = useState(null);
  const videoRef = useRef(null);

  useEffect(() => { api.get(`/catalog/titles/${titleId}`).then(r => setT(r.data)).catch(e => apiError(e, 'Not available')); }, [api, titleId]);

  useEffect(() => {
    if (!play?.hls_url || !videoRef.current) return undefined;
    const src = `${BACKEND_URL}${play.hls_url}`;
    if (Hls.isSupported()) {
      const h = new Hls();
      h.loadSource(src);
      h.attachMedia(videoRef.current);
      return () => h.destroy();
    }
    videoRef.current.src = src;
    return undefined;
  }, [play]);

  const start = async (unit, trailer = false) => {
    try { setPlay((await api.post(`/catalog/titles/${titleId}/play`, { unit, trailer })).data); }
    catch (e) { apiError(e, 'This title is locked for this profile'); }
  };

  if (!t) return <div className="min-h-screen bg-slate-950 text-slate-300 p-6">Loading…</div>;
  const isComic = t.destination === 'panelverse';
  return (
    <div className="min-h-screen bg-slate-950 text-white p-6">
      <div className="flex flex-col md:flex-row gap-6 mb-6">
        <div className="w-48 aspect-[2/3] rounded-lg overflow-hidden bg-slate-800 shrink-0">
          {t.poster_url && <PosterImg api={api} url={t.poster_url} alt={t.title} />}
        </div>
        <div>
          <h1 className="text-3xl font-bold">{t.title}</h1>
          <div className="text-sm text-slate-400 mt-1">{t.rating} · {t.genre} · {t.destination.replace('_', ' ')}{t.category ? ` · ${t.category}` : ''}</div>
          <p className="mt-3 max-w-2xl text-slate-200">{t.synopsis}</p>
          {!t.playable && <p className="mt-3 text-amber-300 text-sm">{t.locked_reason}</p>}
          <div className="flex gap-2 mt-4">
            {t.units.length === 1 && <button className={btnCls} onClick={() => start(0)} disabled={!t.playable} data-testid="play">{isComic ? 'Read' : 'Play'}</button>}
            {t.has_trailer && <button className={btn2Cls} onClick={() => start(0, true)} disabled={!t.playable}>Trailer</button>}
          </div>
        </div>
      </div>
      {t.units.length > 1 && (
        <div className="mb-6 space-y-2">
          {t.units.map(u => (
            <button key={u.n} onClick={() => start(u.n)} disabled={!t.playable}
              className="block w-full text-left rounded-lg bg-white/5 hover:bg-white/10 px-4 py-3">
              {u.season ? `S${u.season}E${u.number} · ` : `${u.kind === 'chapter' ? 'Chapter' : 'Part'} ${u.number} · `}{u.title}
            </button>
          ))}
        </div>
      )}
      {play?.hls_url && <video ref={videoRef} controls autoPlay className="w-full max-w-5xl rounded-lg bg-black" data-testid="player" />}
      {play?.panels && (
        <div className="max-w-xl mx-auto space-y-3">
          {play.panels.map(p => <img key={p} src={`${BACKEND_URL}${p}`} alt="panel" className="w-full rounded" />)}
        </div>
      )}
    </div>
  );
}
