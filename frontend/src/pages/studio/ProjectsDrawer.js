import React from 'react';
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription } from '@/components/ui/sheet';
import { Button } from '@/components/ui/button';
import { Loader2, Folder, Trash2, ArrowRight } from 'lucide-react';

export default function ProjectsDrawer({
  open, onOpenChange, projects, loading, onLoad, onDelete,
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="bg-slate-950 border-slate-800 text-white w-full sm:max-w-md overflow-y-auto" data-testid="projects-drawer">
        <SheetHeader>
          <SheetTitle className="text-white flex items-center gap-2">
            <Folder className="w-4 h-4 text-cyan-300" />
            Cloud Projects
          </SheetTitle>
          <SheetDescription className="text-xs text-gray-400">
            Open a saved Studio project (persisted in MongoDB).
          </SheetDescription>
        </SheetHeader>

        <div className="mt-4 space-y-2">
          {loading && (
            <div className="flex items-center gap-2 text-xs text-gray-500">
              <Loader2 className="w-3 h-3 animate-spin" /> Loading…
            </div>
          )}
          {!loading && projects.length === 0 && (
            <p className="text-xs text-gray-500">No saved projects yet. Click <span className="text-cyan-300">Save</span> on the top bar.</p>
          )}
          {projects.map((p) => (
            <div
              key={p.project_id}
              className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 hover:border-cyan-500/40 transition-colors"
              data-testid={`project-item-${p.project_id}`}
            >
              <div className="flex items-center justify-between gap-2 mb-1.5">
                <div className="text-sm font-semibold text-white truncate">{p.project_name}</div>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-gray-500 hover:text-rose-300"
                  onClick={() => onDelete(p.project_id)}
                  data-testid={`project-delete-${p.project_id}`}
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </Button>
              </div>
              <div className="text-[10px] text-gray-400 mb-2">
                {p.shots?.length || 0} shots · {p.cast?.length || 0} cast · updated {new Date(p.updated_at).toLocaleString()}
              </div>
              <Button
                size="sm"
                className="w-full bg-gradient-to-r from-cyan-600 to-fuchsia-600 hover:from-cyan-500 hover:to-fuchsia-500 h-7 text-xs"
                onClick={() => onLoad(p)}
                data-testid={`project-load-${p.project_id}`}
              >
                <ArrowRight className="w-3.5 h-3.5 mr-1" />
                Load Project
              </Button>
            </div>
          ))}
        </div>
      </SheetContent>
    </Sheet>
  );
}
