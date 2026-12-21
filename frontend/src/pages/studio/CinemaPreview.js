import React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Eye, Play, Loader2, Image as ImageIcon, Activity } from 'lucide-react';

const MODES = ['Frame', 'Motion Preview', 'Final Preview'];

export default function CinemaPreview({
  mode, setMode,
  selectedShot, previewJob, rendering, onRender, onRenderFast,
  cost,
}) {
  const backendUrl = process.env.REACT_APP_BACKEND_URL;
  const previewSrc = previewJob?.video_url ? `${backendUrl}${previewJob.video_url}` : null;
  const frameSrc = selectedShot?.image_url ? `${backendUrl}${selectedShot.image_url}` : null;
  const [renderStart, setRenderStart] = React.useState(null);
  const [elapsed, setElapsed] = React.useState(0);

  React.useEffect(() => {
    if (rendering && !renderStart) setRenderStart(Date.now());
    if (!rendering) setRenderStart(null);
  }, [rendering, renderStart]);

  React.useEffect(() => {
    if (!renderStart) { setElapsed(0); return undefined; }
    const id = setInterval(() => setElapsed(Math.round((Date.now() - renderStart) / 1000)), 1000);
    return () => clearInterval(id);
  }, [renderStart]);

  const jobStatusLabel = previewJob?.status && rendering
    ? (previewJob.status === 'queued' ? 'Queued — routing pipeline…'
       : previewJob.current_stage ? `${previewJob.current_stage}`
       : 'Routing…')
    : null;
  const stageIndex = previewJob?.stage_index;
  const stageTotal = previewJob?.stage_total || 10;
  const stages = previewJob?.stages || [];

  return (
    <section
      className="rounded-xl border border-violet-500/30 bg-slate-900/40 backdrop-blur flex flex-col h-full min-h-[520px]"
      data-testid="cinema-preview"
    >
      <div className="px-4 py-3 border-b border-slate-800 flex items-center gap-2">
        <Eye className="w-4 h-4 text-violet-300" />
        <h2 className="text-xs font-semibold uppercase tracking-wider text-violet-300">Cinema Preview</h2>
        <Badge variant="outline" className="ml-auto text-[10px] border-violet-500/30 text-violet-300">
          {previewJob ? previewJob.status : 'idle'}
        </Badge>
      </div>

      {/* Mode tabs */}
      <div className="flex border-b border-slate-800 text-[10px]">
        {MODES.map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={`flex-1 py-1.5 transition-colors ${
              mode === m
                ? 'text-violet-200 border-b-2 border-violet-400 bg-violet-500/5'
                : 'text-gray-500 hover:text-gray-300'
            }`}
            data-testid={`preview-mode-${m.toLowerCase().replace(/ /g, '-')}`}
          >
            {m}
          </button>
        ))}
      </div>

      {/* Preview surface */}
      <div className="p-3 space-y-3 flex-1 flex flex-col">
        <div className="aspect-video rounded-lg overflow-hidden bg-slate-950 border border-slate-800 relative">
          {mode === 'Final Preview' && previewSrc && (
            <video src={previewSrc} controls className="w-full h-full" data-testid="cinema-preview-video" />
          )}
          {(mode === 'Frame' || mode === 'Motion Preview') && frameSrc && (
            <img
              src={frameSrc}
              alt={selectedShot?.shot_label || 'Frame'}
              className="w-full h-full object-cover"
              data-testid="cinema-preview-image"
            />
          )}
          {(mode === 'Frame' || mode === 'Motion Preview') && !frameSrc && (
            <div className="w-full h-full flex flex-col items-center justify-center text-gray-500 px-4 text-center">
              <ImageIcon className="w-10 h-10 mb-2 opacity-30" />
              {selectedShot ? (
                <p className="text-xs">
                  {selectedShot.shot_label}<br />
                  <span className="text-[10px] text-gray-600">{selectedShot.movement} · {selectedShot.lens_mm}mm · {selectedShot.resolution}</span>
                </p>
              ) : (
                <p className="text-xs">Select a shot to preview.</p>
              )}
            </div>
          )}
          {mode === 'Final Preview' && !previewSrc && !rendering && (
            <div className="absolute inset-0 flex flex-col items-center justify-center text-gray-500 px-4 text-center">
              <Eye className="w-10 h-10 mb-2 opacity-30" />
              <p className="text-xs">Click Render Preview to generate.</p>
            </div>
          )}
          {rendering && (
            <div className="absolute inset-0 bg-slate-950/85 flex flex-col items-center justify-center px-4" data-testid="render-overlay">
              <Loader2 className="w-7 h-7 text-violet-300 animate-spin mb-2" />
              <p className="text-xs text-violet-200" data-testid="render-stage-label">
                {jobStatusLabel || 'Routing pipeline…'}
                {stageIndex ? <span className="text-gray-500"> · {stageIndex}/{stageTotal}</span> : null}
              </p>
              <p className="text-[10px] text-gray-500 mt-1" data-testid="render-elapsed">
                {elapsed}s elapsed · routing {stageTotal} subsystems
              </p>
              {stages.length > 0 && (
                <div className="grid grid-cols-2 gap-x-3 gap-y-0.5 mt-3 max-w-xs" data-testid="pipeline-stage-list">
                  {stages.map((s) => (
                    <div key={s.id} className="flex items-center gap-1.5 text-[9px]">
                      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                        s.status === 'done' ? 'bg-emerald-400'
                        : s.status === 'running' ? 'bg-violet-400 animate-pulse'
                        : 'bg-slate-700'
                      }`} />
                      <span className={s.status === 'running' ? 'text-violet-200' : s.status === 'done' ? 'text-gray-400' : 'text-gray-600'}>
                        {s.name}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {previewJob?.engine_mode === 'simulated' && previewJob?.video_url && !rendering && (
          <div className="rounded-md border border-amber-500/30 bg-amber-500/5 px-2.5 py-1.5 text-[10px] text-amber-300" data-testid="simulation-badge">
            Simulation output — attach a GPU render node to enable real Motion Engine renders.
          </div>
        )}

        <div className="flex gap-2">
          <Button
            onClick={onRender}
            disabled={rendering || !selectedShot}
            className="flex-1 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 h-9"
            data-testid="cinema-render-btn"
          >
            {rendering ? (
              <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Rendering…</>
            ) : (
              <><Play className="w-4 h-4 mr-2" /> Render Preview</>
            )}
          </Button>
          {onRenderFast && (
            <Button
              onClick={onRenderFast}
              disabled={rendering || !selectedShot}
              variant="outline"
              className="border-slate-700 hover:border-violet-500 h-9 px-3"
              title="Fast placeholder MP4 (skip pipeline)"
              data-testid="cinema-render-fast-btn"
            >
              Fast
            </Button>
          )}
        </div>

        {/* Cost panel */}
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-2.5 text-[10px] space-y-1" data-testid="cost-panel">
          <div className="flex items-center gap-1.5 text-gray-400 uppercase tracking-wider text-[10px] mb-1">
            <Activity className="w-3 h-3" /> Render Info
          </div>
          <CostRow label="Est. render time" value={`~${cost.time_seconds}s`} />
          <CostRow label="Shots × duration" value={`${cost.shot_count} × ${cost.total_duration}s`} />
          <CostRow label="Final export" value={`${Number(cost.credits || 0).toFixed(2)} credits`} />
          <p className="text-[9px] text-emerald-400/80 pt-1 border-t border-slate-800 mt-1.5" data-testid="preview-free-note">
            Previews & renders are free — credits are only used on final Export.
          </p>
        </div>

        {previewJob && (
          <div className="text-[10px] text-gray-400 space-y-0.5" data-testid="preview-meta">
            <Row label="Job" value={previewJob.job_id?.slice(0, 8)} mono />
            <Row label="Aspect" value={previewJob.aspect_ratio} />
            <Row label="Resolution" value={previewJob.resolution} />
            <Row label="Duration" value={`${previewJob.duration_seconds}s`} />
          </div>
        )}
      </div>
    </section>
  );
}

function CostRow({ label, value, accent }) {
  return (
    <div className="flex justify-between">
      <span className="text-gray-500">{label}</span>
      <span className={accent ? 'text-violet-300 font-semibold' : 'text-white'}>{value}</span>
    </div>
  );
}

function Row({ label, value, mono }) {
  return (
    <div className="flex justify-between">
      <span>{label}</span>
      <span className={`text-white ${mono ? 'font-mono' : ''} truncate ml-2`}>{value}</span>
    </div>
  );
}
