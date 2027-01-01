// CreatorOne Studios production app routes. Only in REACT_APP_PRODUCT=studios or combined builds.
import { Routes, Route, Navigate } from 'react-router-dom';
import DesktopOnlyGuard from '@/components/DesktopOnlyGuard';
import { WorkflowProvider } from '@/contexts/WorkflowContext';
import CreatorAwardsDashboard from '@/pages/CreatorAwardsDashboard';
import CreatorDashboard from '@/pages/CreatorDashboard';
import ProjectEditor from '@/pages/ProjectEditor';
import SeasonEditor from '@/pages/SeasonEditor';
import SeasonMaker from '@/pages/SeasonMaker';
import AIToolsPanel from '@/pages/AIToolsPanel';
import VideoGenPanel from '@/pages/VideoGenPanel';
import PictureMePanel from '@/pages/PictureMePanel';
import PipelineStudio from '@/pages/PipelineStudio';
import FusionEngine from '@/pages/FusionEngine';
import MovieMode from '@/pages/MovieMode';
import EasyEdit from '@/pages/EasyEdit';
import SubtitleEditorPage from '@/pages/SubtitleEditorPage';
import LiveStreaming from '@/pages/LiveStreaming';
import ExportCenter from '@/pages/ExportCenter';
import ContentUpload from '@/pages/ContentUpload';
import MonetizationDashboard from '@/pages/MonetizationDashboard';
import RealityShowMaker from '@/pages/RealityShowMaker';
import WorkflowPreview from '@/pages/WorkflowPreview';
import ContentReview from '@/pages/ContentReview';
import SACARRToolsPage from '@/pages/SACARRToolsPage';
import Generate3DStudio from '@/pages/Generate3DStudio';
import MusicStudio from '@/pages/MusicStudio';
import CreatorOnboarding from '@/pages/CreatorOnboarding';
import IndieFilmUpload from '@/pages/IndieFilmUpload';
import SecurityMonitoring from '@/pages/SecurityMonitoring';
import DirectorStudio from '@/pages/DirectorStudio';
import OmniAnimeStudio from '@/pages/OmniAnimeStudio';
import ScriptIntelligenceStudio from '@/pages/ScriptIntelligenceStudio';
import CinematicBrainStudio from '@/pages/CinematicBrainStudio';
import PictureBoardusStudio from '@/pages/PictureBoardusStudio';
import EnhancementStudio from '@/pages/EnhancementStudio';
import CrowdStudio from '@/pages/CrowdStudio';
import EvolutionMemoryStudio from '@/pages/EvolutionMemoryStudio';
import StudioWorkspace from '@/pages/StudioWorkspace';
import StudioStatus from '@/pages/StudioStatus';
import StudiosHome from '@/pages/ecosystem/StudiosHome';
import ProductionWorkspace from '@/pages/ecosystem/ProductionWorkspace';
import UniverseEditor from '@/pages/ecosystem/UniverseEditor';

function CreatorRoutes() {
  return (
    <DesktopOnlyGuard>
      <WorkflowProvider>
        <Routes>
          <Route path="/" element={<StudioWorkspace />} />
          <Route path="/dashboard" element={<CreatorDashboard />} />
          <Route path="/season-maker" element={<SeasonMaker />} />
          <Route path="/project/:projectId" element={<ProjectEditor />} />
          <Route path="/project/:projectId/season/:seasonId" element={<SeasonEditor />} />
          <Route path="/ai-tools" element={<AIToolsPanel />} />
          <Route path="/video-gen" element={<VideoGenPanel />} />
          <Route path="/picture-me" element={<PictureMePanel />} />
          <Route path="/pipeline" element={<PipelineStudio />} />
          <Route path="/fusion" element={<FusionEngine />} />
          <Route path="/moviemode" element={<MovieMode />} />
          <Route path="/easyedit" element={<EasyEdit />} />
          <Route path="/subtitle-editor" element={<SubtitleEditorPage />} />
          <Route path="/upload" element={<ContentUpload />} />
          <Route path="/live" element={<LiveStreaming />} />
          <Route path="/export" element={<ExportCenter />} />
          <Route path="/monetization" element={<MonetizationDashboard />} />
          <Route path="/awards" element={<CreatorAwardsDashboard />} />
          <Route path="/reality-show" element={<RealityShowMaker />} />
          <Route path="/preview" element={<WorkflowPreview />} />
          <Route path="/review" element={<ContentReview />} />
          <Route path="/sacarr-tools" element={<SACARRToolsPage />} />
          <Route path="/onboarding" element={<CreatorOnboarding />} />
          <Route path="/indie-film-upload" element={<IndieFilmUpload />} />
          <Route path="/security-monitoring" element={<SecurityMonitoring />} />
          <Route path="/director" element={<DirectorStudio />} />
          <Route path="/omnianime" element={<OmniAnimeStudio />} />
          <Route path="/script-intel" element={<ScriptIntelligenceStudio />} />
          <Route path="/cinematic-brain" element={<CinematicBrainStudio />} />
          <Route path="/storyboard" element={<PictureBoardusStudio />} />
          <Route path="/enhance" element={<EnhancementStudio />} />
          <Route path="/crowd" element={<CrowdStudio />} />
          <Route path="/evolution" element={<EvolutionMemoryStudio />} />
          <Route path="/3d-generation" element={<Generate3DStudio />} />
          <Route path="/music-studio" element={<MusicStudio />} />
          <Route path="/studio" element={<StudioWorkspace />} />
          <Route path="/status" element={<StudioStatus />} />
          <Route path="/studios" element={<StudiosHome />} />
          <Route path="/studios/production/:pid" element={<ProductionWorkspace />} />
          <Route path="/studios/universe/:uid" element={<UniverseEditor />} />
        </Routes>
      </WorkflowProvider>
    </DesktopOnlyGuard>
  );
}

export default function studiosRoutes(user) {
  return [
    <Route key="creator" path="/creator/*"
      element={user?.role === 'creator' || user?.role === 'admin' ? <CreatorRoutes /> : <Navigate to="/login" state={{ role: 'creator', redirectTo: '/creator/studios' }} />} />,
  ];
}
