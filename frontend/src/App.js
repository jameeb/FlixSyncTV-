import { useState, useEffect, createContext, useContext } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import axios from 'axios';
import { Toaster } from '@/components/ui/sonner';
import { toast } from 'sonner';
import '@/App.css';

import LandingPage from '@/pages/LandingPage';
import LoginPage from '@/pages/LoginPage';
import ProfileSelector from '@/pages/ProfileSelector';
import ProfileManagement from '@/pages/ProfileManagement';
import CreatorAwardsDashboard from '@/pages/CreatorAwardsDashboard';
import ComingSoon from '@/pages/ComingSoon';
import CreatorDashboard from '@/pages/CreatorDashboard';
import ProjectEditor from '@/pages/ProjectEditor';
import SeasonEditor from '@/pages/SeasonEditor';
import SeasonMaker from '@/pages/SeasonMaker';
import AIToolsPanel from '@/pages/AIToolsPanel';
import VideoGenPanel from '@/pages/VideoGenPanel';
import PictureMePanel from '@/pages/PictureMePanel';
import PipelineStudio from '@/pages/PipelineStudio';
import FusionEngine from '@/pages/FusionEngine';
import SportsStream from '@/pages/SportsStream';
import LiveSports from '@/pages/LiveSports';
import MovieMode from '@/pages/MovieMode';
import EasyEdit from '@/pages/EasyEdit';
import SubtitleEditorPage from '@/pages/SubtitleEditorPage';
import LiveStreaming from '@/pages/LiveStreaming';
import ExportCenter from '@/pages/ExportCenter';
import ContentUpload from '@/pages/ContentUpload';
import MonetizationDashboard from '@/pages/MonetizationDashboard';
import ModerationDashboard from '@/pages/ModerationDashboard';
import ContentPolicyDashboard from '@/pages/ContentPolicyDashboard';
import PolicyDocument from '@/pages/PolicyDocument';
import FlixSyncTV from '@/pages/FlixSyncTV';
import ContentPlayer from '@/pages/ContentPlayer';
import AccountPage from '@/pages/AccountPage';
import DesktopOnlyGuard from '@/components/DesktopOnlyGuard';
import RealityShowMaker from '@/pages/RealityShowMaker';
import WorkflowPreview from '@/pages/WorkflowPreview';
import ContentReview from '@/pages/ContentReview';
import AwardsHub from '@/pages/AwardsHub';
import SubscriptionPlans from '@/pages/SubscriptionPlans';
import SACARRToolsPage from '@/pages/SACARRToolsPage';
import CreatorOnboarding from '@/pages/CreatorOnboarding';
import IndieFilmUpload from '@/pages/IndieFilmUpload';
import SecurityMonitoring from '@/pages/SecurityMonitoring';
import { PanelVerseLibrary, PanelVerseSeriesDetail, PanelVerseReader } from '@/pages/PanelVerseLibrary';
import CineVersePlaza from '@/pages/CineVersePlaza';
import CineVerseTheater from '@/pages/CineVerseTheater';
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
import { WorkflowProvider } from '@/contexts/WorkflowContext';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const AuthContext = createContext(null);

export const useAuth = () => useContext(AuthContext);

const api = axios.create({
  baseURL: API,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Only handle 401 for non-auth endpoints to prevent loops
    if (error.response?.status === 401 && !error.config.url.includes('/auth/')) {
      localStorage.removeItem('token');
    }
    return Promise.reject(error);
  }
);

