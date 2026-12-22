// FlixSyncTV destinations: Cinema, Series, PanelVerse, Motion Stories, After Dark (only when cleared), CineVerse VR.
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '@/App';
import { BACKEND_URL, apiError } from './ui';

export default function Destinations() {
  const { api } = useAuth();
  const { destination } = useParams();
  const nav = useNavigate();
  const [dests, setDests] = useState([]);
  const [titles, setTitles] = useState([]);
  const [theater, setTheater] = useState('');
  const [peak, setPeak] = useState(null);
  const current = destination || 'cinema';

  useEffect(() => {
    api.get('/catalog/destinations').then(r => setDests(r.data)).catch(e => apiError(e));
    api.get('/after-dark/status', { params: { tz: Intl.DateTimeFormat().resolvedOptions().timeZone } })
      .then(r => setPeak(r.data)).catch(() => {});
  }, [api]);

  useEffect(() => {
    if (current === 'after_dark') { nav('/flixsync/after-dark'); return; }
    const params = { destination: current };
    if (current === 'cineverse' && theater) params.theater = theater;
    api.get('/catalog/browse', { params }).then(r => setTitles(r.data)).catch(e => apiError(e));
  }, [api, current, theater, nav]);

  const d = dests.find(x => x.key === current);
  return (
    <div className="min-h-screen bg-slate-950 text-white p-6">
      <div className="flex flex-wrap items-center gap-2 mb-6">
        {dests.map(x => (
          <button key={x.key} onClick={() => nav(`/flixsync/browse/${x.key}`)} data-testid={`dest-${x.key}`}
            className={`px-4 py-2 rounded-full text-sm ${x.key === current ? 'bg-fuchsia-600' : 'bg-white/10 hover:bg-white/20'}`}>
            {x.label}
          </button>
        ))}
        {peak?.visible && peak?.window?.peak && <span className="ml-auto text-sm text-indigo-200">{peak.window.indicator}</span>}
      </div>
      {current === 'cineverse' && d?.theaters && (
        <div className="flex flex-wrap gap-2 mb-5">
          <button className={`px-3 py-1 rounded text-xs ${!theater ? 'bg-indigo-600' : 'bg-white/10'}`} onClick={() => setTheater('')}>All theaters</button>
          {d.theaters.map(t => (
            <button key={t.slug} onClick={() => setTheater(t.slug)}
              className={`px-3 py-1 rounded text-xs ${theater === t.slug ? 'bg-indigo-600' : 'bg-white/10'}`}>{t.name}</button>
          ))}
        </div>
      )}
      <h1 className="text-2xl font-bold mb-4">{d?.label || 'FlixSyncTV'}</h1>
      {titles.length === 0 && <p className="text-slate-400">Nothing here yet.</p>}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
        {titles.map(t => (
          <button key={t.id} onClick={() => nav(`/flixsync/title/${t.id}`)} className="text-left group" data-testid="title-card">
            <div className="aspect-[2/3] rounded-lg overflow-hidden bg-slate-800 mb-2">
              {t.poster_url && <PosterImg api={api} url={t.poster_url} alt={t.title} />}
            </div>
            <div className="text-sm font-medium group-hover:text-fuchsia-300">{t.title}</div>
            <div className="text-xs text-slate-400">{t.rating} · {t.genre}</div>
          </button>
        ))}
      </div>
    </div>
  );
}

// Posters sit behind the age gate too, so they are fetched with the signed-in headers.
export function PosterImg({ api, url, alt }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    let live = true;
    api.get(url.replace(/^\/api/, ''), { responseType: 'blob' })
      .then(r => { if (live) setSrc(URL.createObjectURL(r.data)); }).catch(() => {});
    return () => { live = false; };
  }, [api, url]);
  return src ? <img src={src} alt={alt} className="w-full h-full object-cover" /> : null;
}
export { BACKEND_URL };
