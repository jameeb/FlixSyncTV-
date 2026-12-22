// One production through the CreatorOne Studios workflow:
// IDEA -> STORY INTELLIGENCE -> SEASONMAKER -> MOVIEMAKER / PANELVERSE CREATOR -> PICTUREME -> CREATORONE / OMNIANIME
// -> EASYEDIT -> PUBLISH. Every step reads and writes the same production record, so nothing is typed twice.
import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { useAuth } from '@/App';
import StudiosNav from './StudiosNav';
import { Field, STAGE_LABELS, Section, StatusPill, apiError, btnCls, btn2Cls, inputCls } from './ui';

const DESTS = { film: ['cinema', 'cineverse', 'after_dark'], anime_film: ['cinema', 'cineverse', 'after_dark'], vr_film: ['cineverse', 'cinema'],
  series: ['series', 'after_dark'], anime_series: ['series', 'after_dark'], reality_series: ['series'],
  comic: ['panelverse', 'motion_stories'], webtoon: ['panelverse', 'motion_stories'], motion_story: ['motion_stories', 'panelverse'] };
const SECTIONS = { midnight_cinema: 'Midnight Cinema', adult_anime: 'Adult Anime', ecchi_nights: 'Ecchi Nights', late_night_thrillers: 'Late Night Thrillers' };
const THEATERS = ['', 'titan-arena', 'velocity-theater', 'dreamscape-cinema', 'velvet-stage', 'shadow-hall', 'laugh-lounge', 'aurora-theater', 'indie-loft', 'insight-theater', 'prestige-cinema'];
const CATEGORIES = ['', '3D AI Animation', 'Live Action AI', 'AI Generated', '3D Animation', '2D & Anime Animation'];

