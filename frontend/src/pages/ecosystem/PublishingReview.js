// FlixSyncTV admin: review what CreatorOne Studios submitted, and age-verification decisions.
import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '@/App';
import { Field, Section, apiError, btnCls, btn2Cls, inputCls } from './ui';

export default function PublishingReview() {
  const { api } = useAuth();
  const [status, setStatus] = useState('pending_review');
  const [queue, setQueue] = useState([]);
  const [detail, setDetail] = useState(null);
  const [override, setOverride] = useState('');
  const [reason, setReason] = useState('');
  const [uid, setUid] = useState('');
  const [method, setMethod] = useState('manual_id_review');

  const load = useCallback(() => {
    api.get('/distribution/review', { params: { status } }).then(r => setQueue(r.data)).catch(e => apiError(e));
  }, [api, status]);
  useEffect(() => { load(); }, [load]);

  const open = async (id) => { try { setDetail((await api.get(`/distribution/review/${id}`)).data); } catch (e) { apiError(e); } };
  const approve = async () => {
    try { await api.post(`/distribution/review/${detail.package_id}/approve`, { rating_override: override || null }); setDetail(null); load(); }
    catch (e) { apiError(e); }
  };
  const reject = async () => {
    try { await api.post(`/distribution/review/${detail.package_id}/reject`, { reason }); setDetail(null); load(); }
    catch (e) { apiError(e); }
  };
  const verify = async (ok) => {
    try { await api.post(`/viewer-safety/admin/age/${uid}`, { approve: ok, method }); setUid(''); }
    catch (e) { apiError(e); }
  };

  const pkg = detail?.package;
  return (
    <div className="min-h-screen bg-slate-950 text-white p-6 max-w-5xl">
      <h1 className="text-2xl font-bold mb-5">Publishing review</h1>
      <Section title="Submissions from CreatorOne Studios" right={
        <select className={inputCls + ' w-48'} value={status} onChange={e => setStatus(e.target.value)}>
          {['pending_review', 'approved', 'rejected'].map(s => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}
        </select>}>
        {queue.length === 0 && <p className="text-sm text-slate-400">Nothing here.</p>}
        {queue.map(q => (
          <button key={q.package_id} onClick={() => open(q.package_id)} className="block w-full text-left rounded bg-white/5 hover:bg-white/10 px-4 py-2 mb-2 text-sm">
            <b>{q.title}</b> · {q.destination} · {q.rating} · {q.status}{q.release_at ? ` · releases ${q.release_at}` : ''}
          </button>
        ))}
      </Section>
      {pkg && (
        <Section title={`Review: ${pkg.metadata.title}`}>
          <p className="text-sm text-slate-300 mb-2">{pkg.metadata.synopsis}</p>
          <p className="text-sm text-slate-400 mb-3">Destination {pkg.destination}{pkg.section ? ` / ${pkg.section}` : ''}{pkg.theater_slug ? ` / ${pkg.theater_slug}` : ''} ·
            rated {pkg.metadata.rating} · {pkg.units.length} unit(s) · from {pkg.creator?.display_name}</p>
          {detail.status === 'pending_review' && (
            <div className="grid md:grid-cols-2 gap-4">
              <div>
                <Field label="Stricter rating (optional)"><input className={inputCls} value={override} onChange={e => setOverride(e.target.value)} placeholder="e.g. R" /></Field>
                <button className={btnCls} onClick={approve}>Approve and import</button>
              </div>
              <div>
                <Field label="Reason for rejecting"><input className={inputCls} value={reason} onChange={e => setReason(e.target.value)} /></Field>
                <button className={btn2Cls} onClick={reject} disabled={!reason}>Reject</button>
              </div>
            </div>
          )}
        </Section>
      )}
      <Section title="Age verification">
        <p className="text-sm text-slate-400 mb-3">Record the result of an ID check you did. A declared age under 18 can't be verified.</p>
        <div className="grid md:grid-cols-3 gap-3">
          <Field label="Account id"><input className={inputCls} value={uid} onChange={e => setUid(e.target.value)} /></Field>
          <Field label="How it was checked"><input className={inputCls} value={method} onChange={e => setMethod(e.target.value)} /></Field>
        </div>
        <div className="flex gap-2"><button className={btnCls} disabled={!uid} onClick={() => verify(true)}>Verified adult</button>
          <button className={btn2Cls} disabled={!uid} onClick={() => verify(false)}>Not verified</button></div>
      </Section>
    </div>
  );
}
