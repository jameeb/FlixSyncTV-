import { Link } from 'react-router-dom';
import SiteBar from './SiteBar';

const LINKS = [
  ['/creator/studios', 'Productions'], ['/creator/script-intel', 'Story Intelligence'], ['/creator/director', 'Director'],
  ['/creator/picture-me', 'PictureMe'], ['/creator/omnianime', 'OmniAnime'], ['/creator/season-maker', 'SeasonMaker'],
  ['/creator/moviemode', 'MovieMaker'], ['/creator/reality-show', 'Reality TV Maker'], ['/creator/easyedit', 'EasyEdit'], ['/creator/3d-generation', '3D Generation'], ['/creator/music-studio', 'Music Studio'],
];

export default function StudiosNav() {
  return (
    <>
    <SiteBar active="studios" />
    <nav className="flex flex-wrap items-center gap-3 border-b border-white/10 px-6 py-3 bg-slate-950 text-sm">
      <span className="font-bold text-fuchsia-300 mr-3">CreatorOne Studios</span>
      {LINKS.map(([to, label]) => <Link key={to} to={to} className="text-slate-300 hover:text-white">{label}</Link>)}
    </nav>
    </>
  );
}
