// CVision: CreatorOne's one image generator and editor (images only). One interface, one job manager,
// one image library. Engines come from /api/cvision/info, each with what it can do.
import { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '@/App';
import StudiosNav from '@/pages/ecosystem/StudiosNav';
import SelfImproveTab from './SelfImprove';
import { BACKEND_URL, Field, Section, apiError, btn2Cls, btnCls, inputCls } from '@/pages/ecosystem/ui';

const TABS = [['generate', 'Generate'], ['improve', 'Improve'], ['edit', 'Edit'], ['compose', 'Layers'], ['library', 'Library'], ['characters', 'Characters']];
const src = (u) => (u ? `${BACKEND_URL}${u}` : '');

function useJobPoll(api, onDone) {
  const [jobs, setJobs] = useState([]);
  const timer = useRef(null);
  const track = useCallback((job) => setJobs((j) => [job, ...j.filter((x) => x.id !== job.id)]), []);
  useEffect(() => {
    const active = jobs.filter((j) => ['queued', 'running'].includes(j.status));
    if (!active.length) return undefined;
    timer.current = setTimeout(async () => {
      for (const j of active) {
        try {
          const r = await api.get(`/cvision/jobs/${j.id}`);
          track(r.data);
          if (r.data.status === 'done') onDone && onDone(r.data);
        } catch (e) { /* keep polling */ }
      }
    }, 1200);
    return () => clearTimeout(timer.current);
  }, [jobs, api, onDone, track]);
  return [jobs, track];
}

function JobList({ jobs, onPick }) {
  if (!jobs.length) return null;
  return (
    <Section title="Jobs">
      {jobs.slice(0, 8).map((j) => (
        <div key={j.id} className="mb-3 border-b border-white/10 pb-3">
          <div className="text-xs text-slate-400">{j.kind} · {j.engine} · <b className="text-slate-200">{j.status}</b>
            {j.status === 'running' && ` ${Math.round((j.progress || 0) * 100)}%`}
            {j.timings?.per_image_s && ` · ${j.timings.per_image_s}s per image`}</div>
          {j.error && <div className="text-xs text-red-400 mt-1">{j.error}</div>}
          {j.notes?.references && <div className="text-xs text-amber-300 mt-1">{j.notes.references}</div>}
          <div className="flex flex-wrap gap-2 mt-2">
            {(j.images || []).map((im) => (
              <button key={im.id} onClick={() => onPick(im)} title="Open in editor">
                <img src={src(im.thumb_url)} alt="" className="h-28 rounded border border-white/10" />
              </button>
            ))}
          </div>
        </div>
      ))}
    </Section>
  );
}

function ImagePicker({ api, value, onChange, label = 'Image' }) {
  const [items, setItems] = useState([]);
  useEffect(() => { api.get('/cvision/library?limit=40').then((r) => setItems(r.data.items)).catch(() => {}); }, [api]);
  return (
    <Field label={label}>
      <select className={inputCls} value={value || ''} onChange={(e) => onChange(e.target.value || null)}>
        <option value="">None</option>
        {items.map((i) => <option key={i.id} value={i.id}>{(i.recipe?.user_prompt || i.recipe?.task || i.id).slice(0, 60)} ({i.width}×{i.height})</option>)}
      </select>
    </Field>
  );
}

function MaskPainter({ image, onMask }) {
  const ref = useRef(null);
  const [brush, setBrush] = useState(40);
  const drawing = useRef(false);
  useEffect(() => {
    const c = ref.current; if (!c || !image) return;
    c.width = image.width; c.height = image.height;
    const ctx = c.getContext('2d'); ctx.fillStyle = 'black'; ctx.fillRect(0, 0, c.width, c.height);
  }, [image]);
  const paint = (e) => {
    if (!drawing.current) return;
    const c = ref.current; const r = c.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * c.width; const y = ((e.clientY - r.top) / r.height) * c.height;
    const ctx = c.getContext('2d'); ctx.fillStyle = 'white'; ctx.beginPath(); ctx.arc(x, y, brush, 0, Math.PI * 2); ctx.fill();
  };
  if (!image) return null;
  return (
    <div>
      <div className="relative inline-block max-w-full">
        <img src={src(image.url)} alt="" className="max-h-96 rounded" />
        <canvas ref={ref} className="absolute inset-0 w-full h-full opacity-50 cursor-crosshair"
          onMouseDown={() => { drawing.current = true; }} onMouseUp={() => { drawing.current = false; onMask(ref.current.toDataURL('image/png')); }}
          onMouseLeave={() => { drawing.current = false; }} onMouseMove={paint} />
      </div>
      <Field label={`Brush ${brush}px (paint white where it should change)`}>
        <input type="range" min="5" max="150" value={brush} onChange={(e) => setBrush(+e.target.value)} className="w-full" />
      </Field>
    </div>
  );
}

function BeforeAfter({ before, after }) {
  const [pos, setPos] = useState(50);
  if (!before || !after) return null;
  return (
    <div>
      <div className="relative inline-block max-w-full select-none">
        <img src={src(after.url)} alt="after" className="max-h-[28rem] rounded block" />
        <div className="absolute inset-0 overflow-hidden" style={{ width: `${pos}%` }}>
          <img src={src(before.url)} alt="before" className="max-h-[28rem] rounded block max-w-none" style={{ height: '100%' }} />
        </div>
        <div className="absolute top-0 bottom-0 w-0.5 bg-fuchsia-400" style={{ left: `${pos}%` }} />
      </div>
      <input type="range" min="0" max="100" value={pos} onChange={(e) => setPos(+e.target.value)} className="w-full" />
      <div className="text-xs text-slate-400">Left: before · Right: after</div>
    </div>
  );
}

function GenerateTab({ api, info, onOpen }) {
  const [f, setF] = useState({ prompt: '', negative_prompt: '', style: 'none', aspect: '1:1', engine: info.default_engine, model: '', batch: 1, seed: '', steps: '', guidance: '', task: 'text_to_image', strength: 0.6, enhance: false, source_image_id: null, character_id: '', variation: 'subtle' });
  const [models, setModels] = useState([]);
  const [chars, setChars] = useState([]);
  const [refs, setRefs] = useState([]);
  const [mask, setMask] = useState(null);
  const [srcImg, setSrcImg] = useState(null);
  const [jobs, track] = useJobPoll(api);
  const engine = info.engines.find((e) => e.name === f.engine) || info.engines[0];
  const caps = engine?.capabilities || {};
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? (e.target.type === 'checkbox' ? e.target.checked : e.target.value) : e });

  useEffect(() => { if (f.engine) api.get(`/cvision/engines/${f.engine}/models`).then((r) => setModels(r.data.models)).catch(() => setModels([])); }, [api, f.engine]);
  useEffect(() => { api.get('/cvision/characters').then((r) => setChars(r.data)).catch(() => {}); }, [api]);
  useEffect(() => { if (f.source_image_id) api.get(`/cvision/images/${f.source_image_id}`).then((r) => setSrcImg(r.data)); else setSrcImg(null); }, [api, f.source_image_id]);

  const enhance = async () => { try { const r = await api.post('/cvision/prompt/enhance', { prompt: f.prompt, style: f.style }); setF({ ...f, prompt: r.data.enhanced }); } catch (e) { apiError(e); } };
  const go = async () => {
    const body = { ...f, batch: +f.batch, seed: f.seed === '' ? null : +f.seed, steps: f.steps === '' ? null : +f.steps, guidance: f.guidance === '' ? null : +f.guidance, strength: +f.strength, model: f.model || null, character_id: f.character_id || null, references: refs.filter((r) => r.image_id), mask_png: f.task === 'inpaint' ? mask : null };
    if (f.task === 'outpaint') body.outpaint = { left: 128, right: 128, top: 0, bottom: 0 };
    try { const r = await api.post('/cvision/generate', body); track(r.data); } catch (e) { apiError(e); }
  };
  const tasks = info.tasks.filter((t) => caps[t]);

  return (
    <div className="grid lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2">
        <Section title="Prompt" right={<button className={btn2Cls} onClick={enhance} disabled={!f.prompt}>Enhance prompt</button>}>
          <textarea className={`${inputCls} h-28`} value={f.prompt} onChange={set('prompt')} placeholder="A lone samurai on a neon rooftop in the rain --ar 16:9 --seed 42 --no text" />
          <Field label="Leave out (negative prompt)"><input className={inputCls} value={f.negative_prompt} onChange={set('negative_prompt')} /></Field>
          <div className="text-xs text-slate-400">Flags: {info.flags.join(' · ')}</div>
        </Section>
        <Section title="Style">
          <div className="flex flex-wrap gap-2">
            {info.styles.map((s) => (
              <button key={s.id} onClick={() => setF({ ...f, style: s.id, aspect: s.aspect || f.aspect })}
                className={`px-3 py-1.5 rounded-full text-sm border ${f.style === s.id ? 'bg-fuchsia-600 border-fuchsia-400' : 'border-white/20 hover:bg-white/10'}`}>
                {s.label}{s.mature && ' 🔞'}</button>
            ))}
          </div>
          {info.styles.find((s) => s.id === f.style)?.mature && <div className="text-xs text-amber-300 mt-2">Mature styles need After Dark age verification on your account. Adult characters only.</div>}
        </Section>
        {['image_to_image', 'inpaint', 'outpaint', 'variation'].includes(f.task) && (
          <Section title="Source image">
            <ImagePicker api={api} value={f.source_image_id} onChange={(v) => setF({ ...f, source_image_id: v })} />
            {f.task === 'inpaint' ? <MaskPainter image={srcImg} onMask={setMask} /> : srcImg && <img src={src(srcImg.thumb_url)} alt="" className="h-40 rounded" />}
            {f.task !== 'outpaint' && <Field label={`How far it may change: ${f.strength}`}><input type="range" min="0.05" max="1" step="0.05" value={f.strength} onChange={set('strength')} className="w-full" /></Field>}
          </Section>
        )}
        <Section title="Reference images" right={<button className={btn2Cls} onClick={() => setRefs([...refs, { image_id: '', role: 'character', retention: 'balanced', label: '' }])}>Add reference</button>}>
          {!caps.reference_edit && <div className="text-xs text-slate-400">This engine doesn't take reference images.</div>}
          {refs.map((r, i) => (
            <div key={i} className="grid grid-cols-4 gap-2 mb-2">
              <ImagePicker api={api} value={r.image_id} label="Image" onChange={(v) => setRefs(refs.map((x, j) => (j === i ? { ...x, image_id: v } : x)))} />
              <Field label="Role"><select className={inputCls} value={r.role} onChange={(e) => setRefs(refs.map((x, j) => (j === i ? { ...x, role: e.target.value } : x)))}>{info.reference_roles.map((ro) => <option key={ro}>{ro}</option>)}</select></Field>
              <Field label="Keep"><select className={inputCls} value={r.retention} onChange={(e) => setRefs(refs.map((x, j) => (j === i ? { ...x, retention: e.target.value } : x)))}><option value="keep">close</option><option value="balanced">balanced</option><option value="loose">loose</option></select></Field>
              <Field label="Label"><input className={inputCls} value={r.label} onChange={(e) => setRefs(refs.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)))} /></Field>
            </div>
          ))}
          {refs.length > 1 && !caps.multi_reference && <div className="text-xs text-amber-300">This engine uses one reference image; the others become text guidance.</div>}
        </Section>
        <button className={btnCls} onClick={go}>Generate</button>
        <div className="mt-6"><JobList jobs={jobs} onPick={onOpen} /></div>
      </div>
      <div>
        <Section title="Engine">
          <Field label="Engine"><select className={inputCls} value={f.engine} onChange={(e) => setF({ ...f, engine: e.target.value, model: '' })}>
            {info.engines.map((e) => <option key={e.name} value={e.name}>{e.label}{e.configured ? '' : ' (not attached)'}</option>)}</select></Field>
          <div className="text-xs text-slate-400 mb-3">{caps.notes}</div>
          <Field label="Model"><select className={inputCls} value={f.model} onChange={set('model')}>
            <option value="">Engine default</option>
            {models.map((m) => <option key={m.id} value={m.id}>{m.label || m.id}{m.licence ? ` · ${m.licence}` : ''}</option>)}</select></Field>
          <Field label="Task"><select className={inputCls} value={f.task} onChange={set('task')}>{tasks.map((t) => <option key={t} value={t}>{t.replace(/_/g, ' ')}</option>)}</select></Field>
          {f.task === 'variation' && <Field label="Variation"><select className={inputCls} value={f.variation} onChange={set('variation')}><option value="subtle">Subtle</option><option value="strong">Strong</option></select></Field>}
          <Field label="Aspect ratio"><select className={inputCls} value={f.aspect} onChange={set('aspect')}>{info.aspects.map((a) => <option key={a}>{a}</option>)}</select></Field>
          <div className="grid grid-cols-2 gap-2">
            <Field label="Images"><input type="number" min="1" max={info.limits.max_batch} className={inputCls} value={f.batch} onChange={set('batch')} /></Field>
            <Field label="Seed"><input className={inputCls} value={f.seed} onChange={set('seed')} placeholder="random" /></Field>
            <Field label="Steps"><input className={inputCls} value={f.steps} onChange={set('steps')} placeholder="auto" /></Field>
            <Field label="Guidance"><input className={inputCls} value={f.guidance} onChange={set('guidance')} placeholder="auto" /></Field>
          </div>
          <Field label="Character"><select className={inputCls} value={f.character_id} onChange={set('character_id')}><option value="">None</option>{chars.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
          <label className="text-sm text-slate-300 flex gap-2 items-center"><input type="checkbox" checked={f.enhance} onChange={set('enhance')} /> Enhance the prompt when generating</label>
        </Section>
      </div>
    </div>
  );
}

