// CreatorOne Music Studio: songs, film score, stems and edits on CreatorOne's own music engine (ACE-Step 1.5).
// Everything goes through the signed-in session; each project's music is private to you.
import { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '@/App';
import StudiosNav from '@/pages/ecosystem/StudiosNav';

const EMOTIONS = ['calm', 'tender', 'romantic', 'hopeful', 'mystery', 'tense', 'dread', 'sad', 'action', 'triumph'];
const EDITS = {
  trim: { label: 'Trim', args: [['start', 0], ['end', 10]] },
  fade_in: { label: 'Fade in', args: [['seconds', 1]] },
  fade_out: { label: 'Fade out', args: [['seconds', 2]] },
  gain_db: { label: 'Volume (dB)', args: [['dB', -3]] },
  normalize: { label: 'Level loudness', args: [] },
  speed: { label: 'Speed', args: [['x', 1.1]] },
  reverb: { label: 'Reverb', args: [['wet', 0.3]] },
};
const inputCls = 'w-full bg-slate-900 border border-slate-700 rounded px-3 py-2 text-sm';

export default function MusicStudio() {
  const { api } = useAuth();
  const [project, setProject] = useState('my-film');
  const [lib, setLib] = useState(null);
  const [tab, setTab] = useState('song');
  const [song, setSong] = useState({ caption: 'cinematic orchestral score, warm strings, gentle piano', lyrics: '', instrumental: true, bpm: 80, key: 'D minor', time_signature: '4', seconds: 30, seed: 0, playlist: 'main' });
  const [theme, setTheme] = useState({ key: 'D minor', bpm: 84, instruments: 'cinematic orchestra, strings, piano, french horn', seed: 1234 });
  const [scenes, setScenes] = useState([{ id: 'scene-1', emotion: 'mystery', seconds: 20, action: false, words: '' }]);
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');
  const [audio, setAudio] = useState({});
  const [editFor, setEditFor] = useState('');
  const [steps, setSteps] = useState([]);
  const timer = useRef(null);
  const say = (e) => setError(e?.response?.data?.detail ? JSON.stringify(e.response.data.detail) : e?.message || String(e));

  const load = useCallback(async () => {
    if (!/^[A-Za-z0-9_-]{1,64}$/.test(project)) return;
    try { setLib((await api.get(`/music/library/${project}`)).data); } catch (e) { say(e); }
  }, [api, project]);
  useEffect(() => { load(); }, [load]);

  useEffect(() => {                                   // poll running jobs
    const open = jobs.filter((j) => j.state === 'running');
    if (!open.length) return undefined;
    timer.current = setTimeout(async () => {
      const next = await Promise.all(jobs.map(async (j) => (j.state !== 'running' ? j : { ...j, ...(await api.get(`/music/jobs/${j.job}`)).data })));
      setJobs(next);
      if (next.some((j, i) => j.state !== jobs[i].state)) load();
    }, 5000);
    return () => clearTimeout(timer.current);
  }, [jobs, api, load]);

  async function run(path, body, what) {
    setError('');
    try { const r = await api.post(path, body); setJobs((j) => [{ job: r.data.job, state: 'running', what, at: Date.now() }, ...j]); } catch (e) { say(e); }
  }

  async function listen(track, stem) {
    const k = stem ? `${track}/${stem}` : track;
    try {
      const r = await api.get(`/music/file/${project}/${track}`, { params: stem ? { stem } : {}, responseType: 'blob' });
      setAudio((a) => ({ ...a, [k]: URL.createObjectURL(r.data) }));
    } catch (e) { say(e); }
  }

  async function applyEdit() {
    try {
      const r = await api.post('/music/edit', { project, track: editFor, steps: steps.map((s) => [s.op, ...s.args.map(Number)]) });
      setEditFor(''); setSteps([]); await load(); listen(r.data.track);
    } catch (e) { say(e); }
  }

  const tracks = Object.entries(lib?.tracks || {});
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100" data-testid="music-studio">
      <StudiosNav />
      <main className="max-w-5xl mx-auto px-6 py-8 space-y-8">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Music Studio</h1>
            <p className="text-slate-400 text-sm mt-1">Songs, film score, stems and edits on CreatorOne's own music engine. A 30-second piece takes about 3 minutes.</p>
          </div>
          <label className="text-sm">Project
            <input className={inputCls} value={project} onChange={(e) => setProject(e.target.value)} data-testid="music-project" />
          </label>
        </header>
        {error && <div className="bg-red-950 border border-red-800 text-red-200 rounded p-3 text-sm" data-testid="music-error">{error}</div>}

        <nav className="flex gap-2">
          {[['song', 'Song or cue'], ['score', 'Score the film']].map(([k, l]) => (
            <button key={k} onClick={() => setTab(k)} className={`px-4 py-2 rounded text-sm ${tab === k ? 'bg-indigo-600' : 'bg-slate-800'}`} data-testid={`music-tab-${k}`}>{l}</button>
          ))}
        </nav>

        {tab === 'song' && (
          <section className="space-y-3 bg-slate-900/50 rounded-lg p-4">
            <label className="block text-sm">Style and mood<textarea className={inputCls} rows={2} value={song.caption} onChange={(e) => setSong({ ...song, caption: e.target.value })} /></label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={song.instrumental} onChange={(e) => setSong({ ...song, instrumental: e.target.checked })} /> Instrumental (no vocals)</label>
            {!song.instrumental && <label className="block text-sm">Lyrics ([verse], [chorus]…)<textarea className={inputCls} rows={5} value={song.lyrics} onChange={(e) => setSong({ ...song, lyrics: e.target.value })} /></label>}
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              {[['bpm', 'BPM', 'number'], ['key', 'Key', 'text'], ['time_signature', 'Beats per bar', 'text'], ['seconds', 'Seconds', 'number'], ['seed', 'Seed', 'number']].map(([k, l, t]) => (
                <label key={k} className="text-sm">{l}<input type={t} className={inputCls} value={song[k]} onChange={(e) => setSong({ ...song, [k]: t === 'number' ? Number(e.target.value) : e.target.value })} /></label>
              ))}
            </div>
            <button className="px-4 py-2 rounded bg-indigo-600 text-sm" data-testid="music-generate"
              onClick={() => run('/music/generate', { project, ...song, lyrics: song.instrumental ? '' : song.lyrics }, song.caption.slice(0, 40))}>Make it</button>
          </section>
        )}

        {tab === 'score' && (
          <section className="space-y-3 bg-slate-900/50 rounded-lg p-4">
            <p className="text-sm text-slate-400">One theme for the whole film, one cue per scene. The tempo follows each scene's emotion and action; the key and instruments stay the same.</p>
            <div className="grid md:grid-cols-4 gap-3">
              {[['key', 'Key'], ['bpm', 'Base BPM'], ['instruments', 'Instruments'], ['seed', 'Theme seed']].map(([k, l]) => (
                <label key={k} className="text-sm">{l}<input className={inputCls} value={theme[k]} onChange={(e) => setTheme({ ...theme, [k]: ['bpm', 'seed'].includes(k) ? Number(e.target.value) : e.target.value })} /></label>
              ))}
            </div>
            {scenes.map((s, i) => (
              <div key={i} className="grid grid-cols-2 md:grid-cols-5 gap-2 items-end">
                <input className={inputCls} value={s.id} onChange={(e) => setScenes(scenes.map((x, j) => (j === i ? { ...x, id: e.target.value } : x)))} />
                <select className={inputCls} value={s.emotion} onChange={(e) => setScenes(scenes.map((x, j) => (j === i ? { ...x, emotion: e.target.value } : x)))}>
                  {EMOTIONS.map((m) => <option key={m}>{m}</option>)}
                </select>
                <input type="number" className={inputCls} value={s.seconds} onChange={(e) => setScenes(scenes.map((x, j) => (j === i ? { ...x, seconds: Number(e.target.value) } : x)))} />
                <label className="text-sm flex gap-2"><input type="checkbox" checked={s.action} onChange={(e) => setScenes(scenes.map((x, j) => (j === i ? { ...x, action: e.target.checked } : x)))} /> action</label>
                <button className="text-sm text-slate-400" onClick={() => setScenes(scenes.filter((_, j) => j !== i))}>Remove</button>
              </div>
            ))}
            <div className="flex gap-2">
              <button className="px-3 py-2 rounded bg-slate-800 text-sm" onClick={() => setScenes([...scenes, { id: `scene-${scenes.length + 1}`, emotion: 'calm', seconds: 20, action: false, words: '' }])}>Add scene</button>
              <button className="px-4 py-2 rounded bg-indigo-600 text-sm" data-testid="music-score"
                onClick={() => run('/music/score', { project, theme, scenes }, `score: ${scenes.length} scenes`)}>Score the film</button>
            </div>
          </section>
        )}

        {jobs.length > 0 && (
          <section>
            <h2 className="font-semibold mb-2">Queue</h2>
            <ul className="text-sm space-y-1" data-testid="music-jobs">
              {jobs.map((j) => <li key={j.job}>{j.what} — <span className={j.state === 'failed' ? 'text-red-400' : j.state === 'done' ? 'text-emerald-400' : 'text-amber-300'}>{j.state}</span>{j.error ? ` (${j.error})` : ''}</li>)}
            </ul>
          </section>
        )}

        <section>
          <h2 className="font-semibold mb-2">Library {lib?.theme && <span className="text-slate-400 text-sm font-normal">— theme {lib.theme.key}, {lib.theme.bpm} BPM</span>}</h2>
          {!tracks.length && <p className="text-slate-500 text-sm">Nothing made in this project yet.</p>}
          <ul className="space-y-3" data-testid="music-library">
            {tracks.map(([id, t]) => (
              <li key={id} className="bg-slate-900/50 rounded p-3 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div><b>{id}</b> <span className="text-slate-400 text-xs">{t.req?.caption || (t.req?.edit_of ? `edit of ${t.req.edit_of}` : '')}</span></div>
                  <div className="flex gap-2 text-sm">
                    <button className="px-2 py-1 rounded bg-slate-800" onClick={() => listen(id)}>Listen</button>
                    <button className="px-2 py-1 rounded bg-slate-800" onClick={() => run(`/music/stems/${project}/${id}`, {}, `stems: ${id}`)}>Split stems</button>
                    <button className="px-2 py-1 rounded bg-slate-800" onClick={() => { setEditFor(id); setSteps([]); }}>Edit</button>
                  </div>
                </div>
                {audio[id] && <audio controls src={audio[id]} className="w-full" />}
                {t.stems?.length > 0 && (
                  <div className="flex flex-wrap gap-2 text-xs">
                    {t.stems.map((s) => <button key={s} className="px-2 py-1 rounded bg-slate-800" onClick={() => listen(id, s)}>{s}</button>)}
                  </div>
                )}
                {t.stems?.map((s) => audio[`${id}/${s}`] && <audio key={s} controls src={audio[`${id}/${s}`]} className="w-full" />)}
                <div className="text-xs text-slate-500">{[t.engine, t.license, t.timings?.generate && `${Math.round(t.timings.generate)} s to make`].filter(Boolean).join(' · ')}</div>
                {editFor === id && (
                  <div className="space-y-2 border-t border-slate-800 pt-2">
                    {steps.map((s, i) => (
                      <div key={i} className="flex gap-2 items-center text-sm">
                        <span className="w-28">{EDITS[s.op].label}</span>
                        {s.args.map((v, k) => <input key={k} className="bg-slate-900 border border-slate-700 rounded px-2 py-1 w-20" value={v} onChange={(e) => setSteps(steps.map((x, j) => (j === i ? { ...x, args: x.args.map((y, q) => (q === k ? e.target.value : y)) } : x)))} />)}
                        <button className="text-slate-400" onClick={() => setSteps(steps.filter((_, j) => j !== i))}>×</button>
                      </div>
                    ))}
                    <div className="flex flex-wrap gap-2 text-xs">
                      {Object.entries(EDITS).map(([op, d]) => <button key={op} className="px-2 py-1 rounded bg-slate-800" onClick={() => setSteps([...steps, { op, args: d.args.map((a) => a[1]) }])}>+ {d.label}</button>)}
                    </div>
                    <button disabled={!steps.length} className="px-3 py-1 rounded bg-indigo-600 text-sm disabled:opacity-40" onClick={applyEdit}>Save as a new track</button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>
      </main>
    </div>
  );
}