export default function ProductionWorkspace() {
  const { api } = useAuth();
  const { pid } = useParams();
  const [p, setP] = useState(null);
  const [assets, setAssets] = useState([]);
  const [universe, setUniverse] = useState(null);
  const [unitForm, setUnitForm] = useState({ title: '', season: '', script_text: '' });
  const [active, setActive] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [plan, setPlan] = useState(null);
  const [layout, setLayout] = useState(null);
  const [busy, setBusy] = useState('');
  const [upload, setUpload] = useState({ kind: 'image', tool: 'pictureme', character_ids: [], location_ids: [], file: null });
  const [packages, setPackages] = useState([]);
  const [pub, setPub] = useState({ destination: '', rating: '', title: '', synopsis: '', genre: '', section: '', theater_slug: '', category: '', poster_asset_id: '', release_at: '', credits: '' });
  const [season, setSeason] = useState(null);
  const [readiness, setReadiness] = useState(null);

  const load = useCallback(async () => {
    try {
      const r = await api.get(`/studios/productions/${pid}`);
      setP(r.data);
      setAssets((await api.get(`/studios/productions/${pid}/assets`)).data);
      setUniverse((await api.get(`/studios/universes/${r.data.universe_id}`)).data);
      setPackages((await api.get('/studios/publish', { params: { production_id: pid } })).data);
      setPub(x => ({ ...x, title: x.title || r.data.title, rating: x.rating || r.data.planned_rating || '', destination: x.destination || (DESTS[r.data.format] || [])[0] }));
      if (!active && r.data.units.length) setActive(r.data.units[0].id);
    } catch (e) { apiError(e); }
  }, [api, pid, active]);
  useEffect(() => { load(); }, [load]);

  const unit = p?.units.find(u => u.id === active);
  const run = async (label, fn) => { setBusy(label); try { await fn(); await load(); } catch (e) { apiError(e); } finally { setBusy(''); } };
  const base = `/studios/productions/${pid}/units/${active}`;

  useEffect(() => {
    setAnalysis(null); setPlan(null); setLayout(unit?.panel_layout || null);
    if (unit?.analysis_id) api.get(`${base}/analysis`).then(r => setAnalysis(r.data)).catch(() => {});
    if (unit?.director_plan_id) api.get(`${base}/director-plan`).then(r => setPlan(r.data)).catch(() => {});
  }, [api, base, unit?.analysis_id, unit?.director_plan_id, unit?.panel_layout]);

  if (!p) return <div className="min-h-screen bg-slate-950"><StudiosNav /></div>;
  const comic = ['comic', 'webtoon', 'motion_story'].includes(p.format);
  const videos = assets.filter(a => a.kind === 'video');
  const images = assets.filter(a => ['poster', 'image'].includes(a.kind));
  const audios = assets.filter(a => a.kind === 'audio');
  const shots = plan ? plan.scenes.flatMap(s => s.shots) : [];

  const addUnit = () => run('unit', async () => {
    await api.post(`/studios/productions/${pid}/units`, { title: unitForm.title, script_text: unitForm.script_text, season: unitForm.season ? Number(unitForm.season) : null });
    setUnitForm({ title: '', season: '', script_text: '' });
  });
  const doUpload = () => run('upload', async () => {
    const fd = new FormData();
    fd.append('kind', upload.kind); fd.append('tool', upload.tool); fd.append('file', upload.file);
    fd.append('character_ids', upload.character_ids.join(',')); fd.append('location_ids', upload.location_ids.join(','));
    await api.post(`/studios/productions/${pid}/assets`, fd);
    setUpload({ ...upload, file: null });
  });
  const publish = () => run('publish', async () => {
    const body = { ...pub, unit_ids: p.units.filter(u => u.status === 'final' || (comic && u.panels?.length)).map(u => u.id) };
    ['section', 'theater_slug', 'category', 'release_at', 'credits'].forEach(k => { if (!body[k]) body[k] = null; });
    if (body.release_at) body.release_at = new Date(body.release_at).toISOString();
    const pk = (await api.post(`/studios/productions/${pid}/publish/prepare`, body)).data;
    await api.post(`/studios/publish/${pk.package_id}/submit`);
    toast.success('Sent to FlixSyncTV for review');
  });

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <StudiosNav />
      <div className="p-6 max-w-7xl">
        <div className="flex items-center justify-between mb-2">
          <h1 className="text-2xl font-bold">{p.title}</h1>
          <Link className="text-sm text-fuchsia-300 hover:underline" to={`/creator/studios/universe/${p.universe_id}`}>Universe: {universe?.name}</Link>
        </div>
        <div className="flex flex-wrap gap-2 mb-6">
          {Object.entries(p.stages).filter(([, v]) => v.status !== 'skipped').map(([k, v]) => (
            <div key={k} className="rounded-lg bg-white/5 px-3 py-2 text-xs"><div className="mb-1">{STAGE_LABELS[k]}</div><StatusPill status={v.status} /></div>
          ))}
        </div>
        <div className="grid lg:grid-cols-4 gap-6">
          <div>
            <Section title={comic ? 'Chapters' : (p.format.includes('series') ? 'Episodes' : 'Film')}>
              {p.units.map(u => (
                <button key={u.id} onClick={() => setActive(u.id)} className={`block w-full text-left rounded px-3 py-2 mb-1 text-sm ${u.id === active ? 'bg-fuchsia-800' : 'bg-white/5'}`}>
                  {u.season ? `S${u.season}E${u.number} ` : ''}{u.title} <span className="text-xs text-slate-400">({u.status})</span>
                </button>
              ))}
              {(!p.units.length || !['film', 'anime_film', 'vr_film'].includes(p.format)) && (
                <div className="mt-3">
                  <Field label="Title"><input className={inputCls} value={unitForm.title} onChange={e => setUnitForm({ ...unitForm, title: e.target.value })} /></Field>
                  {p.format.includes('series') && <Field label="Season"><input className={inputCls} value={unitForm.season} onChange={e => setUnitForm({ ...unitForm, season: e.target.value })} /></Field>}
                  <Field label="Script"><textarea className={inputCls} rows={6} value={unitForm.script_text} onChange={e => setUnitForm({ ...unitForm, script_text: e.target.value })} /></Field>
                  <button className={btnCls} onClick={addUnit} disabled={!unitForm.title || busy}>Add</button>
                </div>
              )}
            </Section>
            {p.format.includes('series') && (
              <Section title="SeasonMaker">
                <button className={btn2Cls} disabled={!!busy} onClick={() => run('season', async () => setSeason((await api.post(`/studios/productions/${pid}/season-plan`)).data))}>Plan the season</button>
                {season && <div className="mt-3 text-sm">
                  {season.episodes.map(e => <div key={e.unit_id}>{e.episode} {e.title}: ~{e.est_minutes} min{e.ends_on_hook ? ', ends on a hook' : ''}</div>)}
                  {season.flags.map((f, i) => <div key={i} className="text-amber-300 mt-1">{f.what}</div>)}
                </div>}
              </Section>
            )}
          </div>
          <div className="lg:col-span-3">
            {unit && (
              <Section title={`Working on: ${unit.title}`}>
                <div className="flex flex-wrap gap-2 mb-4">
                  <button className={btn2Cls} disabled={!!busy} onClick={() => run('story', () => api.post(`${base}/story`))}>1 · Story Intelligence</button>
                  <button className={btn2Cls} disabled={!!busy || !unit.analysis_id} onClick={() => run('direct', () => api.post(`${base}/direct`, {}))}>2 · Director AI</button>
                  {comic && <button className={btn2Cls} disabled={!!busy || !unit.analysis_id} onClick={() => run('layout', async () => setLayout((await api.post(`${base}/panel-layout`, { style: p.format === 'webtoon' ? 'webtoon' : 'manga' })).data))}>PanelVerse layout</button>}
                  <button className={btn2Cls} disabled={!!busy} onClick={() => run('ready', async () => setReadiness((await api.get(`/studios/productions/${pid}/visual-readiness`)).data))}>3 · PictureMe check</button>
                  {!comic && <button className={btn2Cls} disabled={!!busy || !unit.director_plan_id} onClick={() => run('gen', () => api.post(`${base}/generation`))}>4 · Queue generation</button>}
                  {!comic && <button className={btnCls} disabled={!!busy || unit.status !== 'generated' && unit.status !== 'final'} onClick={() => run('cut', () => api.post(`${base}/final-cut`, { music_asset_id: audios[0]?.id || null }))}>5 · EasyEdit final cut</button>}
                  {comic && <button className={btnCls} disabled={!!busy || !unit.panels?.length} onClick={() => run('motion', () => api.post(`${base}/motion-story`, { narration_asset_id: audios[0]?.id || null }))}>Build motion story</button>}
                </div>
                {busy && <p className="text-sm text-amber-300 mb-3">Working: {busy}…</p>}
                {readiness && <p className="text-sm mb-3">{readiness.ready ? 'Every principal character and location has a reference image.' :
                  `Needs references: ${[...readiness.characters_missing_refs, ...readiness.locations_missing_refs].join(', ') || 'add characters in the universe'}`}</p>}
                {analysis && (
                  <div className="text-sm mb-4">
                    <div className="text-slate-300">{analysis.scenes.length} scenes · ~{analysis.est_runtime_minutes} min · {analysis.genre} · tone {analysis.tone.join(', ')}</div>
                    <div className="text-slate-400">Acts: {analysis.acts.map(a => `Act ${a.act} ${a.est_minutes} min`).join(' · ')}</div>
                    <div className="text-slate-400">Speakers: {analysis.characters.map(c => `${c.name} (${c.lines})`).join(', ')}</div>
                    {analysis.consistency.filter(c => c.severity >= 6).map((c, i) => <div key={i} className="text-amber-300">{c.what}</div>)}
                  </div>
                )}
                {plan && (
                  <div className="overflow-x-auto mb-4">
                    <p className="text-sm text-slate-400 mb-2">{plan.shot_count} shots · {plan.profile} · camera checks {plan.checks_passed}/{plan.checks_total}</p>
                    {plan.continuity.flatMap(c => c.issues.filter(i => i.severity >= 6)).slice(0, 6).map((i, k) => <p key={k} className="text-xs text-amber-300">{i.what}</p>)}
                    <table className="w-full text-xs mt-2">
                      <thead><tr className="text-left text-slate-400"><th>Shot</th><th>What</th><th>Size</th><th>Lens</th><th>Move</th><th>Lighting</th><th>Clip</th></tr></thead>
                      <tbody>{shots.map(s => (
                        <tr key={s.shot_id} className="border-t border-white/5">
                          <td className="py-1 pr-2">{s.shot_id}</td><td className="pr-2 max-w-xs">{s.description}</td><td>{s.shot_size}</td>
                          <td>{s.lens.focal_mm}mm</td><td>{s.camera.move}</td><td className="max-w-[10rem]">{s.lighting}</td>
                          <td>
                            <select className="bg-slate-900 border border-white/10 rounded text-xs" value={unit.shot_assets?.[s.shot_id] || ''}
                              onChange={e => run('clip', () => api.post(`${base}/clips`, { shot_id: s.shot_id, asset_id: e.target.value }))}>
                              <option value="">none</option>{videos.map(v => <option key={v.id} value={v.id}>{v.name}</option>)}
                            </select>
                          </td>
                        </tr>))}</tbody>
                    </table>
                  </div>
                )}
                {layout && (
                  <div className="text-xs mb-4">
                    <p className="text-slate-400 mb-1">{layout.panels.length} panels · {layout.reading}</p>
                    {layout.panels.slice(0, 12).map(pn => <div key={pn.panel}>#{pn.panel} [{pn.framing}] {pn.balloon ? `“${pn.balloon}”` : pn.text}</div>)}
                    <div className="mt-2">
                      <button className={btn2Cls} disabled={!!busy} onClick={() => run('panels', () => api.post(`${base}/panels`, { asset_ids: assets.filter(a => a.kind === 'panel' && !a.meta?.strip).map(a => a.id) }))}>
                        Use uploaded panel images ({assets.filter(a => a.kind === 'panel' && !a.meta?.strip).length})</button>
                    </div>
                  </div>
                )}
                {unit.final_asset_id && <p className="text-sm text-emerald-300">Final cut ready ({unit.runtime_s}s){unit.trailer_asset_id ? ', trailer made' : ''}.</p>}
              </Section>
            )}
            <Section title="Shared asset library">
              <div className="grid md:grid-cols-5 gap-3 items-end">
                <Field label="Kind"><select className={inputCls} value={upload.kind} onChange={e => setUpload({ ...upload, kind: e.target.value })}>
                  {['image', 'poster', 'thumbnail', 'video', 'audio', 'panel', 'voice', 'trailer'].map(k => <option key={k}>{k}</option>)}</select></Field>
                <Field label="Made with"><select className={inputCls} value={upload.tool} onChange={e => setUpload({ ...upload, tool: e.target.value })}>
                  {['pictureme', 'creatorone', 'omnianime', 'panelverse', 'easyedit', 'upload'].map(k => <option key={k}>{k}</option>)}</select></Field>
                <Field label="Characters"><select multiple className={inputCls} value={upload.character_ids} onChange={e => setUpload({ ...upload, character_ids: [...e.target.selectedOptions].map(o => o.value) })}>
                  {(universe?.characters || []).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
                <Field label="Locations"><select multiple className={inputCls} value={upload.location_ids} onChange={e => setUpload({ ...upload, location_ids: [...e.target.selectedOptions].map(o => o.value) })}>
                  {(universe?.locations || []).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
                <div><input type="file" className="text-xs mb-2" onChange={e => setUpload({ ...upload, file: e.target.files[0] })} />
                  <button className={btnCls} disabled={!upload.file || !!busy} onClick={doUpload}>Upload</button></div>
              </div>
              <p className="text-xs text-slate-400 mt-2">{assets.length} assets: {['image', 'poster', 'video', 'audio', 'panel', 'trailer'].map(k => `${assets.filter(a => a.kind === k).length} ${k}`).join(', ')}</p>
            </Section>
            <Section title="Publish to FlixSyncTV">
              <div className="grid md:grid-cols-3 gap-x-3">
                <Field label="Destination"><select className={inputCls} value={pub.destination} onChange={e => setPub({ ...pub, destination: e.target.value })}>
                  {(DESTS[p.format] || []).map(d => <option key={d} value={d}>{d.replace('_', ' ')}</option>)}</select></Field>
                <Field label="Rating"><input className={inputCls} placeholder="G, PG, PG-13, R, TV-MA, 18+" value={pub.rating} onChange={e => setPub({ ...pub, rating: e.target.value })} /></Field>
                {pub.destination === 'after_dark' && <Field label="After Dark section"><select className={inputCls} value={pub.section} onChange={e => setPub({ ...pub, section: e.target.value })}>
                  <option value="">choose</option>{Object.entries(SECTIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>}
                {pub.destination === 'cineverse' && <Field label="Theater (blank = by genre)"><select className={inputCls} value={pub.theater_slug} onChange={e => setPub({ ...pub, theater_slug: e.target.value })}>
                  {THEATERS.map(t => <option key={t} value={t}>{t || 'by genre'}</option>)}</select></Field>}
                <Field label="Title"><input className={inputCls} value={pub.title} onChange={e => setPub({ ...pub, title: e.target.value })} /></Field>
                <Field label="Genre"><input className={inputCls} value={pub.genre} onChange={e => setPub({ ...pub, genre: e.target.value })} /></Field>
                <Field label="Category"><select className={inputCls} value={pub.category} onChange={e => setPub({ ...pub, category: e.target.value })}>
                  {CATEGORIES.map(c => <option key={c} value={c}>{c || 'none'}</option>)}</select></Field>
                <Field label="Poster"><select className={inputCls} value={pub.poster_asset_id} onChange={e => setPub({ ...pub, poster_asset_id: e.target.value })}>
                  <option value="">choose</option>{images.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></Field>
                <Field label="Release (blank = on approval)"><input type="datetime-local" className={inputCls} value={pub.release_at} onChange={e => setPub({ ...pub, release_at: e.target.value })} /></Field>
                <Field label="Credits"><input className={inputCls} value={pub.credits} onChange={e => setPub({ ...pub, credits: e.target.value })} /></Field>
              </div>
              <Field label="Synopsis"><textarea className={inputCls} rows={2} value={pub.synopsis} onChange={e => setPub({ ...pub, synopsis: e.target.value })} /></Field>
              <button className={btnCls} disabled={!!busy} onClick={publish}>Submit for FlixSyncTV review</button>
              <div className="mt-4 text-sm">
                {packages.map(pk => (
                  <div key={pk.package_id} className="flex items-center gap-3 mb-1">
                    <span>{pk.metadata?.title} → {pk.destination}</span><StatusPill status={pk.status === 'live' ? 'done' : 'in_progress'} /><span className="text-xs text-slate-400">{pk.status}</span>
                    <button className={btn2Cls} onClick={() => run('status', () => api.get(`/studios/publish/${pk.package_id}/status`))}>Refresh</button>
                  </div>
                ))}
              </div>
            </Section>
          </div>
        </div>
      </div>
    </div>
  );
}