const ADJUST = [['brightness', 1], ['contrast', 1], ['saturation', 1], ['sharpness', 1], ['temperature', 0]];

function EditTab({ api, image, setImage }) {
  const [hist, setHist] = useState([]);
  const [before, setBefore] = useState(null);
  const [crop, setCrop] = useState({ x: 0, y: 0, width: '', height: '' });
  const [adj, setAdj] = useState(Object.fromEntries(ADJUST));
  const [size, setSize] = useState({ width: '', height: '', mode: 'fit' });
  const [jobs, track] = useJobPoll(api, (j) => j.images?.[0] && setImage(j.images[0]));
  useEffect(() => { if (image) api.get(`/cvision/images/${image.id}/history`).then((r) => setHist(r.data)).catch(() => {}); }, [api, image]);
  const run = async (ops) => { try { setBefore(image); const r = await api.post('/cvision/edit', { image_id: image.id, ops }); setImage(r.data); } catch (e) { apiError(e); } };
  const up = async (refine) => { try { setBefore(image); const r = await api.post('/cvision/upscale', { image_id: image.id, factor: 2, refine }); setImage(r.data.image); if (r.data.job) track(r.data.job); } catch (e) { apiError(e); } };
  const vary = async (strength) => { try { const r = await api.post('/cvision/variations', { image_id: image.id, strength, count: 4 }); track(r.data); } catch (e) { apiError(e); } };
  if (!image) return <Section title="Edit"><p className="text-slate-400">Open an image from the Library or a finished job.</p></Section>;
  return (
    <div className="grid lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2">
        <Section title={`Image ${image.width}×${image.height}`}>
          {before ? <BeforeAfter before={before} after={image} /> : <img src={src(image.url)} alt="" className="max-h-[28rem] rounded" />}
          <div className="text-xs text-slate-400 mt-2">{image.recipe?.prompt}</div>
        </Section>
        <Section title="Versions (nothing is overwritten)">
          <div className="flex gap-2 overflow-x-auto">{hist.map((h) => (
            <button key={h.id} onClick={() => setImage(h)} className={`shrink-0 ${h.id === image.id ? 'ring-2 ring-fuchsia-500' : ''}`}>
              <img src={src(h.thumb_url)} alt="" className="h-20 rounded" /><div className="text-[10px] text-slate-400">{h.recipe?.task}</div></button>))}</div>
        </Section>
        <JobList jobs={jobs} onPick={setImage} />
      </div>
      <div>
        <Section title="Crop and resize">
          <div className="grid grid-cols-2 gap-2">{['x', 'y', 'width', 'height'].map((k) => <Field key={k} label={k}><input className={inputCls} value={crop[k]} onChange={(e) => setCrop({ ...crop, [k]: e.target.value })} /></Field>)}</div>
          <button className={btn2Cls} onClick={() => run([{ op: 'crop', x: +crop.x, y: +crop.y, width: +crop.width || image.width, height: +crop.height || image.height }])}>Crop</button>
          <div className="grid grid-cols-3 gap-2 mt-3">
            <Field label="W"><input className={inputCls} value={size.width} onChange={(e) => setSize({ ...size, width: e.target.value })} /></Field>
            <Field label="H"><input className={inputCls} value={size.height} onChange={(e) => setSize({ ...size, height: e.target.value })} /></Field>
            <Field label="Mode"><select className={inputCls} value={size.mode} onChange={(e) => setSize({ ...size, mode: e.target.value })}><option>fit</option><option>fill</option><option>stretch</option></select></Field>
          </div>
          <button className={btn2Cls} onClick={() => run([{ op: 'resize', width: +size.width || image.width, height: +size.height || image.height, mode: size.mode }])}>Resize</button>
          <div className="flex gap-2 mt-3 flex-wrap">
            <button className={btn2Cls} onClick={() => run([{ op: 'rotate', degrees: 90 }])}>Rotate 90°</button>
            <button className={btn2Cls} onClick={() => run([{ op: 'flip', axis: 'horizontal' }])}>Flip</button>
          </div>
        </Section>
        <Section title="Adjust">
          {ADJUST.map(([k, d]) => <Field key={k} label={`${k} ${adj[k]}`}><input type="range" min={k === 'temperature' ? -1 : 0} max={k === 'temperature' ? 1 : 2} step="0.05" value={adj[k]} onChange={(e) => setAdj({ ...adj, [k]: +e.target.value })} className="w-full" /></Field>)}
          <button className={btn2Cls} onClick={() => run([{ op: 'adjust', ...adj }])}>Apply</button>
          <div className="flex flex-wrap gap-2 mt-3">{['grayscale', 'sepia', 'sharpen', 'blur', 'vignette', 'posterize'].map((n) => <button key={n} className={btn2Cls} onClick={() => run([{ op: 'filter', name: n }])}>{n}</button>)}</div>
        </Section>
        <Section title="AI tools">
          <div className="flex flex-wrap gap-2">
            <button className={btn2Cls} onClick={() => run([{ op: 'remove_background' }])}>Remove background</button>
            <button className={btn2Cls} onClick={() => up(false)}>Upscale 2×</button>
            <button className={btn2Cls} onClick={() => up(true)}>Upscale 2× + AI detail</button>
            <button className={btn2Cls} onClick={() => vary('subtle')}>4 subtle variations</button>
            <button className={btn2Cls} onClick={() => vary('strong')}>4 strong variations</button>
          </div>
        </Section>
      </div>
    </div>
  );
}

