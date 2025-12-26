import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { 
  Scissors, Upload, Play, Wand2, Settings, CheckCircle2,
  XCircle, Loader2, ArrowLeft, Video, Film, Sparkles,
  Trash2, Edit, Eye, Target, Layers, Palette, FileText
} from 'lucide-react';
import { toast } from 'sonner';
import { useWorkflow } from '@/contexts/WorkflowContext';
import { WorkflowBar, NextStepButton } from '@/components/WorkflowBar';

const EasyEdit = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const projectIdFromUrl = searchParams.get('project');
  
  const { currentWorkflow, loadWorkflow, assets } = useWorkflow();
  
  const [projects, setProjects] = useState([]);
  const [tools, setTools] = useState([]);
  const [presets, setPresets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [showUploadDialog, setShowUploadDialog] = useState(false);
  const [selectedProject, setSelectedProject] = useState(null);
  
  // Create project form state
  const [newProject, setNewProject] = useState({
    title: '',
    mode: 'auto',
    preset: '',
    selected_tools: []
  });

  // Video upload state
  const [videoFile, setVideoFile] = useState(null);
  const [uploadProgress, setUploadProgress] = useState(0);

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    if (projectIdFromUrl) {
      loadWorkflow(projectIdFromUrl);
    }
  }, [projectIdFromUrl, loadWorkflow]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [projectsRes, toolsRes, presetsRes] = await Promise.all([
        api.get('/easyedit/projects'),
        api.get('/easyedit/tools'),
        api.get('/easyedit/presets')
      ]);
      
      setProjects(projectsRes.data || []);
      setTools(toolsRes.data.tools || []);
      setPresets(presetsRes.data.presets || []);
    } catch (err) {
      console.error('Failed to load data:', err);
      if (err.response?.status !== 404) {
        toast.error('Failed to load data');
      }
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

    if (newProject.mode === 'auto' && !newProject.preset) {
      toast.error('Please select a preset for auto mode');
      return;
    }

    if (newProject.mode === 'manual' && newProject.selected_tools.length === 0) {
      toast.error('Please select at least one tool for manual mode');
      return;
    }

    try {
      await api.post('/easyedit/create', newProject);
      toast.success('Project created successfully!');
      setShowCreateDialog(false);
      setNewProject({
        title: '',
        mode: 'auto',
        preset: '',
        selected_tools: []
      });
      loadData();
    } catch (err) {
      console.error('Failed to create project:', err);
      toast.error(err.response?.data?.detail || 'Failed to create project');
    }
  };

  const handleUploadVideo = async () => {
    if (!videoFile || !selectedProject) return;

    try {
      // Mock upload - in real implementation, upload to server first
      const mockVideoUrl = `/videos/${videoFile.name}`;
      const mockDuration = 120; // seconds

      await api.post(`/easyedit/projects/${selectedProject.project_id}/upload-video`, {
        video_url: mockVideoUrl,
        duration_seconds: mockDuration
      });

      toast.success('Video uploaded successfully!');
      setShowUploadDialog(false);
      setVideoFile(null);
      setUploadProgress(0);
      loadData();
    } catch (err) {
      console.error('Failed to upload video:', err);
      toast.error('Failed to upload video');
    }
  };

  const handleStartEditing = async (projectId) => {
    try {
      const res = await api.post(`/easyedit/projects/${projectId}/edit`);
      toast.success(`Editing started! Estimated time: ${Math.round(res.data.estimated_time_seconds / 60)} minutes`);
      loadData();
    } catch (err) {
      console.error('Failed to start editing:', err);
      toast.error(err.response?.data?.detail || 'Failed to start editing');
    }
  };

  const handleDeleteProject = async (projectId) => {
    if (!confirm('Are you sure you want to delete this project?')) return;

    try {
      await api.delete(`/easyedit/projects/${projectId}`);
      toast.success('Project deleted');
      loadData();
    } catch (err) {
      console.error('Failed to delete project:', err);
      toast.error('Failed to delete project');
    }
  };

  const openUploadDialog = (project) => {
    setSelectedProject(project);
    setShowUploadDialog(true);
  };

  const toggleTool = (toolId) => {
    setNewProject(prev => ({
      ...prev,
      selected_tools: prev.selected_tools.includes(toolId)
        ? prev.selected_tools.filter(t => t !== toolId)
        : [...prev.selected_tools, toolId]
    }));
  };

  const getToolIcon = (toolId) => {
    const icons = {
      keyout: <Target className="w-5 h-5" />,
      frame: <Film className="w-5 h-5" />,
      natron: <Layers className="w-5 h-5" />
    };
    return icons[toolId] || <Settings className="w-5 h-5" />;
  };

  const getStatusBadge = (status) => {
    const badges = {
      draft: { color: 'bg-gray-500', label: 'Draft', icon: <Edit className="w-3 h-3" /> },
      editing: { color: 'bg-blue-500 animate-pulse', label: 'Editing', icon: <Loader2 className="w-3 h-3 animate-spin" /> },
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
                <Scissors className="h-10 w-10 text-green-500" />
                <Sparkles className="h-5 w-5 text-yellow-400 absolute -top-1 -right-1" />
              </div>
              <span className="bg-gradient-to-r from-green-600 via-blue-600 to-green-600 bg-clip-text text-transparent">
                EasyEdit
              </span>
            </h1>
            <p className="text-gray-600">
              AI-powered video editing - Edit and polish your content
            </p>
          </div>
          <div className="flex items-center gap-3">
            {projectIdFromUrl && <NextStepButton projectId={projectIdFromUrl} />}
            <Button
              size="lg"
              onClick={() => setShowCreateDialog(true)}
              className="bg-gradient-to-r from-green-600 to-blue-600 hover:from-green-700 hover:to-blue-700"
            >
              <Scissors className="w-5 h-5 mr-2" />
              New Editing Project
            </Button>
          </div>
        </div>
      </div>

      {/* Info Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <Card className="border-green-500/30 bg-green-950/10">
          <CardContent className="pt-6">
            <div className="flex items-start gap-3">
              <div className="p-2 bg-green-500/20 rounded-lg">
                <Wand2 className="h-5 w-5 text-green-500" />
              </div>
              <div>
                <h3 className="font-semibold mb-1 text-green-700">Auto Mode</h3>
                <p className="text-sm text-gray-600">
                  AI-driven editing with intelligent presets - one-click professional results
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-blue-500/30 bg-blue-950/10">
          <CardContent className="pt-6">
            <div className="flex items-start gap-3">
              <div className="p-2 bg-blue-500/20 rounded-lg">
                <Settings className="h-5 w-5 text-blue-500" />
              </div>
              <div>
                <h3 className="font-semibold mb-1 text-blue-700">Manual Mode</h3>
                <p className="text-sm text-gray-600">
                  Step-by-step control over each editing tool for professional workflows
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card 
          className="border-purple-500/30 bg-purple-950/10 cursor-pointer hover:border-purple-500 transition-colors"
          onClick={() => navigate('/creator/subtitle-editor')}
        >
          <CardContent className="pt-6">
            <div className="flex items-start gap-3">
              <div className="p-2 bg-purple-500/20 rounded-lg">
                <FileText className="h-5 w-5 text-purple-500" />
              </div>
              <div>
                <h3 className="font-semibold mb-1 text-purple-700 flex items-center gap-2">
                  Subtitle Editor
                  <Badge className="bg-purple-600 text-white text-xs">New</Badge>
                </h3>
                <p className="text-sm text-gray-600">
                  Sync, translate, edit subtitles - SRT, VTT, SSA/ASS formats
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Projects Grid */}
      {loading ? (
        <div className="text-center py-12">
          <Loader2 className="h-12 w-12 animate-spin text-green-500 mx-auto mb-4" />
          <p className="text-gray-500">Loading projects...</p>
        </div>
      ) : projects.length === 0 ? (
        <Card className="border-dashed border-2">
          <CardContent className="text-center py-12">
            <Scissors className="w-20 h-20 text-gray-400 mx-auto mb-4" />
            <h3 className="text-2xl font-semibold text-gray-600 mb-2">No editing projects yet</h3>
            <p className="text-gray-500 mb-6">Create your first video editing project</p>
            <Button
              onClick={() => setShowCreateDialog(true)}
              className="bg-gradient-to-r from-green-600 to-blue-600"
            >
              <Scissors className="w-4 h-4 mr-2" />
              Create Editing Project
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {projects.map((project) => (
            <Card key={project.project_id} className="hover:border-green-500 transition-all group">
              <CardHeader>
                <div className="flex items-start justify-between mb-2">
                  <CardTitle className="text-xl line-clamp-1">{project.title}</CardTitle>
                  {getStatusBadge(project.status)}
                </div>
                <CardDescription className="flex flex-col gap-2">
                  <div className="flex items-center gap-2 text-sm">
                    {project.mode === 'auto' ? <Wand2 className="w-4 h-4" /> : <Settings className="w-4 h-4" />}
                    <span>{project.mode === 'auto' ? 'Auto Mode' : 'Manual Mode'}</span>
                  </div>
                  {project.preset && (
                    <div className="flex items-center gap-2 text-sm">
                      <Sparkles className="w-4 h-4" />
                      <span className="capitalize">{project.preset.replace('_', ' ')}</span>
                    </div>
                  )}
                  <div className="flex items-center gap-1 flex-wrap">
                    {project.selected_tools.map((tool) => (
                      <Badge key={tool} variant="outline" className="text-xs">
                        {getToolIcon(tool)}
                        <span className="ml-1">{tool}</span>
                      </Badge>
                    ))}
                  </div>
                  {project.video_duration_seconds && (
                    <div className="text-xs text-gray-500">
                      Video: {Math.round(project.video_duration_seconds)}s
                    </div>
                  )}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex flex-wrap gap-2">
                  {project.status === 'draft' && !project.video_url && (
                    <Button
                      size="sm"
                      onClick={() => openUploadDialog(project)}
                      className="flex-1 bg-blue-600 hover:bg-blue-700"
                    >
                      <Upload className="w-4 h-4 mr-2" />
                      Upload Video
                    </Button>
                  )}
                  {project.status === 'draft' && project.video_url && (
                    <Button
                      size="sm"
                      onClick={() => handleStartEditing(project.project_id)}
                      className="flex-1 bg-green-600 hover:bg-green-700"
                    >
                      <Play className="w-4 h-4 mr-2" />
                      Start Editing
                    </Button>
                  )}
                  {project.status === 'editing' && (
                    <Button size="sm" variant="outline" className="flex-1" disabled>
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                      Editing...
                    </Button>
                  )}
                  {project.status === 'completed' && (
                    <Button size="sm" className="flex-1 bg-green-600 hover:bg-green-700">
                      <Eye className="w-4 h-4 mr-2" />
                      View Result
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
        <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold flex items-center gap-2">
              <Sparkles className="h-6 w-6 text-green-500" />
              Create Editing Project
            </DialogTitle>
          </DialogHeader>
          
          <form onSubmit={handleCreateProject} className="space-y-6 mt-4">
            {/* Project Title */}
            <div>
              <Label htmlFor="title">Project Title</Label>
              <Input
                id="title"
                placeholder="Enter project title..."
                value={newProject.title}
                onChange={(e) => setNewProject({ ...newProject, title: e.target.value })}
                className="mt-1"
                required
              />
            </div>

            {/* Mode Selection */}
            <div>
              <Label>Editing Mode</Label>
              <div className="grid grid-cols-2 gap-4 mt-2">
                <Card
                  className={`cursor-pointer transition-all ${
                    newProject.mode === 'auto'
                      ? 'border-green-500 border-2 bg-green-50'
                      : 'hover:border-green-300'
                  }`}
                  onClick={() => setNewProject({ ...newProject, mode: 'auto', selected_tools: [] })}
                >
                  <CardContent className="pt-6">
                    <div className="text-center">
                      <Wand2 className="w-8 h-8 mx-auto mb-2 text-green-500" />
                      <h4 className="font-semibold mb-1">Auto Mode</h4>
                      <p className="text-xs text-gray-600">AI-driven with presets</p>
                    </div>
                  </CardContent>
                </Card>

                <Card
                  className={`cursor-pointer transition-all ${
                    newProject.mode === 'manual'
                      ? 'border-blue-500 border-2 bg-blue-50'
                      : 'hover:border-blue-300'
                  }`}
                  onClick={() => setNewProject({ ...newProject, mode: 'manual', preset: '' })}
                >
                  <CardContent className="pt-6">
                    <div className="text-center">
                      <Settings className="w-8 h-8 mx-auto mb-2 text-blue-500" />
                      <h4 className="font-semibold mb-1">Manual Mode</h4>
                      <p className="text-xs text-gray-600">Step-by-step control</p>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </div>

            {/* Preset Selection (Auto Mode) */}
            {newProject.mode === 'auto' && (
              <div>
                <Label>Select Preset</Label>
                <div className="grid grid-cols-2 gap-3 mt-2">
                  {presets.map((preset) => (
                    <Card
                      key={preset.id}
                      className={`cursor-pointer transition-all ${
                        newProject.preset === preset.id
                          ? 'border-green-500 border-2 bg-green-50'
                          : 'hover:border-green-300'
                      }`}
                      onClick={() => setNewProject({ ...newProject, preset: preset.id })}
                    >
                      <CardContent className="p-4">
                        <h4 className="font-semibold text-sm mb-1">{preset.name}</h4>
                        <p className="text-xs text-gray-600 mb-2">{preset.description}</p>
                        <div className="flex gap-1 flex-wrap">
                          {preset.tools.map((tool) => (
                            <Badge key={tool} variant="outline" className="text-xs">
                              {tool}
                            </Badge>
                          ))}
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </div>
            )}

            {/* Tool Selection (Manual Mode) */}
            {newProject.mode === 'manual' && (
              <div>
                <Label>Select Editing Tools</Label>
                <div className="grid grid-cols-1 gap-3 mt-2">
                  {tools.map((tool) => (
                    <Card
                      key={tool.id}
                      className={`cursor-pointer transition-all ${
                        newProject.selected_tools.includes(tool.id)
                          ? 'border-blue-500 border-2 bg-blue-50'
                          : 'hover:border-blue-300'
                      }`}
                      onClick={() => toggleTool(tool.id)}
                    >
                      <CardContent className="p-4">
                        <div className="flex items-start gap-3">
                          {getToolIcon(tool.id)}
                          <div className="flex-1">
                            <h4 className="font-semibold text-sm mb-1">{tool.name}</h4>
                            <p className="text-xs text-gray-600 mb-2">{tool.description}</p>
                            <div className="flex gap-1 flex-wrap">
                              {tool.capabilities.slice(0, 3).map((cap, i) => (
                                <Badge key={i} variant="outline" className="text-xs">
                                  {cap}
                                </Badge>
                              ))}
                            </div>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </div>
            )}

            <div className="flex gap-3">
              <Button type="submit" className="flex-1 bg-gradient-to-r from-green-600 to-blue-600">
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

      {/* Upload Video Dialog */}
      <Dialog open={showUploadDialog} onOpenChange={setShowUploadDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold">
              Upload Video - {selectedProject?.title}
            </DialogTitle>
          </DialogHeader>
          
          <div className="space-y-4 mt-4">
            <div>
              <Label htmlFor="video-upload">Select Video File</Label>
              <Input
                id="video-upload"
                type="file"
                accept="video/*"
                onChange={(e) => setVideoFile(e.target.files[0])}
                className="mt-1"
              />
              {videoFile && (
                <p className="text-sm text-gray-600 mt-2">
                  Selected: {videoFile.name} ({(videoFile.size / (1024 * 1024)).toFixed(2)} MB)
                </p>
              )}
            </div>

            <div className="flex gap-3">
              <Button
                onClick={handleUploadVideo}
                disabled={!videoFile}
                className="flex-1 bg-blue-600 hover:bg-blue-700"
              >
                <Upload className="w-4 h-4 mr-2" />
                Upload Video
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setShowUploadDialog(false);
                  setVideoFile(null);
                  setUploadProgress(0);
                }}
              >
                Cancel
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default EasyEdit;
