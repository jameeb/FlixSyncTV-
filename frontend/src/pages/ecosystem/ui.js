// Small shared pieces for the ecosystem pages (FlixSyncTV viewer pages and CreatorOne Studios pages).
import { toast } from 'sonner';

export const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || '';

export function apiError(err, fallback = 'Something went wrong') {
  const d = err?.response?.data?.detail;
  const msg = typeof d === 'string' ? d : d?.message || fallback;
  toast.error(msg);
  return msg;
}

export function Section({ title, children, right }) {
  return (
    <section className="rounded-xl border border-white/10 bg-white/5 p-5 mb-5">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-semibold text-white">{title}</h2>
        {right}
      </div>
      {children}
    </section>
  );
}

export function Field({ label, children }) {
  return (
    <label className="block text-sm text-slate-300 mb-3">
      <span className="block mb-1">{label}</span>
      {children}
    </label>
  );
}

export const inputCls = 'w-full rounded-md bg-slate-900 border border-white/15 px-3 py-2 text-white text-sm';
export const btnCls = 'rounded-md bg-fuchsia-600 hover:bg-fuchsia-500 px-4 py-2 text-sm font-medium text-white disabled:opacity-50';
export const btn2Cls = 'rounded-md border border-white/20 hover:bg-white/10 px-3 py-1.5 text-sm text-white disabled:opacity-50';

export const STAGE_LABELS = {
  idea: 'Idea', story_intelligence: 'Story Intelligence', seasonmaker: 'SeasonMaker', moviemaker: 'MovieMaker + Director AI',
  panelverse_creator: 'PanelVerse Creator', pictureme: 'PictureMe', generation: 'CreatorOne / OmniAnime',
  easyedit: 'EasyEdit', publish: 'Publish',
};

export function StatusPill({ status }) {
  const c = { done: 'bg-emerald-600', in_progress: 'bg-amber-600', pending: 'bg-slate-600', skipped: 'bg-slate-800 text-slate-400' }[status] || 'bg-slate-600';
  return <span className={`text-xs px-2 py-0.5 rounded-full text-white ${c}`}>{(status || '').replace('_', ' ')}</span>;
}