function ComposeTab({ api, onOpen, info }) {
  const [canvas, setCanvas] = useState({ width: 1024, height: 576, background: '#000000' });
  const [layers, setLayers] = useState([]);
  const [h, setH] = useState({ harmonize: false, prompt: '', strength: 0.35, engine: info.default_engine });
  const [result, setResult] = useState(null);
  const [jobs, track] = useJobPoll(api);
  const add = () => setLayers([...layers, { image_id: '', x: 0, y: 0, scale: 1, rotation: 0, opacity: 1, blend: 'normal', remove_background: false }]);
  const upd = (i, k, v) => setLayers(layers.map((l, j) => (j === i ? { ...l, [k]: v } : l)));
  const go = async () => {
    try {
      const r = await api.post('/cvision/compose', { ...canvas, width: +canvas.width, height: +canvas.height, layers: layers.filter((l) => l.image_id).map((l) => ({ ...l, x: +l.x, y: +l.y, scale: +l.scale, rotation: +l.rotation, opacity: +l.opacity })), ...h, strength: +h.strength });
      setResult(r.data.image); if (r.data.job) track(r.data.job);
    } catch (e) { apiError(e); }
  };
  return (
    <div className="grid lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2">
        <Section title="Layers (bottom to top)" right={<button className={btn2Cls} onClick={add}>Add layer</button>}>
          {layers.map((l, i) => (
            <div key={i} className="border border-white/10 rounded p-3 mb-3">
              <ImagePicker api={api} value={l.image_id} onChange={(v) => upd(i, 'image_id', v)} label={`Layer ${i + 1}`} />
              <div className="grid grid-cols-6 gap-2">
                {['x', 'y', 'scale', 'rotation', 'opacity'].map((k) => <Field key={k} label={k}><input className={inputCls} value={l[k]} onChange={(e) => upd(i, k, e.target.value)} /></Field>)}
                <Field label="blend"><select className={inputCls} value={l.blend} onChange={(e) => upd(i, 'blend', e.target.value)}>{['normal', 'multiply', 'screen', 'overlay', 'lighten', 'darken'].map((b) => <option key={b}>{b}</option>)}</select></Field>
              </div>
              <label className="text-sm text-slate-300 flex gap-2 items-center"><input type="checkbox" checked={l.remove_background} onChange={(e) => upd(i, 'remove_background', e.target.checked)} /> Cut out the subject</label>
            </div>
          ))}
        </Section>
        {result && <Section title="Composition"><img src={src(result.url)} alt="" className="max-h-96 rounded cursor-pointer" onClick={() => onOpen(result)} /></Section>}
        <JobList jobs={jobs} onPick={onOpen} />
      </div>
      <div>
        <Section title="Canvas">
          <div className="grid grid-cols-3 gap-2">{['width', 'height', 'background'].map((k) => <Field key={k} label={k}><input className={inputCls} value={canvas[k]} onChange={(e) => setCanvas({ ...canvas, [k]: e.target.value })} /></Field>)}</div>
          <label className="text-sm text-slate-300 flex gap-2 items-center mb-2"><input type="checkbox" checked={h.harmonize} onChange={(e) => setH({ ...h, harmonize: e.target.checked })} /> Blend layers into one scene with AI</label>
          {h.harmonize && <>
            <Field label="Scene prompt"><input className={inputCls} value={h.prompt} onChange={(e) => setH({ ...h, prompt: e.target.value })} /></Field>
            <Field label="Engine"><select className={inputCls} value={h.engine} onChange={(e) => setH({ ...h, engine: e.target.value })}>{info.engines.map((e) => <option key={e.name} value={e.name}>{e.label}</option>)}</select></Field>
            <Field label={`Blend strength ${h.strength}`}><input type="range" min="0.05" max="0.8" step="0.05" value={h.strength} onChange={(e) => setH({ ...h, strength: e.target.value })} className="w-full" /></Field>
          </>}
          <button className={btnCls} onClick={go} disabled={!layers.some((l) => l.image_id)}>Build composition</button>
        </Section>
      </div>
    </div>
  );
}

