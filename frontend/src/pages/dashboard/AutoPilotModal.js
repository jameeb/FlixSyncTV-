import React, { useState } from 'react';
import {
  Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import {
  Sparkles, Loader2, CheckCircle2, AlertCircle, Play, Wand2, Film,
} from 'lucide-react';
import { toast } from 'sonner';
import { useAuth } from '@/App';

const STAGE_ICONS = {
  ok: <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />,
  mocked: <CheckCircle2 className="w-3.5 h-3.5 text-amber-300" />,
  rendering: <Loader2 className="w-3.5 h-3.5 text-cyan-300 animate-spin" />,
  failed: <AlertCircle className="w-3.5 h-3.5 text-rose-400" />,
};

export default function AutoPilotModal({ open, onOpenChange }) {
  const { api } = useAuth();
  const [title, setTitle] = useState('Neon Rain');
  const [script, setScript] = useState(
    'Kade stalks through a rain-soaked alley at dusk. Neon signs reflect off puddles. A shadow follows from the rooftops. Then chaos erupts.'
  );
  const [runtime, setRuntime] = useState(12);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);

  const backendUrl = process.env.REACT_APP_BACKEND_URL;
  const finalVideoSrc = result?.final_video_url ? `${backendUrl}${result.final_video_url}` : null;

  const pollRun = async (runId) => {
    const started = Date.now();
    const MAX_MS = 12 * 60 * 1000;
    while (Date.now() - started < MAX_MS) {
      await new Promise((r) => setTimeout(r, 5000));
      try {
        const j = await api.get(`/orchestrator/runs/${runId}`);
        setResult(j.data);
        if (!j.data.render_pending) {
          if (j.data.final_video_url) toast.success('Final video rendered');
          else toast.error('Reel render failed');
          return;
        }
      } catch (pollErr) {
        console.error('Run poll error', pollErr);
      }
    }
    toast.error('Render timed out — check the run again later.');
  };

  const runAutoPilot = async () => {
    if (!script.trim() || script.trim().length < 10) {
      toast.error('Script must be at least 10 characters');
      return;
    }
    setRunning(true);
    setResult(null);
    try {
      const res = await api.post('/orchestrator/auto-pilot', {
        title: title || 'Untitled Reel',
        script,
        target_runtime_seconds: Math.max(5, Math.min(60, parseInt(runtime, 10) || 12)),
      });
      setResult(res.data);
      if (res.data.render_pending) {
        toast.info('Reel orchestrated — Motion Engine node is rendering the final video…');
        pollRun(res.data.run_id);
      } else {
        toast.success(`Reel ready · ${res.data.stage_count} stages`);
      }
    } catch (err) {
      const raw = err.response?.data?.detail;
      const msg = Array.isArray(raw)
        ? raw.map((e) => e.msg || JSON.stringify(e)).join(', ')
        : (typeof raw === 'string' ? raw : 'Auto-pilot failed');
      toast.error(msg);
    } finally {
      setRunning(false);
    }
  };

  const reset = () => {
    setResult(null);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="bg-slate-950 border-cyan-500/30 max-w-4xl max-h-[90vh] overflow-y-auto"
        data-testid="auto-pilot-modal"
      >
        <DialogHeader>
          <DialogTitle className="text-xl font-bold text-white flex items-center gap-2">
            <Wand2 className="w-5 h-5 text-cyan-300" />
            Auto-Pilot · 10-Stage Cinematic Demo Reel
          </DialogTitle>
          <DialogDescription className="text-xs text-gray-400">
            One click runs Script Intelligence → Story Structure → CinemaAIcast → Scene Planning → Cinematic Director → PictureBoardus → CreatorOne → EasyEdit → FlixSyncTV.
          </DialogDescription>
        </DialogHeader>

        {!result && (
          <div className="space-y-3" data-testid="auto-pilot-form">
            <div>
              <label className="text-[10px] uppercase tracking-wider text-gray-400 block mb-1">Reel Title</label>
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="bg-slate-900 border-slate-800 text-white h-9 text-sm"
                placeholder="Untitled Reel"
                data-testid="auto-pilot-title-input"
              />
            </div>

            <div>
              <label className="text-[10px] uppercase tracking-wider text-gray-400 block mb-1">Idea / Script</label>
              <Textarea
                value={script}
                onChange={(e) => setScript(e.target.value)}
                rows={6}
                className="bg-slate-900 border-slate-800 text-white text-sm resize-none"
                placeholder="Describe your idea or paste a scene…"
                data-testid="auto-pilot-script-input"
              />
            </div>

            <div className="flex items-center gap-3">
              <div className="flex-1">
                <label className="text-[10px] uppercase tracking-wider text-gray-400 block mb-1">Target Runtime (s)</label>
                <Input
                  type="number"
                  min={5}
                  max={60}
                  value={runtime}
                  onChange={(e) => setRuntime(e.target.value)}
                  className="bg-slate-900 border-slate-800 text-white h-9 text-sm w-32"
                  data-testid="auto-pilot-runtime-input"
                />
              </div>
              <Button
                onClick={runAutoPilot}
                disabled={running}
                className="bg-gradient-to-r from-cyan-600 to-fuchsia-600 hover:from-cyan-500 hover:to-fuchsia-500 h-9 px-4"
                data-testid="auto-pilot-run-btn"
              >
                {running ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Orchestrating…</>
                ) : (
                  <><Sparkles className="w-4 h-4 mr-2" /> Run Auto-Pilot</>
                )}
              </Button>
            </div>
          </div>
        )}

        {result && (
          <div className="space-y-4" data-testid="auto-pilot-result">
            {result.render_pending && (
              <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/5 px-3 py-2.5 flex items-center gap-2 text-[11px] text-cyan-200" data-testid="auto-pilot-render-pending">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Motion Engine node is rendering the final video — it will appear here automatically.
              </div>
            )}
            {/* Final video */}
            {finalVideoSrc && (
              <div className="rounded-lg overflow-hidden border border-cyan-500/40 bg-slate-900">
                <video
                  src={finalVideoSrc}
                  controls
                  className="w-full aspect-video bg-black"
                  data-testid="auto-pilot-video"
                />
                <div className="px-3 py-2 flex items-center gap-2 text-[11px] text-gray-400">
                  <Film className="w-3.5 h-3.5 text-cyan-300" />
                  <span className="font-semibold text-white truncate">{result.title}</span>
                  <Badge variant="outline" className="ml-auto border-cyan-500/30 text-cyan-300 text-[10px]">
                    {result.stage_count} stages
                  </Badge>
                </div>
              </div>
            )}

            {/* Stages list */}
            <div className="space-y-1.5" data-testid="auto-pilot-stages">
              {result.stages.map((s) => (
                <div
                  key={s.index}
                  className="flex items-start gap-3 rounded-md border border-slate-800 bg-slate-900/50 p-2.5"
                  data-testid={`auto-pilot-stage-${s.index}`}
                >
                  <div className="shrink-0 w-7 h-7 rounded bg-slate-800 flex items-center justify-center text-xs font-bold text-cyan-300">
                    {String(s.index).padStart(2, '0')}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      <span className="text-xs font-semibold text-white truncate">{s.name}</span>
                      <Badge variant="outline" className="text-[9px] border-slate-700 text-gray-400">
                        {s.engine}
                      </Badge>
                      <span className="ml-auto">{STAGE_ICONS[s.status] || STAGE_ICONS.mocked}</span>
                    </div>
                    <p className="text-[11px] text-gray-400">{s.summary}</p>
                  </div>
                </div>
              ))}
            </div>

            <div className="flex gap-2 pt-2">
              <Button
                variant="outline"
                onClick={reset}
                className="border-slate-700"
                data-testid="auto-pilot-run-again-btn"
              >
                <Sparkles className="w-4 h-4 mr-2" />
                Run Another
              </Button>
              {finalVideoSrc && (
                <a
                  href={finalVideoSrc}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center justify-center text-xs px-3 rounded-md bg-gradient-to-r from-emerald-600 to-teal-600 text-white"
                  data-testid="auto-pilot-open-video-btn"
                >
                  <Play className="w-3.5 h-3.5 mr-1.5" />
                  Open Final Video
                </a>
              )}
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
