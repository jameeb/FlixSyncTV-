import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { 
  Film, Play, Upload, FileText, Clock, Sparkles, 
  Trash2, Eye, Edit, Plus, ArrowLeft, Video, 
  Music, Wand2, CheckCircle2, XCircle, Loader2
} from 'lucide-react';
import { toast } from 'sonner';
import { useWorkflow } from '@/contexts/WorkflowContext';
import { WorkflowBar, NextStepButton } from '@/components/WorkflowBar';

const MovieMode = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const projectIdFromUrl = searchParams.get('project');
  
  const { currentWorkflow, loadWorkflow, createWorkflow } = useWorkflow();
  
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [showScriptEditor, setShowScriptEditor] = useState(false);
  const [selectedProject, setSelectedProject] = useState(null);
  
  // Create project form state
  const [newProject, setNewProject] = useState({
    title: '',
    mode: 'video',
    duration_preset: 'half_hour_episode',
    script: ''
  });

  useEffect(() => {
    loadProjects();
  }, []);

  useEffect(() => {
    if (projectIdFromUrl) {
      loadWorkflow(projectIdFromUrl);
    }
  }, [projectIdFromUrl, loadWorkflow]);

  const loadProjects = async () => {
    setLoading(true);
    try {
      const res = await api.get('/moviemode/projects');
      setProjects(res.data || []);
    } catch (err) {
      console.error('Failed to load projects:', err);
      if (err.response?.status !== 404) {
        toast.error('Failed to load projects');
      }
      setProjects([]);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateProject = async (e) => {
    e.preventDefault();
    
    if (!newProject.title.trim()) {
      toast.error('Please enter a project title');
      return;
    }

    try {
      await api.post('/moviemode/create', newProject);
      toast.success('Project created successfully!');
      setShowCreateDialog(false);
      setNewProject({
        title: '',
        mode: 'video',
        duration_preset: 'half_hour_episode',
        script: ''
      });
      loadProjects();
    } catch (err) {
      console.error('Failed to create project:', err);
      toast.error(err.response?.data?.detail || 'Failed to create project');
    }
  };

  const handleUpdateScript = async () => {
    if (!selectedProject) return;

    try {
      await api.post(`/moviemode/projects/${selectedProject.project_id}/script`, {
        script: selectedProject.script
      });
      toast.success('Script updated and scenes regenerated!');
      setShowScriptEditor(false);
      loadProjects();
    } catch (err) {
      console.error('Failed to update script:', err);
      toast.error('Failed to update script');
    }
  };

  const handleStartGeneration = async (projectId) => {
    try {
      const res = await api.post(`/moviemode/projects/${projectId}/generate`);
      toast.success(`Generation started! Estimated time: ${res.data.estimated_time_minutes} minutes`);
      loadProjects();
    } catch (err) {
      console.error('Failed to start generation:', err);
      toast.error(err.response?.data?.detail || 'Failed to start generation');
    }
  };

  const handleDeleteProject = async (projectId) => {
    if (!confirm('Are you sure you want to delete this project?')) return;

    try {
      await api.delete(`/moviemode/projects/${projectId}`);
      toast.success('Project deleted');
      loadProjects();
    } catch (err) {
      console.error('Failed to delete project:', err);
      toast.error('Failed to delete project');
    }
  };

  const openScriptEditor = (project) => {
    setSelectedProject(project);
    setShowScriptEditor(true);
  };

  const getModeIcon = (mode) => {
    return mode === 'video' ? <Video className="w-4 h-4" /> : <Music className="w-4 h-4" />;
  };

  const getModeLabel = (mode) => {
    return mode === 'video' ? 'Video Mode' : 'Audio-Only Mode';
  };

  const getStatusBadge = (status) => {
    const badges = {
      draft: { color: 'bg-gray-500', label: 'Draft', icon: <FileText className="w-3 h-3" /> },
      generating: { color: 'bg-blue-500 animate-pulse', label: 'Generating', icon: <Loader2 className="w-3 h-3 animate-spin" /> },
      completed: { color: 'bg-green-500', label: 'Completed', icon: <CheckCircle2 className="w-3 h-3" /> },
      failed: { color: 'bg-red-500', label: 'Failed', icon: <XCircle className="w-3 h-3" /> }
    };
    
    const badge = badges[status] || badges.draft;
    
    return (
      <Badge className={`${badge.color} text-white flex items-center gap-1`}>
        {badge.icon}
        {badge.label}
      </Badge>
    );
  };

  const getDurationLabel = (preset, minutes) => {
    const labels = {
      micro_episode: 'Micro Episode',
      half_hour_episode: 'Half-Hour Episode',
      one_hour_episode: 'One-Hour Episode',
      short_film: 'Short Film',
      feature_film: 'Feature Film',
      // projects saved before Dec 21 2026
      short: 'Short Film',
      medium: 'Half-Hour Episode',
      long: 'One-Hour Episode',
      full_movie: 'Feature Film'
    };
    return `${labels[preset] || preset} (${minutes} min)`;
  };

  return (
    <div className="container mx-auto py-8 px-4 max-w-7xl">
      {/* Workflow Progress Bar */}
      {projectIdFromUrl && <WorkflowBar projectId={projectIdFromUrl} />}
      
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-4">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/creator')}
            className="mb-2"
          >
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back to Dashboard
          </Button>
        </div>
        
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
              <div className="relative">
                <Film className="h-10 w-10 text-purple-500" />
                <Sparkles className="h-5 w-5 text-yellow-400 absolute -top-1 -right-1" />
              </div>
              <span className="bg-gradient-to-r from-purple-600 via-blue-600 to-purple-600 bg-clip-text text-transparent">
                Movie Mode
              </span>
            </h1>
            <p className="text-gray-600">
              Create long-form videos (10-120 min) with AI-powered generation or audio-only stories with synced animations
            </p>
          </div>
          <div className="flex items-center gap-3">
            {projectIdFromUrl && <NextStepButton projectId={projectIdFromUrl} />}
            <Button
              size="lg"
              onClick={() => setShowCreateDialog(true)}
              className="bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
            >
              <Plus className="w-5 h-5 mr-2" />
              New Movie Project
            </Button>
          </div>
        </div>
      </div>

      {/* Info Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
        <Card className="border-purple-500/30 bg-purple-950/10">
          <CardContent className="pt-6">
            <div className="flex items-start gap-3">
              <div className="p-2 bg-purple-500/20 rounded-lg">
                <Video className="h-5 w-5 text-purple-500" />
              </div>
              <div>
                <h3 className="font-semibold mb-1 text-purple-700">Video Mode</h3>
                <p className="text-sm text-gray-600">
                  Full cinematic video generation using CreatorOne's 11 AI models
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-blue-500/30 bg-blue-950/10">
          <CardContent className="pt-6">
            <div className="flex items-start gap-3">
              <div className="p-2 bg-blue-500/20 rounded-lg">
                <Music className="h-5 w-5 text-blue-500" />
              </div>
              <div>
                <h3 className="font-semibold mb-1 text-blue-700">Audio-Only Mode</h3>
                <p className="text-sm text-gray-600">
                  Audio stories with synced animations - faster generation time
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Projects Grid */}
      {loading ? (
        <div className="text-center py-12">
          <Loader2 className="h-12 w-12 animate-spin text-purple-500 mx-auto mb-4" />
          <p className="text-gray-500">Loading projects...</p>
        </div>
      ) : projects.length === 0 ? (
        <Card className="border-dashed border-2">
          <CardContent className="text-center py-12">
            <Film className="w-20 h-20 text-gray-400 mx-auto mb-4" />
            <h3 className="text-2xl font-semibold text-gray-600 mb-2">No movie projects yet</h3>
            <p className="text-gray-500 mb-6">Create your first long-form video project</p>
            <Button
              onClick={() => setShowCreateDialog(true)}
              className="bg-gradient-to-r from-purple-600 to-blue-600"
            >
              <Plus className="w-4 h-4 mr-2" />
              Create Movie Project
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {projects.map((project) => (
            <Card key={project.project_id} className="hover:border-purple-500 transition-all group">
              <CardHeader>
                <div className="flex items-start justify-between mb-2">
                  <CardTitle className="text-xl line-clamp-1">{project.title}</CardTitle>
                  {getStatusBadge(project.status)}
                </div>
                <CardDescription className="flex flex-col gap-2">
                  <div className="flex items-center gap-2 text-sm">
                    {getModeIcon(project.mode)}
                    <span>{getModeLabel(project.mode)}</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <Clock className="w-4 h-4" />
                    <span>{getDurationLabel(project.duration_preset, project.duration_minutes)}</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <FileText className="w-4 h-4" />
                    <span>{project.scenes.length} scenes</span>
                  </div>
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex flex-wrap gap-2">
                  {project.status === 'draft' && (
                    <>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => openScriptEditor(project)}
                        className="flex-1"
                      >
                        <Edit className="w-4 h-4 mr-2" />
                        Edit Script
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => handleStartGeneration(project.project_id)}
                        className="flex-1 bg-purple-600 hover:bg-purple-700"
                        disabled={!project.script}
                      >
                        <Play className="w-4 h-4 mr-2" />
                        Generate
                      </Button>
                    </>
                  )}
                  {project.status === 'generating' && (
                    <Button size="sm" variant="outline" className="flex-1" disabled>
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                      Generating...
                    </Button>
                  )}
                  {project.status === 'completed' && (
                    <Button size="sm" className="flex-1 bg-green-600 hover:bg-green-700">
                      <Eye className="w-4 h-4 mr-2" />
                      View Movie
                    </Button>
                  )}
                  <Button
                    size="sm"
                    variant="destructive"
                    onClick={() => handleDeleteProject(project.project_id)}
                  >
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Create Project Dialog */}
      <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold flex items-center gap-2">
              <Sparkles className="h-6 w-6 text-purple-500" />
              Create Movie Project
            </DialogTitle>
          </DialogHeader>
          
          <form onSubmit={handleCreateProject} className="space-y-6 mt-4">
            {/* Project Title */}
            <div>
              <Label htmlFor="title">Movie Title</Label>
              <Input
                id="title"
                placeholder="Enter your movie title..."
                value={newProject.title}
                onChange={(e) => setNewProject({ ...newProject, title: e.target.value })}
                className="mt-1"
                required
              />
            </div>

            {/* Mode Selection */}
            <div>
              <Label>Generation Mode</Label>
              <div className="grid grid-cols-2 gap-4 mt-2">
                <Card
                  className={`cursor-pointer transition-all ${
                    newProject.mode === 'video'
                      ? 'border-purple-500 border-2 bg-purple-50'
                      : 'hover:border-purple-300'
                  }`}
                  onClick={() => setNewProject({ ...newProject, mode: 'video' })}
                >
                  <CardContent className="pt-6">
                    <div className="text-center">
                      <Video className="w-8 h-8 mx-auto mb-2 text-purple-500" />
                      <h4 className="font-semibold mb-1">Video Mode</h4>
                      <p className="text-xs text-gray-600">Full cinematic video with AI models</p>
                    </div>
                  </CardContent>
                </Card>

                <Card
                  className={`cursor-pointer transition-all ${
                    newProject.mode === 'audio_only'
                      ? 'border-blue-500 border-2 bg-blue-50'
                      : 'hover:border-blue-300'
                  }`}
                  onClick={() => setNewProject({ ...newProject, mode: 'audio_only' })}
                >
                  <CardContent className="pt-6">
                    <div className="text-center">
                      <Music className="w-8 h-8 mx-auto mb-2 text-blue-500" />
                      <h4 className="font-semibold mb-1">Audio-Only</h4>
                      <p className="text-xs text-gray-600">Audio story with synced animations</p>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </div>

            {/* Duration Preset */}
            <div>
              <Label>Duration</Label>
              <div className="grid grid-cols-2 gap-3 mt-2">
                {[
                  { id: 'micro_episode', label: 'Micro Episode', time: '10 min' },
                  { id: 'half_hour_episode', label: 'Half-Hour Episode', time: '22 min' },
                  { id: 'one_hour_episode', label: 'One-Hour Episode', time: '45-60 min' },
                  { id: 'short_film', label: 'Short Film', time: '10-60 min' },
                  { id: 'feature_film', label: 'Feature Film', time: '80-90+ min' }
                ].map((preset) => (
                  <Card
                    key={preset.id}
                    className={`cursor-pointer transition-all ${
                      newProject.duration_preset === preset.id
                        ? 'border-purple-500 border-2 bg-purple-50'
                        : 'hover:border-purple-300'
                    }`}
                    onClick={() => setNewProject({ ...newProject, duration_preset: preset.id })}
                  >
                    <CardContent className="p-4">
                      <div className="flex items-center gap-2">
                        <Clock className="w-4 h-4 text-purple-500" />
                        <div>
                          <p className="font-semibold text-sm">{preset.label}</p>
                          <p className="text-xs text-gray-600">{preset.time}</p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>

            {/* Script/Story */}
            <div>
              <Label htmlFor="script">Script / Story (Optional)</Label>
              <Textarea
                id="script"
                placeholder="Enter your movie script or story outline here... You can also add this later."
                value={newProject.script}
                onChange={(e) => setNewProject({ ...newProject, script: e.target.value })}
                className="mt-1 min-h-[150px]"
              />
              <p className="text-xs text-gray-500 mt-1">
                The script will be automatically broken down into scenes based on your duration selection
              </p>
            </div>

            <div className="flex gap-3">
              <Button type="submit" className="flex-1 bg-gradient-to-r from-purple-600 to-blue-600">
                <Wand2 className="w-4 h-4 mr-2" />
                Create Project
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowCreateDialog(false)}
              >
                Cancel
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Script Editor Dialog */}
      <Dialog open={showScriptEditor} onOpenChange={setShowScriptEditor}>
        <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold">
              Edit Script - {selectedProject?.title}
            </DialogTitle>
          </DialogHeader>
          
          {selectedProject && (
            <div className="space-y-4 mt-4">
              <div>
                <Label htmlFor="edit-script">Script / Story</Label>
                <Textarea
                  id="edit-script"
                  value={selectedProject.script}
                  onChange={(e) => setSelectedProject({ ...selectedProject, script: e.target.value })}
                  className="mt-1 min-h-[400px] font-mono"
                  placeholder="Write your movie script here..."
                />
                <p className="text-xs text-gray-500 mt-2">
                  Scenes will be automatically regenerated when you save
                </p>
              </div>

              {selectedProject.scenes.length > 0 && (
                <div>
                  <h4 className="font-semibold mb-2">Current Scene Breakdown ({selectedProject.scenes.length} scenes)</h4>
                  <div className="space-y-2 max-h-[200px] overflow-y-auto">
                    {selectedProject.scenes.map((scene) => (
                      <Card key={scene.scene_number} className="p-3">
                        <div className="flex items-start gap-3">
                          <Badge variant="outline">Scene {scene.scene_number}</Badge>
                          <div className="flex-1">
                            <p className="text-sm line-clamp-2">{scene.description}</p>
                            <p className="text-xs text-gray-500 mt-1">
                              Duration: {Math.round(scene.duration_seconds)}s
                            </p>
                          </div>
                        </div>
                      </Card>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex gap-3">
                <Button onClick={handleUpdateScript} className="flex-1 bg-purple-600 hover:bg-purple-700">
                  <Upload className="w-4 h-4 mr-2" />
                  Save & Regenerate Scenes
                </Button>
                <Button
                  variant="outline"
                  onClick={() => setShowScriptEditor(false)}
                >
                  Cancel
                </Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default MovieMode;