function LibraryTab({ api, onOpen }) {
  const [data, setData] = useState({ total: 0, items: [] });
  const [q, setQ] = useState('');
  const load = useCallback(() => api.get(`/cvision/library?limit=120${q ? `&q=${encodeURIComponent(q)}` : ''}`).then((r) => setData(r.data)).catch((e) => apiError(e)), [api, q]);
  useEffect(() => { load(); }, [load]);
  const upload = async (e) => { const fd = new FormData(); fd.append('file', e.target.files[0]); try { await api.post('/cvision/upload', fd); load(); } catch (er) { apiError(er); } };
  const fav = async (im) => { await api.patch(`/cvision/images/${im.id}`, { favorite: !im.favorite }); load(); };
  const del = async (im) => { if (window.confirm('Delete this image from the library?')) { await api.delete(`/cvision/images/${im.id}`); load(); } };
  return (
    <Section title={`Library (${data.total})`} right={<div className="flex gap-2"><input className={inputCls} placeholder="Search prompts" value={q} onChange={(e) => setQ(e.target.value)} /><label className={btn2Cls}>Upload<input type="file" accept="image/*" hidden onChange={upload} /></label></div>}>
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
        {data.items.map((im) => (
          <div key={im.id} className="rounded border border-white/10 overflow-hidden bg-black/30">
            <img src={src(im.thumb_url)} alt="" className="w-full aspect-square object-cover cursor-pointer" onClick={() => onOpen(im)} />
            <div className="p-2 text-[11px] text-slate-400">
              <div className="truncate">{im.recipe?.user_prompt || im.recipe?.task}</div>
              <div>{im.recipe?.engine} · seed {im.recipe?.seed ?? '-'}</div>
              <div className="flex gap-2 mt-1"><button onClick={() => fav(im)}>{im.favorite ? '★' : '☆'}</button><a href={src(im.url)} download className="hover:text-white">Download</a><button onClick={() => del(im)} className="text-red-400">Delete</button></div>
            </div>
          </div>
        ))}
      </div>
    </Section>
  );
}

