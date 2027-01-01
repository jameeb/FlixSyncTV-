// CreatorOne 3D generation: picture -> 3D object, picture -> 3D set, video -> camera path.
// Everything goes through the signed-in session; references and results are private to you.
import { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '@/App';
import StudiosNav from '@/pages/ecosystem/StudiosNav';
import SceneBuilder from '@/pages/SceneBuilder';
import { openInteractive } from '@/lib/interactive3d';

const TASKS = [
  { task: 'image_to_asset', label: 'Picture → 3D object', accept: 'image/png,image/jpeg,image/webp', many: false,
    hint: 'One object on a plain background, or a transparent PNG. About 1 minute.' },
  { task: 'image_to_world', label: 'Picture → 3D set', accept: 'image/png,image/jpeg,image/webp', many: false,
    hint: 'A picture of a place. Builds the part the picture shows, with its camera. About 10 minutes.' },
  { task: 'video_to_scene', label: 'Video → camera path', accept: 'video/mp4,video/quicktime,video/webm,image/png,image/jpeg', many: true,
    hint: 'A video (or 3+ pictures) where the camera moves through a place. Gives a Blender camera path and 3D points.' },
];
const BASE = '/creatorone/3d-generation';
const FINAL = new Set(['completed', 'failed', 'cancelled', 'interrupted']);

function bytes(n) {
  if (!n && n !== 0) return '';
  return n > 1 << 20 ? `${(n / (1 << 20)).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
}

export default function Generate3DStudio() {
  const { api } = useAuth();
  const [caps, setCaps] = useState(null);
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [task, setTask] = useState(TASKS[0].task);
  const [files, setFiles] = useState([]);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [jobs, setJobs] = useState([]);
  const [films, setFilms] = useState({});
  const [omni, setOmni] = useState({});
  const timer = useRef(null);

  const say = (e) => setError(e?.response?.data?.detail || e?.message || String(e));

  const loadJobs = useCallback(async () => {
    try { const r = await api.get(`${BASE}/jobs`); setJobs(r.data.jobs || []); } catch (e) { /* shown on next action */ }
  }, [api]);

  useEffect(() => {
    api.get(`${BASE}/capabilities`).then((r) => setCaps(r.data)).catch(say);
    api.get('/creator/projects').then((r) => {
      const list = Array.isArray(r.data) ? r.data : (r.data.projects || []);
      setProjects(list);
      if (list.length) setProjectId(list[0].id);
    }).catch(say);
    loadJobs();
  }, [api, loadJobs]);

  useEffect(() => {
    const running = jobs.some((j) => !FINAL.has(j.status)) || Object.values(films).some((f) => f && !['done', 'failed', 'cancelled'].includes(f.status));
    clearTimeout(timer.current);
    if (running) {
      timer.current = setTimeout(async () => {
        await loadJobs();
        const next = { ...films };
        for (const [jid, f] of Object.entries(films)) {
          if (f && !['done', 'failed', 'cancelled'].includes(f.status)) {
            try { next[jid] = (await api.get(`/blender/render/${f.id}`)).data; } catch (e) { /* keep last */ }
          }
        }
        setFilms(next);
      }, 2000);
    }
    return () => clearTimeout(timer.current);
  }, [jobs, films, api, loadJobs]);

  const chosen = TASKS.find((t) => t.task === task);
  const ready = (caps?.local || []).filter((a) => a.tasks.includes(task));
  const isReady = ready.some((a) => a.ready);

  async function start() {
    setError('');
    if (!projectId) return setError('Pick a project first (make one in Productions).');
    if (!files.length) return setError('Add a reference file.');
    try {
      const ids = [];
      for (let i = 0; i < files.length; i++) {
        setBusy(`Uploading ${i + 1} of ${files.length}…`);
        const form = new FormData();
        form.append('project_id', projectId);
        form.append('file', files[i]);
        const r = await api.post(`${BASE}/references`, form);
        ids.push(r.data.id);
      }
      setBusy('Starting…');
      await api.post(`${BASE}/jobs`, { project_id: projectId, task, reference_ids: ids, options: {} });
      setFiles([]);
      await loadJobs();
    } catch (e) { say(e); } finally { setBusy(''); }
  }

  async function cancel(id) {
    try { await api.post(`${BASE}/jobs/${id}/cancel`); await loadJobs(); } catch (e) { say(e); }
  }

  // live 3D view (PlayCanvas) of a finished model or splat, from the signed-in download - nothing leaves the browser
  async function view3d(job, name, view) {
    try {
      const r = await api.get(`${BASE}/jobs/${job.job_id}/files/${name}`, { responseType: 'blob' });
      await openInteractive(api, '/blender/interactive', { view, url: URL.createObjectURL(r.data), title: name });
    } catch (e) { say(e); }
  }

  async function download(job, name) {
    try {
      const r = await api.get(`${BASE}/jobs/${job.job_id}/files/${name}`, { responseType: 'blob' });
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a');
      a.href = url; a.download = name; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (e) { say(e); }
  }

  async function saveFilm(f) {
    try {
      const r = await api.get(`/blender/render/${f.id}/video`, { responseType: 'blob' });
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a'); a.href = url; a.download = `film_${f.id}.mp4`; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (e) { say(e); }
  }

  async function sendToOmni(job) {
    try {
      const r = await api.post(`${BASE}/jobs/${job.job_id}/omnirender`, { move: 'orbit', frames: 96, preset: 'draft', width: 1280, height: 720, fps: 24 });
      setOmni({ ...omni, [job.job_id]: r.data.omnirender_job });
    } catch (e) { say(e); }
  }

  async function film(job) {
    try {
      const r = await api.post(`${BASE}/jobs/${job.job_id}/film`, { move: 'orbit', frames: 96, width: 960, samples: 12 });
      setFilms({ ...films, [job.job_id]: r.data.film_job });
    } catch (e) { say(e); }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100" data-testid="generate-3d-studio">
      <StudiosNav />
      <main className="max-w-5xl mx-auto px-6 py-8 space-y-8">
        <header>
          <h1 className="text-2xl font-bold">3D Generation</h1>
          <p className="text-slate-400 text-sm mt-1">Runs on CreatorOne's own 3D runtime. Your references and results are private to you.</p>
        </header>

        <section className="grid md:grid-cols-3 gap-3">
          {TASKS.map((t) => {
            const a = (caps?.local || []).find((x) => x.tasks.includes(t.task));
            return (
              <button key={t.task} onClick={() => { setTask(t.task); setFiles([]); }} data-testid={`task-${t.task}`}
                className={`text-left rounded-lg border p-4 ${task === t.task ? 'border-fuchsia-400 bg-fuchsia-950/30' : 'border-white/10 bg-slate-900 hover:border-white/30'}`}>
                <div className="font-semibold">{t.label}</div>
                <div className="text-xs text-slate-400 mt-1">{t.hint}</div>
                <div className={`text-xs mt-2 ${a?.ready ? 'text-emerald-400' : 'text-amber-400'}`}>
                  {caps ? (a?.ready ? 'Ready on this server' : `Not ready: ${(a?.missing || ['not installed']).join('; ')}`) : 'Checking…'}
                </div>
              </button>
            );
          })}
        </section>

        <section className="rounded-lg border border-white/10 bg-slate-900 p-5 space-y-4">
          <div className="flex flex-wrap gap-4 items-end">
            <label className="text-sm">
              <div className="text-slate-400 mb-1">Project</div>
              <select value={projectId} onChange={(e) => setProjectId(e.target.value)} data-testid="project-select"
                className="bg-slate-800 border border-white/10 rounded px-3 py-2 min-w-[16rem]">
                {projects.length === 0 && <option value="">No projects yet</option>}
                {projects.map((p) => <option key={p.id} value={p.id}>{p.title || p.id}</option>)}
              </select>
            </label>
            <label className="text-sm">
              <div className="text-slate-400 mb-1">{chosen.many ? 'Video or pictures' : 'Picture'}</div>
              <input type="file" accept={chosen.accept} multiple={chosen.many} data-testid="reference-input"
                onChange={(e) => setFiles(Array.from(e.target.files || []))} className="text-sm" />
            </label>
            <button onClick={start} disabled={!!busy || !isReady} data-testid="start-job"
              className="rounded bg-fuchsia-600 hover:bg-fuchsia-500 disabled:opacity-40 px-4 py-2 font-semibold">
              {busy || 'Generate'}
            </button>
          </div>
          {files.length > 0 && <div className="text-xs text-slate-400">{files.map((f) => `${f.name} (${bytes(f.size)})`).join(', ')}</div>}
          {error && <div className="text-sm text-rose-400" data-testid="error">{error}</div>}
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Your jobs</h2>
          {jobs.length === 0 && <div className="text-sm text-slate-500">Nothing yet.</div>}
          {jobs.map((j) => {
            const f = films[j.job_id];
            return (
              <div key={j.job_id} className="rounded-lg border border-white/10 bg-slate-900 p-4" data-testid="job-row">
                <div className="flex flex-wrap justify-between gap-2">
                  <div>
                    <div className="font-medium">{(TASKS.find((t) => t.task === j.task) || {}).label || j.task}</div>
                    <div className="text-xs text-slate-500">{new Date(j.created_at * 1000).toLocaleString()} · {j.provider}</div>
                  </div>
                  <div className={`text-sm ${j.status === 'completed' ? 'text-emerald-400' : j.status === 'failed' ? 'text-rose-400' : 'text-slate-300'}`}>
                    {j.status}{!FINAL.has(j.status) && ` · ${Math.round((j.progress || 0) * 100)}% · ${j.message || ''}`}
                  </div>
                </div>
                {!FINAL.has(j.status) && (
                  <div className="mt-3 flex items-center gap-3">
                    <div className="h-1.5 flex-1 bg-slate-800 rounded"><div className="h-1.5 bg-fuchsia-500 rounded" style={{ width: `${Math.round((j.progress || 0) * 100)}%` }} /></div>
                    <button onClick={() => cancel(j.job_id)} className="text-xs text-slate-400 hover:text-white">Cancel</button>
                  </div>
                )}
                {j.error && <div className="text-sm text-rose-300 mt-2">{j.error}</div>}
                {j.status === 'completed' && (
                  <div className="mt-3 flex flex-wrap gap-2 items-center">
                    {j.artifacts.map((a) => (
                      <button key={a.name} onClick={() => download(j, a.name)} className="text-xs rounded border border-white/15 px-2 py-1 hover:border-white/40">
                        {a.name} · {bytes(a.bytes)}
                      </button>
                    ))}
                    {j.artifacts.filter((a) => a.type === 'glb' || /\.(glb|ply)$/i.test(a.name)).slice(0, 2).map((a) => (
                      <button key={'v' + a.name} onClick={() => view3d(j, a.name, /\.ply$/i.test(a.name) ? 'splat' : 'model')} data-testid="view-3d"
                        className="text-xs rounded bg-slate-700 hover:bg-slate-600 px-2 py-1">View {/\.ply$/i.test(a.name) ? 'splat' : 'in 3D'}</button>
                    ))}
                    {j.artifacts.some((a) => a.type === 'glb') && (
                      <button onClick={() => film(j)} disabled={!!f && f.status !== 'failed'} data-testid="film-job"
                        className="text-xs rounded bg-slate-700 hover:bg-slate-600 disabled:opacity-40 px-2 py-1">Film it in 3D Studio</button>
                    )}
                    {j.artifacts.some((a) => a.type === 'glb') && (
                      omni[j.job_id]
                        ? <a href="/creator/video-gen" className="text-xs text-fuchsia-300 underline" data-testid="omni-sent">Sent to OmniRender ({omni[j.job_id].state})</a>
                        : <button onClick={() => sendToOmni(j)} data-testid="omni-job"
                            className="text-xs rounded bg-slate-700 hover:bg-slate-600 px-2 py-1">Render with OmniRender</button>
                    )}
                    {j.metadata?.mesh && (
                      <span className="text-xs text-slate-500">
                        {j.metadata.mesh.faces?.toLocaleString()} faces · {j.metadata.mesh.watertight ? 'closed' : 'open'} surface
                        {j.metadata.mesh.front_silhouette_iou != null && ` · outline match ${Math.round(j.metadata.mesh.front_silhouette_iou * 100)}%`}
                      </span>
                    )}
                  </div>
                )}
                {f && (
                  <div className="text-xs text-slate-400 mt-2 flex items-center gap-3">
                    <span>Film: {f.status}{f.status === 'drawing' && f.progress ? ` · ${Math.round(f.progress * 100)}%` : ''}{f.error ? ` · ${f.error}` : ''}</span>
                    {f.status === 'done' && <button onClick={() => saveFilm(f)} className="rounded border border-white/15 px-2 py-1 hover:border-white/40">Download film</button>}
                  </div>
                )}
              </div>
            );
          })}
        </section>

        <SceneBuilder api={api} />
      </main>
    </div>
  );
}
