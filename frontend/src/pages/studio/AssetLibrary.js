import React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Users, Lock, Plus, Loader2, Trash2 } from 'lucide-react';

const LOCK_KEYS = [
  { k: 'face', label: 'Face' },
  { k: 'body', label: 'Body' },
  { k: 'clothing', label: 'Clothing' },
  { k: 'features', label: 'Features' },
];

export default function AssetLibrary({
  actors, loading, cast, onAddToCast, onRemoveFromCast, onToggleLock,
}) {
  return (
    <section
      className="rounded-xl border border-fuchsia-500/30 bg-slate-900/40 backdrop-blur flex flex-col h-full min-h-[520px]"
      data-testid="asset-library"
    >
      <div className="px-4 py-3 border-b border-slate-800 flex items-center gap-2">
        <Users className="w-4 h-4 text-fuchsia-300" />
        <h2 className="text-xs font-semibold uppercase tracking-wider text-fuchsia-300">Asset Library</h2>
        <Badge variant="outline" className="ml-auto text-[10px] border-fuchsia-500/30 text-fuchsia-300">
          {cast.length} cast
        </Badge>
      </div>

      {/* In production (cast) */}
      <div className="p-3 border-b border-slate-800 space-y-2 max-h-[40%] overflow-y-auto">
        <div className="text-[10px] uppercase tracking-wider text-gray-500">In Production</div>
        {cast.length === 0 && (
          <p className="text-[11px] text-gray-500">No cast yet — pick from the roster below.</p>
        )}
        {cast.map((c) => (
          <div
            key={c.actor.id}
            className="rounded-lg border border-fuchsia-500/30 bg-fuchsia-500/5 p-2"
            data-testid={`asset-cast-${c.actor.id}`}
          >
            <div className="flex items-center gap-2 mb-1.5">
              <div className="text-xs font-bold text-white flex-1 truncate">{c.actor.name}</div>
              <Button
                variant="ghost"
                size="icon"
                className="h-6 w-6 text-gray-500 hover:text-rose-300"
                onClick={() => onRemoveFromCast(c.actor.id)}
                data-testid={`asset-remove-${c.actor.id}`}
              >
                <Trash2 className="w-3 h-3" />
              </Button>
            </div>
            <div className="text-[10px] text-gray-400 mb-1.5">{c.actor.archetype?.join(' · ') || '—'}</div>
            <div className="grid grid-cols-2 gap-1">
              {LOCK_KEYS.map((lk) => {
                const on = c.locks?.[lk.k];
                return (
                  <button
                    key={lk.k}
                    onClick={() => onToggleLock(c.actor.id, lk.k)}
                    className={`flex items-center gap-1 px-1.5 py-1 rounded text-[10px] border transition-colors ${
                      on
                        ? 'border-emerald-400/60 bg-emerald-500/15 text-emerald-200'
                        : 'border-slate-700 bg-slate-950 text-gray-500 hover:border-emerald-400/40'
                    }`}
                    data-testid={`asset-lock-${c.actor.id}-${lk.k}`}
                  >
                    <Lock className="w-2.5 h-2.5" />
                    {lk.label}
                    {on && <span className="ml-auto text-emerald-300">✓</span>}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Roster */}
      <div className="flex-1 overflow-y-auto p-3 space-y-1.5">
        <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1">Roster</div>
        {loading && (
          <div className="text-[11px] text-gray-500 flex items-center gap-1.5">
            <Loader2 className="w-3 h-3 animate-spin" /> Loading actors…
          </div>
        )}
        {!loading && actors.length === 0 && (
          <p className="text-[11px] text-gray-500">No actors in roster.</p>
        )}
        {actors.map((actor) => {
          const inCast = cast.some((c) => c.actor.id === actor.id);
          return (
            <button
              key={actor.id}
              onClick={() => onAddToCast(actor)}
              disabled={inCast}
              className={`w-full text-left p-2 rounded-lg border transition-colors ${
                inCast
                  ? 'border-slate-800 bg-slate-950 opacity-40 cursor-not-allowed'
                  : 'border-slate-800 bg-slate-950 hover:border-fuchsia-500/50 hover:bg-fuchsia-500/5'
              }`}
              data-testid={`asset-actor-${actor.id}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold truncate text-white">{actor.name}</span>
                {!inCast && <Plus className="w-3 h-3 text-fuchsia-300 shrink-0" />}
              </div>
              <div className="text-[10px] text-gray-400 mt-0.5 truncate">
                {(actor.archetype || []).slice(0, 3).join(' · ')}
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
