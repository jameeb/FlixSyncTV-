// One-site switcher (Dec 22 2026): FlixSyncTV and CreatorOne Studios live together in one site. This bar sits above
// both sections so people move between watching and making. Separate builds (REACT_APP_PRODUCT=viewer|studios)
// hide the link to the section they don't contain.
import { Link } from 'react-router-dom';

const PRODUCT = process.env.REACT_APP_PRODUCT || 'all';

export default function SiteBar({ active }) {
  const item = (to, label, key) => (
    <Link to={to} data-testid={`site-${key}`}
      className={`px-3 py-1 rounded-full ${active === key ? 'bg-white/15 text-white' : 'text-slate-400 hover:text-white'}`}>
      {label}
    </Link>
  );
  return (
    <div className="flex items-center gap-2 px-6 py-2 bg-black text-xs border-b border-white/10">
      {PRODUCT !== 'studios' && item('/flixsync/browse', 'FlixSyncTV', 'flixsync')}
      {PRODUCT !== 'viewer' && item('/studios', 'CreatorOne Studios', 'studios')}
      {PRODUCT !== 'studios' && <span className="ml-auto flex gap-1">{item('/tip', 'Tip a creator', 'tip')}{item('/account', 'Account', 'account')}</span>}
    </div>
  );
}