function CharactersTab({ api }) {
  const [list, setList] = useState([]);
  const [f, setF] = useState({ name: '', description: '', seed: '', reference_image_ids: [] });
  const load = useCallback(() => api.get('/cvision/characters').then((r) => setList(r.data)).catch(() => {}), [api]);
  useEffect(() => { load(); }, [load]);
  const save = async () => { try { await api.post('/cvision/characters', { ...f, seed: f.seed === '' ? null : +f.seed }); setF({ name: '', description: '', seed: '', reference_image_ids: [] }); load(); } catch (e) { apiError(e); } };
  return (
    <div className="grid lg:grid-cols-2 gap-6">
      <Section title="New character">
        <p className="text-xs text-slate-400 mb-3">A character keeps one locked description, seed and reference sheet, so every image of them starts from the same look.</p>
        <Field label="Name"><input className={inputCls} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Locked description"><textarea className={`${inputCls} h-24`} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
        <Field label="Locked seed"><input className={inputCls} value={f.seed} onChange={(e) => setF({ ...f, seed: e.target.value })} /></Field>
        <ImagePicker api={api} label="Reference sheet" value={f.reference_image_ids[0]} onChange={(v) => setF({ ...f, reference_image_ids: v ? [v] : [] })} />
        <button className={btnCls} onClick={save} disabled={!f.name}>Save character</button>
      </Section>
      <Section title="Characters">{list.map((c) => <div key={c.id} className="mb-3 text-sm"><b>{c.name}</b> · seed {c.seed ?? '-'}<div className="text-slate-400 text-xs">{c.description}</div></div>)}</Section>
    </div>
  );
}

