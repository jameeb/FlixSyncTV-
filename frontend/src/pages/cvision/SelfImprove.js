// CVision self-evaluation: generate -> inspect -> fix -> compare, with the user's feedback driving what it learns.
// Talks to /api/cvision/self/* (the work runs on the C1 service).
import { useCallback, useEffect, useState } from 'react';
import { BACKEND_URL, Field, Section, apiError, btn2Cls, btnCls, inputCls } from '@/pages/ecosystem/ui';

const AREA_LABEL = {
  facial_anatomy_identity: 'Face', body_proportions: 'Body proportions', hands_limbs: 'Hands and limbs',
  object_geometry: 'Object shapes', environment_detail: 'Environment detail', lighting_shadows: 'Lighting and shadows',
  reflections_materials: 'Reflections and materials', texture_detail: 'Texture and fine detail',
  camera_composition: 'Composition', depth_perspective: 'Depth and perspective', cinematic_realism: 'Looks real',
  color_accuracy: 'Colour', prompt_accuracy: 'Follows the prompt', character_consistency: 'Character match',
  artifacts: 'Glitches', style_match: 'Style',
};
const VERDICT = { pass: 'Passed', needs_fix: 'Needs fixing', fail: 'Failed', uncertain: 'Not sure' };
const src = (u) => (u ? `${BACKEND_URL}${u}` : '');

function Bar({ v }) {
  if (v === null || v === undefined) return <span className="text-slate-500 text-xs">not measured</span>;
  const pct = Math.round(v * 100);
  const col = v >= 0.5 ? 'bg-emerald-500' : v >= 0.25 ? 'bg-amber-500' : 'bg-red-500';
  return <span className="inline-flex items-center gap-2"><span className="w-24 h-2 bg-white/10 rounded"><span className={`block h-2 rounded ${col}`} style={{ width: `${pct}%` }} /></span><span className="text-xs">{pct}</span></span>;
}

export function Report({ report }) {
  if (!report) return null;
  const cats = report.categories || {};
  return (
    <div className="text-sm">
      <div className="mb-2">Overall <Bar v={report.overall} /> · <b>{VERDICT[report.verdict] || report.verdict}</b>
        <span className="text-xs text-slate-500"> (scores are percentiles against real pictures)</span></div>
      <table className="w-full text-xs mb-3"><tbody>
        {Object.entries(cats).map(([k, c]) => (
          <tr key={k} className="border-t border-white/5"><td className="py-1 pr-2">{AREA_LABEL[k] || k}</td>
            <td><Bar v={c.measured ? c.score : null} /></td>
            <td className="text-slate-500">{c.measured ? (c.weakest ? `weakest: ${c.weakest}` : c.kind) : c.reason}</td></tr>
        ))}
      </tbody></table>
      {report.defects?.length > 0 && <div className="text-xs"><b>Problems found</b>
        <ul className="list-disc ml-5">{report.defects.slice(0, 8).map((d, i) => <li key={i}>{d.note} <span className="text-slate-500">({Math.round(d.severity * 100)}%{d.box ? ', region marked' : ''})</span></li>)}</ul></div>}
    </div>
  );
}

function Feedback({ api, genId, otherId, onDone }) {
  const [text, setText] = useState('');
  const [lockName, setLockName] = useState('');
  const [res, setRes] = useState(null);
  const send = async (body) => {
    try { const r = await api.post('/cvision/self/feedback', { gen_id: genId, ...body }); setRes(r.data); onDone && onDone(); } catch (e) { apiError(e); }
  };
  return (
    <div className="mt-3 space-y-2">
      <div className="flex flex-wrap gap-2">
        <button className={btnCls} onClick={() => send({ approve: true, text })}>Approve</button>
        <button className={btn2Cls} onClick={() => send({ approve: false, text })}>Reject</button>
        <button className={btn2Cls} onClick={() => send({ text: text || 'looks artificial' })}>Looks artificial</button>
        {[1, 2, 3, 4, 5].map((n) => <button key={n} className={btn2Cls} onClick={() => send({ rating: n, text })}>{n}★</button>)}
        {otherId && <button className={btn2Cls} onClick={() => send({ prefer_over: otherId, text })}>This one is better</button>}
      </div>
      <input className={inputCls} placeholder="What's wrong or right (e.g. hands are wrong, too dark, love this style)" value={text} onChange={(e) => setText(e.target.value)} />
      <div className="flex gap-2"><input className={inputCls} placeholder="Name to keep this character / look" value={lockName} onChange={(e) => setLockName(e.target.value)} />
        <button className={btn2Cls} disabled={!lockName} onClick={() => send({ approve: true, text, lock: { kind: 'character', name: lockName } })}>Approve and keep this look</button></div>
      {res && <div className="text-xs text-slate-300">Saved as <b>{res.bucket?.replace('_', ' ')}</b>{res.explanation?.summary ? `. What made it look wrong: ${res.explanation.summary}` : ''}{res.lock_id ? '. Look kept.' : ''}</div>}
    </div>
  );
}