function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    // Only run once
    if (authChecked) return;
    
    const token = localStorage.getItem('token');
    if (token) {
      api.get('/auth/me')
        .then(res => {
          setUser(res.data);
        })
        .catch(() => {
          localStorage.removeItem('token');
        })
        .finally(() => {
          setLoading(false);
          setAuthChecked(true);
        });
    } else {
      setLoading(false);
      setAuthChecked(true);
    }
  }, [authChecked]);

  const login = async (email, password) => {
    try {
      const res = await axios.post(`${API}/auth/login`, { email, password });
      localStorage.setItem('token', res.data.access_token);
      setUser(res.data.user);
      toast.success('Welcome back!');
      return res.data.user;
    } catch (err) {
      const errorMsg = err.response?.data?.detail || err.response?.data?.message || 'Login failed. Please check your credentials.';
      toast.error(errorMsg, {
        duration: 4000,
        position: 'top-center'
      });
      throw err;
    }
  };

  const register = async (email, password, role) => {
    try {
      const res = await axios.post(`${API}/auth/register`, { email, password, role });
      localStorage.setItem('token', res.data.access_token);
      setUser(res.data.user);
      toast.success('Account created successfully!');
      return res.data.user;
    } catch (err) {
      const errorMsg = err.response?.data?.detail || err.response?.data?.message || 'Registration failed. Please try again.';
      toast.error(errorMsg, {
        duration: 4000,
        position: 'top-center'
      });
      throw err;
    }
  };

  const logout = () => {
    localStorage.removeItem('token');
    setUser(null);
    toast.success('Logged out successfully');
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center">
        <div className="text-white text-xl">Loading...</div>
      </div>
    );
  }

  return (
    <AuthContext.Provider value={{ user, login, register, logout, api }}>
      <div className="App">
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/library" element={<PanelVerseLibrary />} />
            <Route path="/library/:slug" element={<PanelVerseSeriesDetail />} />
            <Route path="/library/:slug/:number" element={<PanelVerseReader />} />
            <Route path="/cineverse" element={<CineVersePlaza />} />
            <Route path="/cineverse/:slug" element={<CineVerseTheater />} />
            <Route 
              path="/profiles" 
              element={user ? <ProfileSelector /> : <Navigate to="/login" state={{ role: 'viewer', redirectTo: '/profiles' }} />} 
            />
            <Route 
              path="/profiles/manage" 
              element={user ? <ProfileManagement /> : <Navigate to="/login" state={{ role: 'viewer', redirectTo: '/profiles/manage' }} />} 
            />
            <Route 
              path="/creator/*" 
              element={user?.role === 'creator' || user?.role === 'admin' ? <CreatorRoutes /> : <Navigate to="/login" state={{ role: 'creator', redirectTo: '/creator' }} />} 
            />
            <Route 
              path="/flixsync/*" 
              element={user ? <FlixSyncRoutes /> : <Navigate to="/login" state={{ role: 'viewer', redirectTo: '/flixsync' }} />} 
            />
            <Route 
              path="/account" 
              element={user ? <AccountPage /> : <Navigate to="/login" state={{ role: 'viewer', redirectTo: '/account' }} />} 
            />
            <Route 
              path="/admin/moderation" 
              element={user?.role === 'admin' ? <ModerationDashboard /> : <Navigate to="/login" state={{ role: 'admin', redirectTo: '/admin/moderation' }} />} 
            />
            <Route 
              path="/content-policy" 
              element={user ? <ContentPolicyDashboard /> : <Navigate to="/login" state={{ role: 'creator', redirectTo: '/content-policy' }} />} 
            />
            <Route 
              path="/policy" 
              element={<PolicyDocument />} 
            />
            <Route 
              path="/awards" 
              element={<AwardsHub />} 
            />
            <Route 
              path="/subscribe" 
              element={<SubscriptionPlans />} 
            />
          </Routes>
        </BrowserRouter>
        <Toaster position="bottom-right" richColors duration={2500} />
      </div>
    </AuthContext.Provider>
  );
}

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
          <Route path="/studio" element={<StudioWorkspace />} />
          <Route path="/status" element={<StudioStatus />} />
        </Routes>
      </WorkflowProvider>
    </DesktopOnlyGuard>
  );
}

function FlixSyncRoutes() {
  return (
    <Routes>
      <Route path="/" element={<FlixSyncTV />} />
      <Route path="/coming-soon" element={<ComingSoon />} />
      <Route path="/watch/:contentId" element={<ContentPlayer />} />
      {/* <Route path="/sportsstream" element={<SportsStream />} /> REMOVED */}
      <Route path="/livesports" element={<LiveSports />} />
    </Routes>
  );
}

export default App;