import React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Input } from '@/components/ui/input';
import {
  Layers, Film, Plus, Loader2, Trash2, ArrowUp, Camera, Aperture, Heart, Maximize2,
} from 'lucide-react';

export default function ShotTimeline({
  sceneTitle, setSceneTitle,
  sceneText, setSceneText,
  shots, selectedShotId, onSelectShot,
  onBreakdown, onAddShot, onRemoveShot, onExtendShot,
  breaking, cast,
}) {
  const apiBase = process.env.REACT_APP_BACKEND_URL || '';
  return (
    <section
      className="rounded-xl border border-amber-500/30 bg-slate-900/40 backdrop-blur flex flex-col h-full min-h-[520px]"
      data-testid="shot-timeline"
    >
      <div className="px-4 py-3 border-b border-slate-800 flex items-center gap-2">
        <Layers className="w-4 h-4 text-amber-300" />
        <h2 className="text-xs font-semibold uppercase tracking-wider text-amber-300">Shot Timeline Workspace</h2>
        <Badge variant="outline" className="ml-auto text-[10px] border-amber-500/30 text-amber-300">
          {shots.length} shots
        </Badge>
      </div>

      {/* Scene meta + breakdown */}
      <div className="p-3 border-b border-slate-800 space-y-2">
        <Input
          value={sceneTitle}
          onChange={(e) => setSceneTitle(e.target.value)}
          className="bg-slate-950 border-slate-800 text-white text-sm h-8"
          placeholder="Scene title"
          data-testid="shot-scene-title"
        />
        <Textarea
          value={sceneText}
          onChange={(e) => setSceneText(e.target.value)}
          rows={2}
          className="bg-slate-950 border-slate-800 text-white text-xs resize-none"
          placeholder="Describe the scene…"
          data-testid="shot-scene-text"
        />
        <div className="flex gap-2">
          <Button
            onClick={onBreakdown}
            disabled={breaking}
            size="sm"
            className="bg-gradient-to-r from-amber-600 to-orange-600 hover:from-amber-500 hover:to-orange-500 h-8"
            data-testid="shot-breakdown-btn"
          >
            {breaking ? (
              <><Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> Breaking down…</>
            ) : (
              <><Film className="w-3.5 h-3.5 mr-1.5" /> AI Break Down</>
            )}
          </Button>
          <Button
            onClick={onAddShot}
            size="sm"
            variant="outline"
            className="border-amber-500/40 hover:border-amber-400 h-8"
            data-testid="shot-add-btn"
          >
            <Plus className="w-3.5 h-3.5 mr-1.5" /> Add Shot
          </Button>
        </div>
      </div>

      {/* Shot blocks */}
      <div className="flex-1 overflow-y-auto p-3">
        {shots.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-center text-gray-500 px-6 py-12">
            <Film className="w-10 h-10 mb-3 opacity-30" />
            <p className="text-sm">Click &quot;AI Break Down&quot; to auto-split this scene into shots,<br />or &quot;Add Shot&quot; to start manually.</p>
          </div>
        )}

        <div className="space-y-2">
          {shots.map((shot, i) => {
            const isActive = shot.shot_id === selectedShotId;
            const character = cast.find((c) => c.actor.id === shot.character_id);
            return (
              <div
                key={shot.shot_id}
                onClick={() => onSelectShot(shot.shot_id)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') onSelectShot(shot.shot_id); }}
                className={`group rounded-lg border p-3 cursor-pointer transition-all ${
                  isActive
                    ? 'border-amber-400 bg-amber-500/10 ring-1 ring-amber-400/40'
                    : 'border-slate-800 bg-slate-950 hover:border-amber-500/40'
                }`}
                data-testid={`shot-block-${i}`}
              >
                <div className="flex items-center gap-2 mb-2">
                  <div className={`w-7 h-7 rounded flex items-center justify-center text-[10px] font-bold ${
                    isActive ? 'bg-amber-500 text-slate-950' : 'bg-slate-800 text-amber-300'
                  }`}>
                    {String(i + 1).padStart(2, '0')}
                  </div>
                  <div className="text-xs font-semibold text-white flex-1 truncate">{shot.shot_label}</div>
                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-6 w-6 text-gray-400 hover:text-amber-300"
                      onClick={(e) => { e.stopPropagation(); onExtendShot(shot.shot_id); }}
                      title="Extend"
                      data-testid={`shot-extend-${i}`}
                    >
                      <Maximize2 className="w-3 h-3" />
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-6 w-6 text-gray-400 hover:text-rose-300"
                      onClick={(e) => { e.stopPropagation(); onRemoveShot(shot.shot_id); }}
                      data-testid={`shot-remove-${i}`}
                    >
                      <Trash2 className="w-3 h-3" />
                    </Button>
                  </div>
                </div>

                {shot.image_url && (
                  <img
                    src={apiBase + shot.image_url}
                    alt={shot.shot_label}
                    className="w-full aspect-video object-cover rounded border border-slate-800 mb-2"
                    data-testid={`shot-thumb-${i}`}
                  />
                )}

                <div className="grid grid-cols-3 gap-1.5 text-[10px]">
                  <Cell icon={ArrowUp} label="Dur" value={`${shot.duration_seconds}s`} />
                  <Cell icon={Camera} label="Cam" value={shot.movement} />
                  <Cell icon={Aperture} label="Lens" value={`${shot.lens_mm}mm`} />
                  <Cell label="Char" value={character?.actor.name || '—'} />
                  <Cell icon={Heart} label="Emo" value={shot.emotion} />
                  <Cell label="Res" value={shot.resolution} />
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

function Cell({ icon: Icon, label, value }) {
  return (
    <div className="bg-slate-900/60 rounded px-1.5 py-1 border border-slate-800">
      <div className="flex items-center gap-1 text-gray-500 uppercase tracking-wider text-[9px]">
        {Icon && <Icon className="w-2.5 h-2.5" />}
        {label}
      </div>
      <div className="text-white truncate text-[10px] mt-0.5">{value || '—'}</div>
    </div>
  );
}