export default function CVision() {
  const { api } = useAuth();
  const [tab, setTab] = useState('generate');
  const [info, setInfo] = useState(null);
  const [image, setImage] = useState(null);
  useEffect(() => { api.get('/cvision/info').then((r) => setInfo(r.data)).catch((e) => apiError(e, 'CVision is not available')); }, [api]);
  const open = (im) => { setImage(im); setTab('edit'); };
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <StudiosNav />
      <div className="px-6 pt-5 flex items-center gap-6">
        <h1 className="text-2xl font-bold text-fuchsia-300">CVision</h1>
        <div className="flex gap-1">{TABS.map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`px-3 py-1.5 rounded text-sm ${tab === k ? 'bg-white/15 text-white' : 'text-slate-400 hover:text-white'}`}>{l}</button>)}</div>
      </div>
      <div className="p-6">
        {!info ? <p className="text-slate-400">Loading…</p> : <>
          {tab === 'generate' && <GenerateTab api={api} info={info} onOpen={open} />}
          {tab === 'improve' && <SelfImproveTab api={api} info={info} />}
          {tab === 'edit' && <EditTab api={api} image={image} setImage={setImage} />}
          {tab === 'compose' && <ComposeTab api={api} info={info} onOpen={open} />}
          {tab === 'library' && <LibraryTab api={api} onOpen={open} />}
          {tab === 'characters' && <CharactersTab api={api} />}
        </>}
      </div>
    </div>
  );
}
