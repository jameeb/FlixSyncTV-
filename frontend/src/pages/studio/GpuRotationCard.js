import { useState, useEffect, useCallback } from 'react';
import { Zap, Play, SkipForward, XCircle, DollarSign, Loader2, AlertTriangle, CheckCircle2, Package, Plus, Copy, Rocket } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { toast } from 'sonner';

const KIND_COLOR = {
  free: 'text-emerald-300',
  paid: 'text-amber-300',
};

const AUTOMATION_BADGE = {
  api: { label: 'API', tone: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' },
  partial: { label: 'Partial', tone: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30' },
  manual: { label: 'Manual', tone: 'bg-slate-600/20 text-slate-400 border-slate-600/40' },
};

function formatMinutes(m) {
  if (m == null) return '—';
  if (m < 60) return `${m}m`;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
}

const GpuRotationCard = ({ api }) => {
  const [state, setState] = useState(null);
  const [ledger, setLedger] = useState(null);
  const [vast, setVast] = useState(null);
  const [kaggle, setKaggle] = useState(null);
  const [models, setModels] = useState([]);
  const [newHandle, setNewHandle] = useState('');
  const [deployPrompt, setDeployPrompt] = useState('');
  const [deploying, setDeploying] = useState(false);
  const [pushedKernels, setPushedKernels] = useState([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const results = await Promise.allSettled([
      api.get('/gpu/rotation/state'),
      api.get('/gpu/rotation/ledger', { params: { limit: 8 } }),
      api.get('/gpu/rotation/vast/test'),
      api.get('/gpu/rotation/kaggle/status'),
      api.get('/gpu/rotation/models'),
      api.get('/gpu/rotation/kaggle/kernels'),
    ]);
    if (results[0].status === 'fulfilled') setState(results[0].value.data);
    if (results[1].status === 'fulfilled') setLedger(results[1].value.data);
    if (results[2].status === 'fulfilled') setVast(results[2].value.data);
    if (results[3].status === 'fulfilled') setKaggle(results[3].value.data);
    if (results[4].status === 'fulfilled') setModels(results[4].value.data.models || []);
    if (results[5].status === 'fulfilled') setPushedKernels(results[5].value.data.kernels || []);
  }, [api]);

  useEffect(() => {
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, [load]);

  const doAction = async (fn, label) => {
    setBusy(true);
    try {
      await fn();
      toast.success(label);
      await load();
    } catch (e) {
      toast.error(`${label} failed: ${e.response?.data?.detail || e.message}`);
    } finally {
      setBusy(false);
    }
  };

  if (!state) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-4" data-testid="gpu-rotation-loading">
        <div className="flex items-center gap-2 text-xs text-gray-500">
          <Loader2 className="w-3 h-3 animate-spin" /> Loading GPU rotation…
        </div>
      </div>
    );
  }

  const s = state.state;
  const rotation = state.rotation_order || [];
  const platforms = state.platforms || {};
  const activeId = s.current_platform;
  const nextId = state.next_platform;
  const exhausted = new Set(s.exhausted_this_week || []);
  const active = activeId ? platforms[activeId] : null;
  const minsLeft = state.minutes_remaining;
  const alarm = state.should_transition;

  return (
    <div
      className="rounded-xl border border-slate-800 bg-slate-900/40 p-4"
      data-testid="gpu-rotation-card"
    >
      <div className="flex items-center gap-2 mb-3">
        <Zap className="w-4 h-4 text-cyan-300" />
        <h2 className="text-[10px] uppercase tracking-widest text-gray-400">GPU Rotation</h2>
        <span className="ml-auto text-[9px] text-gray-500">
          Switches {state.transition_lead_minutes}m before timeout · auto-uploads to Vault
        </span>
      </div>

      {/* Active session strip */}
      <div
        className={`rounded-lg border p-3 mb-3 ${alarm ? 'border-amber-500/50 bg-amber-500/5' : activeId ? 'border-emerald-500/40 bg-emerald-500/5' : 'border-slate-800 bg-slate-950/40'}`}
        data-testid="gpu-rotation-active"
      >
        <div className="flex items-center gap-2 mb-1">
          {alarm ? (
            <AlertTriangle className="w-3.5 h-3.5 text-amber-300" />
          ) : activeId ? (
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-300" />
          ) : (
            <XCircle className="w-3.5 h-3.5 text-gray-500" />
          )}
          <span className="text-xs font-semibold" data-testid="gpu-rotation-active-name">
            {active ? active.display : 'No active session'}
          </span>
          {active && (
            <span className={`text-[9px] uppercase tracking-wider ${KIND_COLOR[active.kind]}`}>
              {active.kind}
            </span>
          )}
          <span className="ml-auto text-[10px] text-gray-400 font-mono" data-testid="gpu-rotation-time">
            {activeId ? `${formatMinutes(minsLeft)} left` : '—'}
          </span>
        </div>
        {alarm && (
          <p className="text-[10px] text-amber-300 mt-1">
            Timeout imminent — the scheduler will auto-rotate to <span className="font-semibold">{platforms[nextId]?.display}</span> at the next tick.
          </p>
        )}
        <div className="flex items-center gap-2 mt-2 flex-wrap">
          {activeId ? (
            <>
              <Button
                size="sm" variant="outline" disabled={busy}
                onClick={() => doAction(() => api.post('/gpu/rotation/transition'), 'Transitioned')}
                className="h-6 text-[10px] px-2 border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10"
                data-testid="gpu-rotation-transition-btn"
              >
                <SkipForward className="w-3 h-3 mr-1" /> Next platform
              </Button>
              <Button
                size="sm" variant="outline" disabled={busy}
                onClick={() => doAction(() => api.post('/gpu/rotation/session/end'), 'Session ended')}
                className="h-6 text-[10px] px-2 border-slate-700 text-gray-400 hover:bg-slate-800"
                data-testid="gpu-rotation-end-btn"
              >
                <XCircle className="w-3 h-3 mr-1" /> End session
              </Button>
            </>
          ) : (
            <Button
              size="sm" disabled={busy}
              onClick={() => doAction(() => api.post('/gpu/rotation/session/start', {}), `Started on ${platforms[nextId]?.display || nextId}`)}
              className="h-6 text-[10px] px-2 bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/30"
              data-testid="gpu-rotation-start-btn"
            >
              <Play className="w-3 h-3 mr-1" /> Start · {platforms[nextId]?.display || nextId}
            </Button>
          )}
        </div>
      </div>

      {/* Rotation timeline */}
      <div className="mb-3">
        <p className="text-[9px] uppercase tracking-widest text-gray-500 mb-1.5">Rotation order</p>
        <div className="flex items-center gap-1 flex-wrap" data-testid="gpu-rotation-order">
          {rotation.map((pid) => {
            const p = platforms[pid];
            const isActive = pid === activeId;
            const isExhausted = exhausted.has(pid);
            const badge = AUTOMATION_BADGE[p?.automation] || AUTOMATION_BADGE.manual;
            return (
              <div
                key={pid}
                className={`flex items-center gap-1.5 rounded-md border px-2 py-1 text-[10px] ${
                  isActive ? 'border-emerald-500/60 bg-emerald-500/10 text-emerald-200'
                  : isExhausted ? 'border-rose-500/30 bg-rose-500/5 text-rose-400 line-through'
                  : 'border-slate-800 bg-slate-950/50 text-gray-400'
                }`}
                data-testid={`gpu-rotation-slot-${pid}`}
              >
                <span className="font-semibold">{p?.display || pid}</span>
                <span className={`text-[8px] uppercase px-1 rounded border ${badge.tone}`}>{badge.label}</span>
                {!isExhausted && !isActive && (
                  <button
                    type="button"
                    onClick={() => doAction(() => api.post('/gpu/rotation/quota/exhaust', { platform: pid }), `Marked ${p?.display || pid} exhausted`)}
                    className="text-rose-300/60 hover:text-rose-300 ml-0.5"
                    title="Mark this platform out of quota for the week"
                    data-testid={`gpu-rotation-exhaust-${pid}`}
                    disabled={busy}
                  >
                    <XCircle className="w-2.5 h-2.5" />
                  </button>
                )}
              </div>
            );
          })}
          <div
            className={`flex items-center gap-1 rounded-md border px-2 py-1 text-[10px] border-amber-500/30 bg-amber-500/5 text-amber-300 ${nextId === 'vast_ai' ? 'ring-1 ring-amber-500/60' : ''}`}
            data-testid="gpu-rotation-slot-vast_ai"
          >
            <span className="font-semibold">Vast.ai fallback</span>
            <span className="text-[8px]">${platforms.vast_ai?.hourly_cost_usd?.toFixed(3)}/hr</span>
          </div>
        </div>
      </div>

      {/* Vast.ai + Kaggle status */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-2 mb-3">
        <div className="rounded-md border border-slate-800 bg-slate-950/50 px-2.5 py-1.5 text-[10px]" data-testid="gpu-rotation-vast">
          <div className="flex items-center gap-1.5">
            <span className={`w-1.5 h-1.5 rounded-full ${vast?.connected ? 'bg-emerald-400' : 'bg-rose-400'}`} />
            <span className="font-semibold">Vast.ai API</span>
            <span className="ml-auto text-[9px] text-gray-500">{vast?.connected ? 'ready' : 'blocked'}</span>
          </div>
          <p className="text-[9px] text-gray-500 mt-0.5 truncate" title={vast?.message}>{vast?.message || 'checking…'}</p>
        </div>
        <div className="rounded-md border border-slate-800 bg-slate-950/50 px-2.5 py-1.5 text-[10px]" data-testid="gpu-rotation-kaggle">
          <div className="flex items-center gap-1.5">
            <span className={`w-1.5 h-1.5 rounded-full ${kaggle?.authenticated ? 'bg-emerald-400' : 'bg-rose-400'}`} />
            <span className="font-semibold">Kaggle API</span>
            <span className="ml-auto text-[9px] text-gray-500">{kaggle?.authenticated ? `${kaggle.kernels_owned ?? 0} kernels` : 'blocked'}</span>
          </div>
          <p className="text-[9px] text-gray-500 mt-0.5 truncate" title={kaggle?.message}>
            {kaggle?.username ? `@${kaggle.username}` : ''} · {kaggle?.quota_hours_hint || kaggle?.message || 'checking…'}
          </p>
        </div>
        <div className="rounded-md border border-slate-800 bg-slate-950/50 px-2.5 py-1.5 text-[10px]" data-testid="gpu-rotation-ledger">
          <div className="flex items-center gap-1.5">
            <DollarSign className="w-3 h-3 text-amber-300" />
            <span className="font-semibold">Paid total this ledger</span>
            <span className="ml-auto text-amber-300 font-mono">${(ledger?.paid_total_usd || 0).toFixed(3)}</span>
          </div>
          <p className="text-[9px] text-gray-500 mt-0.5">{ledger?.session_count || 0} sessions logged</p>
        </div>
      </div>

      {/* Recent sessions */}
      {ledger?.sessions?.length > 0 && (
        <div className="mb-3">
          <p className="text-[9px] uppercase tracking-widest text-gray-500 mb-1.5">Recent sessions</p>
          <div className="space-y-1" data-testid="gpu-rotation-sessions">
            {ledger.sessions.slice(0, 4).map((sess) => (
              <div
                key={sess.session_id}
                className="flex items-center gap-2 text-[10px] rounded-md bg-slate-950/50 px-2 py-1"
                data-testid={`gpu-rotation-session-${sess.session_id.slice(0, 8)}`}
              >
                <span className={`w-1.5 h-1.5 rounded-full ${sess.ended_at ? 'bg-slate-600' : 'bg-emerald-400 animate-pulse'}`} />
                <span className="font-semibold truncate max-w-[140px]">{platforms[sess.platform]?.display || sess.platform}</span>
                <span className={`text-[9px] ${KIND_COLOR[sess.kind]}`}>{sess.kind}</span>
                <span className="ml-auto text-gray-500 font-mono text-[9px]">{sess.started_at?.slice(11, 16)}</span>
                {sess.cost_usd > 0 && <span className="text-amber-300 font-mono">${sess.cost_usd.toFixed(3)}</span>}
                {sess.vault_uploaded && <span className="text-cyan-400 text-[9px]" title="Uploaded to Nextcloud">↑</span>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Deploy to Kaggle */}
      <div className="mb-3">
        <div className="flex items-center gap-2 mb-1.5">
          <Rocket className="w-3 h-3 text-emerald-300" />
          <p className="text-[9px] uppercase tracking-widest text-gray-500">Deploy to Kaggle</p>
          <span className="text-[9px] text-gray-600">— pushes a WAN 2.2 T2V render kernel with your prompt</span>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const prompt = deployPrompt.trim();
            if (!prompt) return;
            setDeploying(true);
            api.post('/gpu/rotation/kaggle/kernel/push', { prompt })
              .then((r) => {
                toast.success(`Kernel queued: ${r.data.ref || r.data.kernelId}`);
                setDeployPrompt('');
                load();
              })
              .catch((e) => toast.error(`Deploy failed: ${e.response?.data?.detail || e.message}`))
              .finally(() => setDeploying(false));
          }}
          className="flex items-center gap-1.5 mb-2"
        >
          <Input
            value={deployPrompt}
            onChange={(e) => setDeployPrompt(e.target.value)}
            placeholder="Prompt — e.g. a cinematic aerial shot of a coastal city at golden hour, IMAX quality"
            className="h-7 text-[11px] bg-slate-950 border-slate-800 flex-1"
            data-testid="gpu-rotation-deploy-input"
          />
          <Button
            type="submit" size="sm" disabled={deploying || !deployPrompt.trim()}
            className="h-7 text-[11px] px-2 bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/30"
            data-testid="gpu-rotation-deploy-btn"
          >
            {deploying ? <Loader2 className="w-3 h-3 mr-1 animate-spin" /> : <Rocket className="w-3 h-3 mr-1" />}
            Push
          </Button>
        </form>
        {pushedKernels.length > 0 && (
          <div className="space-y-0.5" data-testid="gpu-rotation-pushed-kernels">
            {pushedKernels.slice(0, 3).map((k) => (
              <div
                key={k.kernel_ref}
                className="flex items-center gap-2 text-[10px] rounded-md bg-slate-950/50 px-2 py-1"
                data-testid={`gpu-rotation-pushed-${k.kernel_ref.replace(/[^a-zA-Z0-9]/g, '-')}`}
              >
                <span className={`w-1.5 h-1.5 rounded-full ${
                  k.status === 'reel_registered' ? 'bg-emerald-400'
                  : k.status === 'running' ? 'bg-cyan-400 animate-pulse'
                  : k.status === 'awaiting_upload_retry' ? 'bg-amber-400'
                  : k.status === 'kernel_error' ? 'bg-rose-400'
                  : 'bg-slate-600'
                }`} />
                <a
                  href={`https://www.kaggle.com/code/${k.kernel_ref}`} target="_blank" rel="noreferrer"
                  className="font-mono text-cyan-300 truncate max-w-[240px] hover:underline"
                  title={k.kernel_ref}
                >
                  {k.kernel_ref}
                </a>
                <span className="text-[9px] text-gray-500">{k.status}</span>
                <span className="ml-auto text-[9px] text-gray-500 truncate max-w-[280px]" title={k.prompt}>{k.prompt}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Pinned Kaggle models */}
      <div>
        <div className="flex items-center gap-2 mb-1.5">
          <Package className="w-3 h-3 text-cyan-300" />
          <p className="text-[9px] uppercase tracking-widest text-gray-500">Pinned models</p>
          <span className="text-[9px] text-gray-600">— pulled by GPU nodes via kagglehub.model_download()</span>
        </div>
        <div className="space-y-1 mb-2" data-testid="gpu-rotation-models">
          {models.length === 0 && (
            <p className="text-[10px] text-gray-600 italic">No models pinned — add a Kaggle handle below to make it fetch automatically on session start.</p>
          )}
          {models.map((m) => {
            const gb = ((m.bytes || 0) / (1024 ** 3)).toFixed(1);
            return (
              <div
                key={m.handle}
                className="flex items-center gap-2 text-[10px] rounded-md bg-slate-950/50 border border-slate-800 px-2 py-1.5"
                data-testid={`gpu-rotation-model-${m.handle.replace(/[^a-zA-Z0-9]/g, '-')}`}
              >
                <span className="font-mono text-cyan-300 truncate max-w-[280px]" title={m.handle}>{m.handle}</span>
                <span className="text-[9px] text-gray-500">{m.framework} v{m.version}</span>
                <span className="text-[9px] text-amber-300">{gb} GB</span>
                <span className="text-[9px] text-gray-500">{m.license}</span>
                <span className="ml-auto text-[9px] text-gray-500 truncate max-w-[220px]">{m.purpose}</span>
                <button
                  type="button"
                  onClick={() => { navigator.clipboard.writeText(m.download_snippet); toast.success('Snippet copied'); }}
                  className="text-gray-500 hover:text-cyan-300"
                  title="Copy kagglehub snippet"
                  data-testid={`gpu-rotation-model-copy-${m.handle.replace(/[^a-zA-Z0-9]/g, '-')}`}
                >
                  <Copy className="w-3 h-3" />
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => doAction(
                    () => api.delete(`/gpu/rotation/models/${m.handle}`),
                    `Unpinned ${m.handle}`,
                  )}
                  className="text-rose-300/60 hover:text-rose-300"
                  title="Unpin"
                  data-testid={`gpu-rotation-model-unpin-${m.handle.replace(/[^a-zA-Z0-9]/g, '-')}`}
                >
                  <XCircle className="w-3 h-3" />
                </button>
              </div>
            );
          })}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!newHandle.trim()) return;
            doAction(
              () => api.post('/gpu/rotation/models', { handle: newHandle.trim(), purpose: '' }),
              `Pinned ${newHandle}`,
            ).then(() => setNewHandle(''));
          }}
          className="flex items-center gap-1.5"
        >
          <Input
            value={newHandle}
            onChange={(e) => setNewHandle(e.target.value)}
            placeholder="owner/model/framework/version   e.g. pengcanlyu/wan2.2_comfyui/pyTorch/1"
            className="h-6 text-[10px] font-mono bg-slate-950 border-slate-800 flex-1"
            data-testid="gpu-rotation-model-input"
          />
          <Button
            type="submit" size="sm" disabled={busy || !newHandle.trim()}
            className="h-6 text-[10px] px-2 bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 hover:bg-cyan-500/30"
            data-testid="gpu-rotation-model-add-btn"
          >
            <Plus className="w-3 h-3 mr-1" /> Pin
          </Button>
        </form>
      </div>
    </div>
  );
};

export default GpuRotationCard;
