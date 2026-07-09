import { useState, useEffect, useCallback } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { toast } from 'sonner';
import { Server, ExternalLink, Loader2, Check } from 'lucide-react';

export default function RenderNodesModal({ open, onOpenChange, api }) {
  const [nodes, setNodes] = useState(null);
  const [stages, setStages] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [saving, setSaving] = useState(null);

  const load = useCallback(async () => {
    try {
      const r = await api.get('/director/nodes');
      setNodes(r.data.nodes);
      setStages(r.data.pipeline || []);
      setDrafts(Object.fromEntries(Object.entries(r.data.nodes).map(([k, v]) => [k, v.endpoint || ''])));
    } catch (e) {
      toast.error('Failed to load render nodes');
    }
  }, [api]);

  useEffect(() => { if (open) load(); }, [open, load]);

  const save = async (sid) => {
    setSaving(sid);
    try {
      const r = await api.put(`/director/nodes/${sid}`, { endpoint: drafts[sid] || '' });
      setNodes((prev) => ({ ...prev, [sid]: { ...prev[sid], endpoint: r.data.endpoint, attached: r.data.attached } }));
      if (!r.data.endpoint) toast.success('Node detached — stage back in simulation mode');
      else if (r.data.reachable) toast.success('Node attached and reachable');
      else toast.warning('Node saved, but /health is not responding yet');
    } catch (err) {
      const raw = err.response?.data?.detail;
      toast.error(typeof raw === 'string' ? raw : 'Save failed');
    } finally {
      setSaving(null);
    }
  };

  const attachedCount = nodes ? Object.values(nodes).filter((n) => n.attached).length : 0;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto bg-slate-950 border-slate-800 text-white" data-testid="render-nodes-modal">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-sm uppercase tracking-wider text-cyan-300">
            <Server className="w-4 h-4" /> Render Nodes — v4.0 Engine Room
          </DialogTitle>
          <DialogDescription className="text-xs text-gray-400">
            Every subsystem is a swappable open-source node. Paste your self-hosted inference URL to take a stage live;
            leave empty for simulation mode. {nodes ? `${attachedCount}/${Object.keys(nodes).length} attached.` : ''}
          </DialogDescription>
        </DialogHeader>

        {!nodes ? (
          <div className="flex justify-center py-8"><Loader2 className="w-5 h-5 animate-spin text-cyan-300" /></div>
        ) : (
          <div className="space-y-2">
            {stages.map((stage) => {
              const node = nodes[stage.id];
              if (!node) return null;
              return (
                <div key={stage.id} className="rounded-lg border border-slate-800 bg-slate-900/50 p-3 space-y-2" data-testid={`node-row-${stage.id}`}>
                  <div className="flex items-center gap-2">
                    <span
                      className={`w-2 h-2 rounded-full shrink-0 ${node.attached ? 'bg-emerald-400' : 'bg-slate-600'}`}
                      data-testid={`node-status-${stage.id}`}
                    />
                    <span className="text-xs font-semibold text-white">{stage.name}</span>
                    <span className="text-[10px] text-gray-500 truncate">{stage.detail}</span>
                    <span className={`ml-auto text-[9px] uppercase tracking-wider ${node.attached ? 'text-emerald-300' : 'text-gray-500'}`}>
                      {node.attached ? 'Live' : 'Simulation'}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {node.projects.map((p) => (
                      p.repo ? (
                        <a
                          key={p.name}
                          href={p.repo}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-full border border-slate-700 px-2 py-0.5 text-[9px] text-cyan-200 hover:border-cyan-500 transition-colors"
                          data-testid={`node-project-${stage.id}-${p.name.replace(/\s/g, '-').toLowerCase()}`}
                        >
                          {p.name} <ExternalLink className="w-2.5 h-2.5" />
                        </a>
                      ) : (
                        <span key={p.name} className="rounded-full border border-slate-700 px-2 py-0.5 text-[9px] text-gray-400">{p.name}</span>
                      )
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <Input
                      value={drafts[stage.id] || ''}
                      onChange={(e) => setDrafts({ ...drafts, [stage.id]: e.target.value })}
                      placeholder={`https://your-gpu-node… (${node.env})`}
                      className="flex-1 bg-slate-950 border-slate-800 text-xs h-7 font-mono"
                      data-testid={`node-endpoint-input-${stage.id}`}
                    />
                    <Button
                      size="sm"
                      onClick={() => save(stage.id)}
                      disabled={saving === stage.id}
                      className="h-7 px-3 text-xs bg-slate-800 hover:bg-cyan-700"
                      data-testid={`node-save-btn-${stage.id}`}
                    >
                      {saving === stage.id ? <Loader2 className="w-3 h-3 animate-spin" /> : <Check className="w-3 h-3" />}
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
