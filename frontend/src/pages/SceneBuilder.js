// 3D Studio scene builder: write a scene plan (or start from a ready one), 3D Studio writes the Blender
// script, checks it, draws a preview, fixes what it finds and draws the film (backend studio3d/codescene).
// From the site a plan has no file paths and no code: your own models come in through the asset library.
import { useEffect, useRef, useState } from 'react';

const READY = {
  'Night city, a tower falls': {
    seconds: 4, fps: 24, width: 960, height: 540, samples: 12, exposure: 0.5, seed: 7,
    sky: { colour: [22, 28, 46], strength: 0.35 }, ground: { colour: [46, 47, 50] },
    lights: [{ kind: 'sun', angle: [60, 0, 210], strength: 1.2, colour: [150, 170, 255] }, { kind: 'lamp', at: [-14, 34, 6], strength: 60000, colour: [255, 150, 70], size: 6, flicker: 0.3 }],
    things: [
      { kind: 'city', id: 'city', centre: [0, 46, 0], rows: 4, cols: 7, spacing: 16, low: 10, high: 60, windows: 0.9 },
      { kind: 'tower', id: 'tower', at: [0, 22, 0], floors: 9, width: 9, floor_h: 3.4, falls_at: 1.2, push: [1, 0.3, 0], strength: 40 },
      { kind: 'debris', id: 'debris', at: [0, 22, 12], start: 1.3, count: 160, speed: 18, size: 0.9 },
      { kind: 'smoke', id: 'smoke', at: [4, 26, 0], size: [22, 22, 30], start: 1.4, colour: [95, 88, 84], density: 0.6 },
      { kind: 'fire', id: 'fire', at: [-14, 34, 0], size: [14, 14, 20], heat: 10 },
    ],
    camera: { path: [[0, -14, -60, 3], [4, 8, -50, 20]], look: [0, 22, 14], lens: 30, shake: 0.2 },
  },
  'Field at dusk, smoke on the hill': {
    seconds: 3, fps: 24, width: 960, height: 540, samples: 12, seed: 2,
    sky: { colour: [190, 120, 90], strength: 0.6 }, ground: { colour: [62, 72, 50] },
    lights: [{ kind: 'sun', angle: [75, 0, 40], strength: 2.5, colour: [255, 170, 120] }],
    things: [{ kind: 'smoke', id: 'smoke', at: [0, 30, 0], size: [14, 14, 22], colour: [120, 110, 105] }, { kind: 'block', id: 'barn', at: [-8, 24, 0], size: [8, 6, 5], colour: [120, 50, 40], subject: true }],
    camera: { path: [[0, 0, -10, 1.7], [3, 4, -6, 2]], look: [-4, 26, 3], lens: 35 },
    titles: [{ text: 'THE HILL', at_time: 0.6, hold: 2 }],
  },
};

export default function SceneBuilder({ api }) {
  const [name, setName] = useState(Object.keys(READY)[0]);
  const [engine, setEngine] = useState('threejs');   // browser preview: Three.js or PlayCanvas (WebGPU / WebGL2)
  const [text, setText] = useState(JSON.stringify(READY[Object.keys(READY)[0]], null, 1));
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');
  const timer = useRef(null);

  const say = (e) => setError(e?.response?.data?.detail || e?.message || String(e));

  useEffect(() => {
    clearTimeout(timer.current);
    if (jobs.some((j) => !['done', 'failed', 'stopped'].includes(j.status))) {
      timer.current = setTimeout(async () => {
        setJobs(await Promise.all(jobs.map(async (j) => (['done', 'failed', 'stopped'].includes(j.status) ? j : (await api.get(`/blender/render/${j.id}`).catch(() => ({ data: j }))).data))));
      }, 3000);
    }
    return () => clearTimeout(timer.current);
  }, [jobs, api]);

  async function draw() {
    setError('');
    let plan;
    try { plan = JSON.parse(text); } catch (e) { return setError('The plan is not valid JSON: ' + e.message); }
    try { const r = await api.post('/blender/render-plan', { plan }); setJobs([r.data, ...jobs]); } catch (e) { say(e); }
  }

  async function preview() {
    setError('');
    let plan;
    try { plan = JSON.parse(text); } catch (e) { return setError('The plan is not valid JSON: ' + e.message); }
    const win = window.open('', '_blank');
    try {
      const r = await api.post('/blender/plan-preview', { plan, engine });
      if (r.data.problems.length) setError('Check: ' + r.data.problems.map((p) => `${p.what.replace(/_/g, ' ')} ${p.id || ''}${p.other ? ' / ' + p.other : ''}`).join('; '));
      const url = URL.createObjectURL(new Blob([r.data.html], { type: 'text/html' }));
      if (win) win.location = url; else window.location.assign(url);
    } catch (e) { if (win) win.close(); say(e); }
  }

  async function save(j) {
    try {
      const r = await api.get(`/blender/render/${j.id}/video`, { responseType: 'blob' });
      const url = URL.createObjectURL(r.data); const a = document.createElement('a'); a.href = url; a.download = `scene_${j.id}.mp4`; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (e) { say(e); }
  }

  return (
    <section className="rounded-lg border border-white/10 bg-slate-900 p-5 space-y-3" data-testid="scene-builder">
      <div>
        <h2 className="text-lg font-semibold">Build a scene</h2>
        <p className="text-xs text-slate-400">Cities, towers that really fall, smoke, fire, debris, lights and a moving camera. 3D Studio writes the scene, checks a preview, fixes what is off, then draws the film on its own machines.</p>
      </div>
      <div className="flex flex-wrap gap-2">
        {Object.keys(READY).map((k) => (
          <button key={k} onClick={() => { setName(k); setText(JSON.stringify(READY[k], null, 1)); }}
            className={`text-xs rounded border px-2 py-1 ${name === k ? 'border-fuchsia-400' : 'border-white/15 hover:border-white/40'}`}>{k}</button>
        ))}
      </div>
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={14} spellCheck={false} data-testid="scene-plan"
        className="w-full font-mono text-xs bg-slate-950 border border-white/10 rounded p-2" />
      <div className="flex gap-2">
        <button onClick={preview} data-testid="scene-preview" className="rounded border border-white/20 hover:border-white/50 px-4 py-2">Play it in the browser</button>
        <select value={engine} onChange={(e) => setEngine(e.target.value)} data-testid="scene-preview-engine" className="rounded bg-slate-800 border border-white/20 px-2 py-2 text-sm">
          <option value="threejs">Three.js</option>
          <option value="playcanvas">PlayCanvas (WebGPU / WebGL2, VR)</option>
        </select>
        <button onClick={draw} data-testid="scene-draw" className="rounded bg-fuchsia-600 hover:bg-fuchsia-500 px-4 py-2 font-semibold">Draw this scene</button>
      </div>
      {error && <div className="text-sm text-rose-400">{error}</div>}
      {jobs.map((j) => (
        <div key={j.id} className="text-xs text-slate-300 flex items-center gap-3" data-testid="scene-job">
          <span>Scene {j.id.slice(0, 6)}: {j.status}{j.error ? ` · ${j.error}` : ''}</span>
          {j.status === 'done' && <button onClick={() => save(j)} className="rounded border border-white/15 px-2 py-1 hover:border-white/40">Download film</button>}
        </div>
      ))}
    </section>
  );
}
