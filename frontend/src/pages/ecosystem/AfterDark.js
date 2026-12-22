// FlixSync After Dark: 18+ section. The server decides every gate; this page only shows where the viewer stands.
// The 10 PM - 5 AM window is promotional (badge + darker theme); titles stay available at every hour.
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { apiError, btnCls, inputCls } from './ui';
import { PosterImg } from './Destinations';

export default function AfterDark() {
  const { api } = useAuth();
  const nav = useNavigate();
  const [st, setSt] = useState(null);
  const [section, setSection] = useState('');
  const [titles, setTitles] = useState([]);
  const [pin, setPin] = useState('');

  const load = useCallback(() => {
    api.get('/after-dark/status', { params: { tz: Intl.DateTimeFormat().resolvedOptions().timeZone } })
      .then(r => setSt(r.data)).catch(e => apiError(e));
  }, [api]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!st?.visible) return;
    api.get('/catalog/browse', { params: { destination: 'after_dark', ...(section ? { section } : {}) } })
      .then(r => setTitles(r.data)).catch(e => apiError(e));
  }, [api, st, section]);

  const unlock = async () => {
    try {
      const r = await api.post('/after-dark/unlock', { pin });
      sessionStorage.setItem('afterDarkSession', r.data.session);
      setPin('');
      load();
    } catch (e) { apiError(e, 'Wrong PIN'); }
  };

  if (!st) return <div className="min-h-screen bg-black text-slate-300 p-6">Loading…</div>;
  const dark = st.dark_theme;
  if (!st.visible) {
    return (
      <div className="min-h-screen bg-slate-950 text-white p-6 max-w-xl">
        <h1 className="text-2xl font-bold mb-3">FlixSync After Dark</h1>
        <p className="text-slate-300 mb-4">After Dark is for adults 18 and over. To open it on this profile:</p>
        <ul className="list-disc ml-5 text-sm text-slate-300 space-y-1 mb-4">
          <li className={st.account_verified ? 'line-through text-slate-500' : ''}>The account holder's age is verified.</li>
          <li className={st.profile_cleared ? 'line-through text-slate-500' : ''}>The account holder turns After Dark on for this profile with the parental PIN.</li>
        </ul>
        <Link to="/account/safety" className="text-fuchsia-300 underline">Age and parental controls</Link>
      </div>
    );
  }
  const locked = titles.length > 0 && titles.every(t => !t.playable);
  return (
    <div className={`min-h-screen p-6 text-white ${dark ? 'bg-black' : 'bg-slate-950'}`}>
      <div className="flex items-center gap-3 mb-5">
        <h1 className="text-2xl font-bold">FlixSync After Dark</h1>
        {st.window.peak && <span className="text-sm px-3 py-1 rounded-full bg-indigo-900 text-indigo-100" data-testid="peak">{st.window.indicator}</span>}
      </div>
      <div className="flex flex-wrap gap-2 mb-5">
        <button onClick={() => setSection('')} className={`px-3 py-1 rounded text-sm ${!section ? 'bg-fuchsia-700' : 'bg-white/10'}`}>All</button>
        {Object.entries(st.sections).map(([k, v]) => (
          <button key={k} onClick={() => setSection(k)} className={`px-3 py-1 rounded text-sm ${section === k ? 'bg-fuchsia-700' : 'bg-white/10'}`}>{v}</button>
        ))}
      </div>
      {locked && st.needs_session_pin && (
        <div className="flex gap-2 items-center mb-5 max-w-sm">
          <input className={inputCls} type="password" inputMode="numeric" placeholder="Parental PIN" value={pin} onChange={e => setPin(e.target.value)} />
          <button className={btnCls} onClick={unlock} disabled={!pin}>Unlock</button>
        </div>
      )}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {titles.map(t => (
          <button key={t.id} className="text-left" onClick={() => nav(`/flixsync/title/${t.id}`)}>
            <div className="aspect-[2/3] rounded-lg overflow-hidden bg-slate-800 mb-2">{t.poster_url && <PosterImg api={api} url={t.poster_url} alt={t.title} />}</div>
            <div className="text-sm">{t.title}</div>
            <div className="text-xs text-slate-400">{t.rating}</div>
          </button>
        ))}
      </div>
    </div>
  );
}
