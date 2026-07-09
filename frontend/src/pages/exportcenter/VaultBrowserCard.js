import { useState, useEffect, useCallback } from 'react';
import { HardDrive, Folder, File, RefreshCw, ChevronRight, ArrowLeft, ExternalLink, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';

function humanBytes(n) {
  if (n == null) return '';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / 1024 / 1024).toFixed(1)} MB`;
  return `${(n / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

function humanTime(mtime) {
  if (!mtime) return '';
  try {
    return new Date(mtime).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return mtime;
  }
}

const iconForEntry = (entry) => {
  if (entry.is_dir) return <Folder className="w-4 h-4 text-cyan-300 shrink-0" />;
  return <File className="w-4 h-4 text-gray-400 shrink-0" />;
};

const VaultBrowserCard = ({ api }) => {
  const [state, setState] = useState({ loading: true, configured: false, connected: false, entries: [], message: '' });
  const [path, setPath] = useState('');

  const load = useCallback(async (nextPath = '') => {
    setState((s) => ({ ...s, loading: true }));
    try {
      const r = await api.get('/storage/browse', { params: { path: nextPath } });
      setState({
        loading: false,
        configured: r.data.configured,
        connected: r.data.connected,
        entries: r.data.entries || [],
        message: r.data.message || '',
      });
      setPath(nextPath);
    } catch (e) {
      setState({
        loading: false,
        configured: false,
        connected: false,
        entries: [],
        message: e.response?.data?.detail || 'Failed to load vault',
      });
    }
  }, [api]);

  useEffect(() => { load(''); }, [load]);

  const crumbs = path ? path.split('/').filter(Boolean) : [];

  return (
    <div
      className="rounded-lg border border-slate-800 bg-slate-900/50 p-4 mb-6"
      data-testid="vault-browser-card"
    >
      <div className="flex items-center gap-2 mb-3">
        <HardDrive className="w-4 h-4 text-cyan-300" />
        <h3 className="text-sm font-semibold text-white tracking-wide">Asset Vault Browser</h3>
        <span
          className={`ml-auto text-[10px] uppercase tracking-wider ${state.connected ? 'text-emerald-300' : 'text-gray-500'}`}
          data-testid="vault-browser-status"
        >
          {state.loading ? 'Loading…' : state.configured ? (state.connected ? 'Connected' : 'Offline') : 'Not configured'}
        </span>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => load(path)}
          disabled={state.loading}
          className="h-6 px-2 text-gray-400 hover:text-white"
          data-testid="vault-browser-refresh"
        >
          {state.loading ? <Loader2 className="w-3 h-3 animate-spin" /> : <RefreshCw className="w-3 h-3" />}
        </Button>
      </div>

      {/* Breadcrumbs */}
      <div className="flex items-center gap-1 text-[11px] text-gray-400 mb-3 flex-wrap" data-testid="vault-breadcrumbs">
        <button
          type="button"
          onClick={() => load('')}
          className="hover:text-cyan-300 transition-colors"
          data-testid="vault-crumb-root"
        >
          CreatorOne
        </button>
        {crumbs.map((seg, i) => {
          const target = crumbs.slice(0, i + 1).join('/');
          return (
            <span key={target} className="flex items-center gap-1">
              <ChevronRight className="w-3 h-3 text-gray-600" />
              <button
                type="button"
                onClick={() => load(target)}
                className="hover:text-cyan-300 transition-colors"
                data-testid={`vault-crumb-${target.replace(/\//g, '-')}`}
              >
                {seg}
              </button>
            </span>
          );
        })}
        {path && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => load(crumbs.slice(0, -1).join('/'))}
            className="ml-2 h-5 px-1 text-[10px] text-gray-500 hover:text-cyan-300"
            data-testid="vault-up-btn"
          >
            <ArrowLeft className="w-3 h-3 mr-1" /> up
          </Button>
        )}
      </div>

      {/* Not configured state */}
      {!state.loading && !state.configured && (
        <div className="text-xs text-gray-500 py-6 text-center" data-testid="vault-browser-empty">
          Attach a Nextcloud vault in Studio → Nodes to browse archived assets here.
        </div>
      )}

      {/* Offline state */}
      {!state.loading && state.configured && !state.connected && (
        <div className="text-xs text-amber-300/80 py-6 text-center" data-testid="vault-browser-offline">
          Vault configured but unreachable: {state.message || 'no response'}
        </div>
      )}

      {/* Empty folder */}
      {!state.loading && state.connected && state.entries.length === 0 && (
        <div className="text-xs text-gray-500 py-6 text-center" data-testid="vault-browser-empty-folder">
          {path ? 'Empty folder — nothing archived here yet.' : 'Vault is empty — generate a render, storyboard or enhancement to populate it.'}
        </div>
      )}

      {/* Listing */}
      {!state.loading && state.entries.length > 0 && (
        <ul className="divide-y divide-slate-800 rounded-md border border-slate-800 overflow-hidden" data-testid="vault-entries">
          {state.entries.map((entry) => (
            <li
              key={entry.path}
              className="flex items-center gap-2 px-3 py-2 bg-slate-950/40 hover:bg-slate-900 transition-colors text-xs"
              data-testid={`vault-entry-${entry.path.replace(/[^a-zA-Z0-9]/g, '-')}`}
            >
              {iconForEntry(entry)}
              {entry.is_dir ? (
                <button
                  type="button"
                  onClick={() => load(entry.path)}
                  className="flex-1 text-left text-white hover:text-cyan-300 transition-colors truncate"
                  data-testid={`vault-open-${entry.name}`}
                >
                  {entry.name}
                </button>
              ) : (
                <span className="flex-1 text-white truncate">{entry.name}</span>
              )}
              <span className="text-[10px] text-gray-500 shrink-0">{humanTime(entry.mtime)}</span>
              {!entry.is_dir && (
                <span className="text-[10px] text-gray-500 w-16 text-right shrink-0">{humanBytes(entry.size)}</span>
              )}
              {!entry.is_dir && entry.dav_url && (
                <a
                  href={entry.dav_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-cyan-300 hover:text-cyan-100 transition-colors shrink-0"
                  title="Open in Nextcloud (auth required)"
                  data-testid={`vault-open-external-${entry.name}`}
                >
                  <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export default VaultBrowserCard;
