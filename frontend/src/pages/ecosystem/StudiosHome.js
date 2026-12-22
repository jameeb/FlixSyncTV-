// CreatorOne Studios home: productions and universes.
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import StudiosNav from './StudiosNav';
import { Field, Section, StatusPill, apiError, btnCls, inputCls } from './ui';

const FORMATS = [['film', 'Feature / short film'], ['series', 'TV series'], ['anime_film', 'Anime film'],
  ['anime_series', 'Anime series'], ['reality_series', 'Reality series'], ['comic', 'Comic / manga'],
  ['webtoon', 'Webtoon'], ['motion_story', 'Motion story'], ['vr_film', 'VR film (CineVerse)']];
const RUNTIMES = ['', 'micro_episode', 'half_hour_episode', 'one_hour_episode', 'short_film', 'feature_film'];

export default function StudiosHome() {
  const { api } = useAuth();
  const nav = useNavigate();
  const [prods, setProds] = useState([]);
  const [unis, setUnis] = useState([]);
  const [f, setF] = useState({ title: '', format: 'film', idea: '', universe_id: '', planned_rating: '', runtime_format: '' });
  const [uname, setUname] = useState('');

  const load = useCallback(() => {
    api.get('/studios/productions').then(r => setProds(r.data)).catch(e => apiError(e));
    api.get('/studios/universes').then(r => setUnis(r.data)).catch(e => apiError(e));
  }, [api]);
  useEffect(() => { load(); }, [load]);

  const create = async () => {
    try {
      const body = { ...f, universe_id: f.universe_id || null, planned_rating: f.planned_rating || null, runtime_format: f.runtime_format || null };
      const r = await api.post('/studios/productions', body);
      nav(`/creator/studios/production/${r.data.id}`);
    } catch (e) { apiError(e); }
  };
  const createUni = async () => { try { await api.post('/studios/universes', { name: uname }); setUname(''); load(); } catch (e) { apiError(e); } };

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <StudiosNav />
      <div className="p-6 max-w-6xl grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <Section title="Productions">
            {prods.length === 0 && <p className="text-sm text-slate-400">No productions yet.</p>}
            {prods.map(p => (
              <Link key={p.id} to={`/creator/studios/production/${p.id}`} className="block rounded bg-white/5 hover:bg-white/10 px-4 py-3 mb-2">
                <div className="flex items-center justify-between"><b>{p.title}</b><span className="text-xs text-slate-400">{p.format.replace('_', ' ')}</span></div>
                <div className="flex flex-wrap gap-1 mt-2">{Object.entries(p.stages).filter(([, v]) => v.status !== 'skipped').map(([k, v]) => <StatusPill key={k} status={v.status} />)}</div>
              </Link>
            ))}
          </Section>
          <Section title="Universes (characters and worlds that carry across productions)">
            {unis.map(u => <Link key={u.id} to={`/creator/studios/universe/${u.id}`} className="block text-fuchsia-300 hover:underline mb-1">{u.name}</Link>)}
            <div className="flex gap-2 mt-3"><input className={inputCls} placeholder="New universe name" value={uname} onChange={e => setUname(e.target.value)} />
              <button className={btnCls} onClick={createUni} disabled={!uname}>Add</button></div>
          </Section>
        </div>
        <Section title="New production">
          <Field label="Title"><input className={inputCls} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="Format"><select className={inputCls} value={f.format} onChange={e => setF({ ...f, format: e.target.value })}>
            {FORMATS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <Field label="Universe (for sequels and spin-offs)"><select className={inputCls} value={f.universe_id} onChange={e => setF({ ...f, universe_id: e.target.value })}>
            <option value="">New universe</option>{unis.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}</select></Field>
          <Field label="Idea"><textarea className={inputCls} rows={3} value={f.idea} onChange={e => setF({ ...f, idea: e.target.value })} /></Field>
          <Field label="Planned rating"><input className={inputCls} placeholder="e.g. PG-13" value={f.planned_rating} onChange={e => setF({ ...f, planned_rating: e.target.value })} /></Field>
          <Field label="Runtime standard"><select className={inputCls} value={f.runtime_format} onChange={e => setF({ ...f, runtime_format: e.target.value })}>
            {RUNTIMES.map(r => <option key={r} value={r}>{r ? r.replace(/_/g, ' ') : 'None'}</option>)}</select></Field>
          <button className={btnCls} onClick={create} disabled={!f.title}>Create</button>
        </Section>
      </div>
    </div>
  );
}