export default function SelfImproveTab({ api, info }) {
  const [f, setF] = useState({ prompt: '', style: 'none', candidates: 2, rounds: 2, lock_id: '' });
  const [busy, setBusy] = useState(false);
  const [r, setR] = useState(null);
  const [locks, setLocks] = useState([]);
  const [hist, setHist] = useState({ items: [], buckets: {} });
  const [status, setStatus] = useState(null);
  const load = useCallback(() => {
    api.get('/cvision/self/locks').then((x) => setLocks(x.data.locks)).catch(() => {});
    api.get('/cvision/self/history?limit=40').then((x) => setHist(x.data)).catch(() => {});
    api.get('/cvision/self/status').then((x) => setStatus(x.data)).catch(() => {});
  }, [api]);
  useEffect(() => { load(); }, [load]);
  const run = async () => {
    setBusy(true); setR(null);
    try { const x = await api.post('/cvision/self/improve', { ...f, lock_id: f.lock_id || null }); setR(x.data); load(); } catch (e) { apiError(e); }
    setBusy(false);
  };
  return (
    <div className="grid lg:grid-cols-3 gap-6">
      <Section title="Generate and improve">
        <p className="text-xs text-slate-400 mb-3">CVision makes the picture, checks it, fixes what it finds, and keeps a fix only if it measures better. Your feedback teaches it.</p>
        <Field label="Prompt"><textarea className={`${inputCls} h-24`} value={f.prompt} onChange={(e) => setF({ ...f, prompt: e.target.value })} /></Field>
        <Field label="Style"><select className={inputCls} value={f.style} onChange={(e) => setF({ ...f, style: e.target.value })}>{(info.styles || []).map((s) => <option key={s.id || s} value={s.id || s}>{s.label || s.id || s}</option>)}</select></Field>
        <Field label="Kept look"><select className={inputCls} value={f.lock_id} onChange={(e) => setF({ ...f, lock_id: e.target.value })}><option value="">none</option>{locks.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}</select></Field>
        <div className="grid grid-cols-2 gap-2">
          <Field label="First tries"><input className={inputCls} type="number" min="1" max="6" value={f.candidates} onChange={(e) => setF({ ...f, candidates: +e.target.value })} /></Field>
          <Field label="Fix rounds"><input className={inputCls} type="number" min="0" max="4" value={f.rounds} onChange={(e) => setF({ ...f, rounds: +e.target.value })} /></Field>
        </div>
        <button className={btnCls} disabled={busy || !f.prompt} onClick={run}>{busy ? 'Working…' : 'Generate and improve'}</button>
        {status && <div className="text-xs text-slate-400 mt-4">Serving model: {status.champion || 'latest'} · pictures: {Object.entries(status.buckets || {}).map(([k, v]) => `${k.replace('_', ' ')} ${v}`).join(', ') || 'none yet'}</div>}
      </Section>
      <Section title="Result">
        {!r ? <p className="text-slate-500 text-sm">No result yet.</p> : <>
          <div className="grid grid-cols-2 gap-2 mb-2">
            <div><div className="text-xs text-slate-400">First try · {Math.round(r.first.score * 100)}</div><img src={src(r.first.image.url)} alt="" className="w-full rounded" /></div>
            <div><div className="text-xs text-slate-400">{r.improved ? 'Improved' : 'Kept (no fix measured better)'} · {Math.round(r.best.score * 100)}</div><img src={src(r.best.image.url)} alt="" className="w-full rounded" /></div>
          </div>
          <details className="text-xs text-slate-400 mb-2"><summary>What it did</summary><ul className="list-disc ml-5">{r.trace.map((t, i) => <li key={i}>{t}</li>)}</ul></details>
          <Report report={r.best.report} />
          <Feedback api={api} genId={r.best.gen_id} otherId={r.improved ? r.first.gen_id : null} onDone={load} />
        </>}
      </Section>
      <Section title="History">
        <div className="text-xs text-slate-400 mb-2">{Object.entries(hist.buckets || {}).map(([k, v]) => `${k.replace('_', ' ')}: ${v}`).join(' · ')}</div>
        <div className="space-y-1 max-h-[600px] overflow-auto">{hist.items.map((g) => (
          <div key={g.id} className="text-xs border-b border-white/5 py-1"><span className="text-slate-300">{g.prompt?.slice(0, 60)}</span>
            <div className="text-slate-500">{g.action} · {g.bucket?.replace('_', ' ')} · {g.overall != null ? Math.round(g.overall * 100) : '-'} · {g.model_version}</div></div>))}</div>
      </Section>
    </div>
  );
}
