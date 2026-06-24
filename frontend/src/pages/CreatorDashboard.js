import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Plus, Film, LogOut, User, Sparkles, FolderOpen, Radio, Download, Upload, TrendingUp, Wand2, Scissors, Shield, Tv, UserPlus, Clapperboard, Camera } from 'lucide-react';
import { toast } from 'sonner';

const CreatorDashboard = () => {
  const { user, logout, api } = useAuth();
  const navigate = useNavigate();
  const [projects, setProjects] = useState([]);
  const [showNewProject, setShowNewProject] = useState(false);
  const [newProject, setNewProject] = useState({ title: '', description: '' });

  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    try {
      const res = await api.get('/creator/projects');
      setProjects(res.data || []);
    } catch (err) {
      // Only show error if it's not a 401 or network issue
      // Empty projects is a valid state, don't show error
      if (err.response?.status !== 401 && err.response?.status !== 404) {
        console.error('Failed to load projects:', err);
      }
      // Set empty array instead of showing error
      setProjects([]);
    }
  };

  const handleCreateProject = async (e) => {
    e.preventDefault();
    try {
      await api.post('/creator/projects', newProject);
      toast.success('Project created!');
      setShowNewProject(false);
      setNewProject({ title: '', description: '' });
      loadProjects();
    } catch (err) {
      toast.error('Failed to create project');
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <Sparkles className="w-7 h-7 text-purple-400" />
            <span className="text-2xl font-bold text-white">CreatorHub</span>
          </div>
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              onClick={() => navigate('/')}
              data-testid="home-btn"
            >
              <Film className="w-4 h-4 mr-2" />
              Home
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/live')}
              data-testid="live-streaming-btn"
            >
              <Radio className="w-4 h-4 mr-2" />
              Live
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/export')}
              data-testid="export-btn"
            >
              <Download className="w-4 h-4 mr-2" />
              Export
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/flixsync')}
              data-testid="view-flixsync-btn"
            >
              <Film className="w-4 h-4 mr-2" />
              FlixSyncTV
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/season-maker')}
              data-testid="season-maker-nav-btn"
              className="border border-purple-500/50 hover:bg-purple-500/20"
            >
              <FolderOpen className="w-4 h-4 mr-2" />
              Season Maker
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/fusion')}
              data-testid="creator-one-nav-btn"
              className="border border-purple-500/50 hover:bg-purple-500/20"
            >
              <Sparkles className="w-4 h-4 mr-2" />
              CreatorOne (Video Generation)
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/picture-me')}
              data-testid="picture-me-nav-btn"
              className="border border-purple-500/50 hover:bg-purple-500/20"
            >
              <Wand2 className="w-4 h-4 mr-2" />
              PictureMe (Image & Graphics)
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/director')}
              data-testid="director-studio-nav-btn"
              className="border border-fuchsia-500/50 hover:bg-fuchsia-500/20"
            >
              <Camera className="w-4 h-4 mr-2" />
              Director Studio (Multimodal Cinema)
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/omnianime')}
              data-testid="omnianime-studio-nav-btn"
              className="border border-cyan-500/50 hover:bg-cyan-500/20"
            >
              <Sparkles className="w-4 h-4 mr-2" />
              OmniAnime Studio (Anime OS)
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/pipeline')}
              data-testid="pipeline-nav-btn"
              className="border border-green-500/50 hover:bg-green-500/20"
            >
              <Film className="w-4 h-4 mr-2" />
              Pipeline Studio (Chain Models)
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/moviemode')}
              data-testid="moviemode-nav-btn"
              className="border border-purple-500/50 hover:bg-purple-500/20"
            >
              <Film className="w-4 h-4 mr-2" />
              Movie Mode (Long-Form Videos)
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/easyedit')}
              data-testid="easyedit-nav-btn"
              className="border border-green-500/50 hover:bg-green-500/20"
            >
              <Scissors className="w-4 h-4 mr-2" />
              EasyEdit (Video Editing)
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator/awards')}
              data-testid="awards-btn"
              className="border border-yellow-500/50 hover:bg-yellow-500/20"
            >
              <TrendingUp className="w-4 h-4 mr-2" />
              Awards & Boosts
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/account')}
              data-testid="account-btn"
            >
              <User className="w-4 h-4 mr-2" />
              Account
            </Button>
            <Button variant="ghost" onClick={logout} data-testid="logout-btn">
              <LogOut className="w-4 h-4 mr-2" />
              Logout
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-12">
        {/* Quick Actions */}
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-11 gap-4 mb-12">
          <Button 
            onClick={() => setShowNewProject(true)}
            className="h-24 flex flex-col gap-2 bg-gradient-to-br from-purple-600 to-blue-600"
            data-testid="quick-new-project"
          >
            <Plus className="w-6 h-6" />
            <span>New Project</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/season-maker')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-2 border-purple-500/70 hover:bg-purple-500/20"
            data-testid="quick-season-maker"
          >
            <FolderOpen className="w-6 h-6 text-purple-400" />
            <span>Season Maker</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/upload')}
            variant="outline"
            className="h-24 flex flex-col gap-2"
            data-testid="quick-upload"
          >
            <Upload className="w-6 h-6" />
            <span>Upload</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/ai-tools')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-purple-500/50 hover:border-purple-500"
            data-testid="quick-ai-tools"
          >
            <Wand2 className="w-6 h-6 text-purple-400" />
            <span>AI Tools</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/sacarr-tools')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-yellow-500/50 hover:border-yellow-500 hover:bg-yellow-500/10"
            data-testid="quick-sacarr-tools"
          >
            <Sparkles className="w-6 h-6 text-yellow-400" />
            <span className="text-sm font-semibold">S.A.C.A.R.R.</span>
            <span className="text-xs text-gray-500">Story Framework</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/reality-show')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-red-500/50 hover:border-red-500 hover:bg-red-500/10"
            data-testid="quick-reality-show"
          >
            <Tv className="w-6 h-6 text-red-400" />
            <span className="text-sm font-semibold">Reality Show</span>
            <span className="text-xs text-gray-500">AI Drama Maker</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/fusion')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-purple-500/50 hover:border-purple-500 hover:bg-purple-500/10"
            data-testid="quick-creator-one"
          >
            <Sparkles className="w-6 h-6 text-purple-400" />
            <span className="text-sm font-semibold">CreatorOne</span>
            <span className="text-xs text-gray-500">Video Generation</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/picture-me')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-purple-500/50 hover:border-purple-500 hover:bg-purple-500/10"
            data-testid="quick-picture-me"
          >
            <Wand2 className="w-6 h-6 text-purple-400" />
            <span className="text-sm font-semibold">PictureMe</span>
            <span className="text-xs text-gray-500">Image & Graphics</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/pipeline')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-green-500/50 hover:border-green-500 hover:bg-green-500/10"
            data-testid="quick-pipeline"
          >
            <Film className="w-6 h-6 text-green-400" />
            <span className="text-sm font-semibold">Pipeline Studio</span>
            <span className="text-xs text-gray-500">Chain Models</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/awards')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-yellow-500/50 hover:border-yellow-500 hover:bg-yellow-500/10"
            data-testid="quick-awards"
          >
            <TrendingUp className="w-6 h-6 text-yellow-400" />
            <span className="text-sm font-semibold">Awards & Boosts</span>
            <span className="text-xs text-gray-500">Track Recognition</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/live')}
            variant="outline"
            className="h-24 flex flex-col gap-2"
            data-testid="quick-live"
          >
            <Radio className="w-6 h-6" />
            <span>Go Live</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/export')}
            variant="outline"
            className="h-24 flex flex-col gap-2"
            data-testid="quick-export"
          >
            <Download className="w-6 h-6" />
            <span>Export</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/monetization')}
            variant="outline"
            className="h-24 flex flex-col gap-2"
            data-testid="quick-revenue"
          >
            <TrendingUp className="w-6 h-6" />
            <span>Revenue</span>
          </Button>
          <Button 
            onClick={() => navigate('/content-policy')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-blue-500/50 hover:border-blue-500 hover:bg-blue-500/10"
            data-testid="quick-content-policy"
          >
            <Shield className="w-6 h-6 text-blue-400" />
            <span className="text-sm font-semibold">Content Policy</span>
            <span className="text-xs text-gray-500">FS-AICCS-12.9</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/moviemode')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-purple-500/50 hover:border-purple-500 hover:bg-purple-500/10"
            data-testid="quick-moviemode"
          >
            <Film className="w-6 h-6 text-purple-400" />
            <span className="text-sm font-semibold">Movie Mode</span>
            <span className="text-xs text-gray-500">Long-Form Videos</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/easyedit')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-green-500/50 hover:border-green-500 hover:bg-green-500/10"
            data-testid="quick-easyedit"
          >
            <Scissors className="w-6 h-6 text-green-400" />
            <span className="text-sm font-semibold">EasyEdit</span>
            <span className="text-xs text-gray-500">Video Editing</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/onboarding')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-cyan-500/50 hover:border-cyan-500 hover:bg-cyan-500/10"
            data-testid="quick-onboarding"
          >
            <UserPlus className="w-6 h-6 text-cyan-400" />
            <span className="text-sm font-semibold">Onboarding</span>
            <span className="text-xs text-gray-500">Creator Setup</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/indie-film-upload')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-amber-500/50 hover:border-amber-500 hover:bg-amber-500/10"
            data-testid="quick-indie-film"
          >
            <Clapperboard className="w-6 h-6 text-amber-400" />
            <span className="text-sm font-semibold">Indie Film</span>
            <span className="text-xs text-gray-500">Upload & Analyze</span>
          </Button>
          <Button 
            onClick={() => navigate('/creator/security-monitoring')}
            variant="outline"
            className="h-24 flex flex-col gap-2 border-red-500/50 hover:border-red-500 hover:bg-red-500/10"
            data-testid="quick-security-monitoring"
          >
            <Shield className="w-6 h-6 text-red-400" />
            <span className="text-sm font-semibold">Security Monitor</span>
            <span className="text-xs text-gray-500">Live Defense</span>
          </Button>
        </div>

        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-4xl font-bold text-white mb-2">My Projects</h1>
            <p className="text-gray-400">Create and manage your cinematic productions</p>
          </div>
          <Button 
            onClick={() => setShowNewProject(true)} 
            className="bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
            data-testid="new-project-btn"
          >
            <Plus className="w-4 h-4 mr-2" />
            New Project
          </Button>
        </div>

        {projects.length === 0 ? (
          <div className="text-center py-20" data-testid="empty-projects">
            <FolderOpen className="w-20 h-20 text-gray-600 mx-auto mb-4" />
            <h3 className="text-2xl font-semibold text-gray-400 mb-2">No projects yet</h3>
            <p className="text-gray-500 mb-6">Create your first project to get started</p>
            <Button 
              onClick={() => setShowNewProject(true)}
              className="bg-gradient-to-r from-purple-600 to-blue-600"
              data-testid="create-first-project-btn"
            >
              <Plus className="w-4 h-4 mr-2" />
              Create Project
            </Button>
          </div>
        ) : (
          <div className="content-grid" data-testid="projects-grid">
            {projects.map((project) => (
              <div 
                key={project.id} 
                className="card cursor-pointer"
                onClick={() => navigate(`/creator/project/${project.id}`)}
                data-testid={`project-card-${project.id}`}
              >
                <div className="aspect-video bg-gradient-to-br from-purple-900/40 to-blue-900/40 rounded-lg mb-4 flex items-center justify-center">
                  <Film className="w-12 h-12 text-purple-300" />
                </div>
                <h3 className="text-xl font-semibold text-white mb-2">{project.title}</h3>
                <p className="text-gray-400 text-sm mb-3 line-clamp-2">{project.description}</p>
                <div className="flex items-center justify-between">
                  <span className={`px-3 py-1 rounded-full text-xs font-semibold ${
                    project.status === 'published' 
                      ? 'bg-green-900/40 text-green-300 border border-green-700' 
                      : 'bg-slate-800 text-gray-400 border border-slate-700'
                  }`}>
                    {project.status === 'published' ? 'Published' : 'Private'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      {/* New Project Modal */}
      <Dialog open={showNewProject} onOpenChange={setShowNewProject}>
        <DialogContent className="bg-slate-900 border-slate-700" data-testid="new-project-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">Create New Project</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreateProject} className="space-y-4">
            <div>
              <Label htmlFor="title" className="text-gray-300">Project Title</Label>
              <Input
                id="title"
                placeholder="My Awesome Series"
                value={newProject.title}
                onChange={(e) => setNewProject({...newProject, title: e.target.value})}
                className="bg-slate-800 border-slate-700 text-white"
                required
                data-testid="project-title-input"
              />
            </div>
            <div>
              <Label htmlFor="description" className="text-gray-300">Description</Label>
              <Textarea
                id="description"
                placeholder="Describe your project..."
                value={newProject.description}
                onChange={(e) => setNewProject({...newProject, description: e.target.value})}
                className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
                data-testid="project-description-input"
              />
            </div>
            <Button type="submit" className="w-full" data-testid="create-project-submit-btn">
              Create Project
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default CreatorDashboard;