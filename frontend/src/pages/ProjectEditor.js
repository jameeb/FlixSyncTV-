import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Card } from '@/components/ui/card';
import { ArrowLeft, Plus, Upload, Sparkles, Users, Film, FileText, Wand2 } from 'lucide-react';
import { toast } from 'sonner';

const ProjectEditor = () => {
  const { projectId } = useParams();
  const { api } = useAuth();
  const navigate = useNavigate();
  
  const [project, setProject] = useState(null);
  const [seasons, setSeasons] = useState([]);
  const [characters, setCharacters] = useState([]);
  const [aiJobs, setAiJobs] = useState([]);
  
  const [showNewSeason, setShowNewSeason] = useState(false);
  const [showNewCharacter, setShowNewCharacter] = useState(false);
  const [showAITools, setShowAITools] = useState(false);
  
  const [newSeason, setNewSeason] = useState({ season_number: 1, title: '' });
  const [newCharacter, setNewCharacter] = useState({ name: '', description: '' });
  const [aiPrompt, setAiPrompt] = useState('');
  const [selectedAITool, setSelectedAITool] = useState('ltx-studio');

  useEffect(() => {
    loadProject();
    loadSeasons();
    loadCharacters();
    loadAIJobs();
  }, [projectId]);

  const loadProject = async () => {
    try {
      const res = await api.get(`/creator/projects/${projectId}`);
      setProject(res.data);
    } catch (err) {
      toast.error('Failed to load project');
    }
  };

  const loadSeasons = async () => {
    try {
      const res = await api.get(`/creator/projects/${projectId}/seasons`);
      setSeasons(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const loadCharacters = async () => {
    try {
      const res = await api.get(`/creator/projects/${projectId}/characters`);
      setCharacters(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const loadAIJobs = async () => {
    try {
      const res = await api.get('/creator/ai-jobs');
      setAiJobs(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const handleCreateSeason = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/creator/projects/${projectId}/seasons`, newSeason);
      toast.success('Season created!');
      setShowNewSeason(false);
      setNewSeason({ season_number: seasons.length + 1, title: '' });
      loadSeasons();
    } catch (err) {
      toast.error('Failed to create season');
    }
  };

  const handleCreateCharacter = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/creator/projects/${projectId}/characters`, newCharacter);
      toast.success('Character created!');
      setShowNewCharacter(false);
      setNewCharacter({ name: '', description: '' });
      loadCharacters();
    } catch (err) {
      toast.error('Failed to create character');
    }
  };

  const handlePublish = async () => {
    try {
      await api.post(`/creator/projects/${projectId}/publish`);
      toast.success('Project published to FlixSyncTV!');
      loadProject();
    } catch (err) {
      toast.error('Failed to publish project');
    }
  };

  const handleAIGeneration = async (e) => {
    e.preventDefault();
    try {
      await api.post('/creator/ai-jobs', {
        job_type: selectedAITool,
        input_data: { prompt: aiPrompt }
      });
      toast.success('AI generation started!');
      setShowAITools(false);
      setAiPrompt('');
      loadAIJobs();
    } catch (err) {
      toast.error('Failed to start AI generation');
    }
  };

  const aiTools = [
    { id: 'ltx-studio', name: 'Cinematic Video Layer', description: 'Video generation from text' },
    { id: 'holocine', name: 'Multi-Shot Narrative', description: 'Cinematic scene creation' },
    { id: 'skyreel', name: 'Facial Performance', description: 'Long-form video generation' },
    { id: 'character-design', name: 'Character Design', description: 'Anime & realistic characters' },
    { id: 'omnipaint', name: 'OmniPaint', description: 'Image editing & generation' },
    { id: 'voice-tts', name: 'Voice TTS', description: 'Text-to-speech generation' },
  ];

  if (!project) return <div className="min-h-screen bg-slate-950 flex items-center justify-center text-white">Loading...</div>;

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Button 
                variant="ghost" 
                onClick={() => navigate('/creator')}
                data-testid="back-to-dashboard-btn"
              >
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back
              </Button>
              <div>
                <h1 className="text-2xl font-bold text-white">{project.title}</h1>
                <p className="text-sm text-gray-400">{project.status === 'published' ? 'Published' : 'Private'}</p>
              </div>
            </div>
            <div className="flex gap-2">
              <Button 
                onClick={() => setShowAITools(true)}
                variant="outline"
                data-testid="ai-tools-btn"
              >
                <Wand2 className="w-4 h-4 mr-2" />
                AI Tools
              </Button>
              {project.status === 'private' && (
                <Button 
                  onClick={handlePublish}
                  className="bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700"
                  data-testid="publish-btn"
                >
                  <Upload className="w-4 h-4 mr-2" />
                  Publish to FlixSyncTV
                </Button>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        <Tabs defaultValue="seasons" className="w-full">
          <TabsList className="bg-slate-800 mb-6">
            <TabsTrigger value="seasons" data-testid="seasons-tab">Seasons & Episodes</TabsTrigger>
            <TabsTrigger value="characters" data-testid="characters-tab">Characters</TabsTrigger>
            <TabsTrigger value="ai-jobs" data-testid="ai-jobs-tab">AI Jobs</TabsTrigger>
          </TabsList>

          {/* Seasons Tab */}
          <TabsContent value="seasons" data-testid="seasons-content">
            <div className="flex justify-between items-center mb-6">
              <h2 className="text-2xl font-bold text-white">Seasons</h2>
              <Button onClick={() => setShowNewSeason(true)} data-testid="new-season-btn">
                <Plus className="w-4 h-4 mr-2" />
                New Season
              </Button>
            </div>
            
            {seasons.length === 0 ? (
              <div className="text-center py-12 text-gray-400" data-testid="empty-seasons">
                <Film className="w-16 h-16 mx-auto mb-4 text-gray-600" />
                <p>No seasons yet. Create your first season to get started.</p>
              </div>
            ) : (
              <div className="space-y-4" data-testid="seasons-list">
                {seasons.map((season) => (
                  <Card 
                    key={season.id} 
                    className="p-6 bg-slate-800/50 border-slate-700 hover:border-purple-500/50 transition-all cursor-pointer" 
                    data-testid={`season-card-${season.id}`}
                    onClick={() => navigate(`/creator/project/${projectId}/season/${season.id}`)}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-4">
                        <div className="w-12 h-12 rounded-lg bg-gradient-to-br from-purple-600 to-blue-600 flex items-center justify-center text-white font-bold">
                          S{season.season_number}
                        </div>
                        <div>
                          <h3 className="text-lg font-semibold text-white">{season.title}</h3>
                          <p className="text-sm text-gray-400">Season {season.season_number}</p>
                        </div>
                      </div>
                      <Button 
                        variant="outline" 
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/creator/project/${projectId}/season/${season.id}`);
                        }}
                      >
                        Manage Episodes
                      </Button>
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          {/* Characters Tab */}
          <TabsContent value="characters" data-testid="characters-content">
            <div className="flex justify-between items-center mb-6">
              <h2 className="text-2xl font-bold text-white">Characters</h2>
              <Button onClick={() => setShowNewCharacter(true)} data-testid="new-character-btn">
                <Plus className="w-4 h-4 mr-2" />
                New Character
              </Button>
            </div>
            
            {characters.length === 0 ? (
              <div className="text-center py-12 text-gray-400" data-testid="empty-characters">
                <Users className="w-16 h-16 mx-auto mb-4 text-gray-600" />
                <p>No characters yet. Create your first character.</p>
              </div>
            ) : (
              <div className="content-grid" data-testid="characters-grid">
                {characters.map((character) => (
                  <Card key={character.id} className="p-6 bg-slate-800/50 border-slate-700" data-testid={`character-card-${character.id}`}>
                    <div className="aspect-square bg-gradient-to-br from-purple-900/40 to-blue-900/40 rounded-lg mb-4 flex items-center justify-center">
                      <Users className="w-12 h-12 text-purple-300" />
                    </div>
                    <h3 className="text-lg font-semibold text-white mb-2">{character.name}</h3>
                    <p className="text-sm text-gray-400 line-clamp-3">{character.description}</p>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          {/* AI Jobs Tab */}
          <TabsContent value="ai-jobs" data-testid="ai-jobs-content">
            <h2 className="text-2xl font-bold text-white mb-6">Recent AI Jobs</h2>
            
            {aiJobs.length === 0 ? (
              <div className="text-center py-12 text-gray-400" data-testid="empty-ai-jobs">
                <Sparkles className="w-16 h-16 mx-auto mb-4 text-gray-600" />
                <p>No AI jobs yet. Use AI tools to generate content.</p>
              </div>
            ) : (
              <div className="space-y-3" data-testid="ai-jobs-list">
                {aiJobs.slice(0, 10).map((job) => (
                  <Card key={job.id} className="p-4 bg-slate-800/50 border-slate-700" data-testid={`ai-job-${job.id}`}>
                    <div className="flex items-center justify-between">
                      <div>
                        <h3 className="text-white font-medium">{job.job_type}</h3>
                        <p className="text-sm text-gray-400">{new Date(job.created_at).toLocaleString()}</p>
                      </div>
                      <span className={`px-3 py-1 rounded-full text-xs font-semibold ${
                        job.status === 'completed' ? 'bg-green-900/40 text-green-300' :
                        job.status === 'processing' ? 'bg-blue-900/40 text-blue-300' :
                        job.status === 'failed' ? 'bg-red-900/40 text-red-300' :
                        'bg-gray-800 text-gray-400'
                      }`}>
                        {job.status}
                      </span>
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </main>

      {/* New Season Modal */}
      <Dialog open={showNewSeason} onOpenChange={setShowNewSeason}>
        <DialogContent className="bg-slate-900 border-slate-700" data-testid="new-season-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">Create New Season</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreateSeason} className="space-y-4">
            <div>
              <Label htmlFor="season-number" className="text-gray-300">Season Number</Label>
              <Input
                id="season-number"
                type="number"
                min="1"
                value={newSeason.season_number}
                onChange={(e) => setNewSeason({...newSeason, season_number: parseInt(e.target.value)})}
                className="bg-slate-800 border-slate-700 text-white"
                required
                data-testid="season-number-input"
              />
            </div>
            <div>
              <Label htmlFor="season-title" className="text-gray-300">Season Title</Label>
              <Input
                id="season-title"
                placeholder="The Beginning"
                value={newSeason.title}
                onChange={(e) => setNewSeason({...newSeason, title: e.target.value})}
                className="bg-slate-800 border-slate-700 text-white"
                required
                data-testid="season-title-input"
              />
            </div>
            <Button type="submit" className="w-full" data-testid="create-season-submit-btn">
              Create Season
            </Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* New Character Modal */}
      <Dialog open={showNewCharacter} onOpenChange={setShowNewCharacter}>
        <DialogContent className="bg-slate-900 border-slate-700" data-testid="new-character-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">Create New Character</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreateCharacter} className="space-y-4">
            <div>
              <Label htmlFor="character-name" className="text-gray-300">Character Name</Label>
              <Input
                id="character-name"
                placeholder="John Doe"
                value={newCharacter.name}
                onChange={(e) => setNewCharacter({...newCharacter, name: e.target.value})}
                className="bg-slate-800 border-slate-700 text-white"
                required
                data-testid="character-name-input"
              />
            </div>
            <div>
              <Label htmlFor="character-description" className="text-gray-300">Description</Label>
              <Textarea
                id="character-description"
                placeholder="Character background, personality, appearance..."
                value={newCharacter.description}
                onChange={(e) => setNewCharacter({...newCharacter, description: e.target.value})}
                className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
                data-testid="character-description-input"
              />
            </div>
            <Button type="submit" className="w-full" data-testid="create-character-submit-btn">
              Create Character
            </Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* AI Tools Modal */}
      <Dialog open={showAITools} onOpenChange={setShowAITools}>
        <DialogContent className="bg-slate-900 border-slate-700 max-w-2xl" data-testid="ai-tools-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">AI Tools (MiniMax M2)</DialogTitle>
          </DialogHeader>
          
          <div className="grid grid-cols-2 gap-3 mb-4">
            {aiTools.map((tool) => (
              <button
                key={tool.id}
                onClick={() => setSelectedAITool(tool.id)}
                className={`p-4 rounded-lg border-2 text-left transition ${
                  selectedAITool === tool.id 
                    ? 'bg-purple-900/40 border-purple-500' 
                    : 'bg-slate-800 border-slate-700 hover:border-slate-600'
                }`}
                data-testid={`ai-tool-${tool.id}`}
              >
                <h4 className="text-white font-semibold mb-1">{tool.name}</h4>
                <p className="text-xs text-gray-400">{tool.description}</p>
              </button>
            ))}
          </div>
          
          <form onSubmit={handleAIGeneration} className="space-y-4">
            <div>
              <Label htmlFor="ai-prompt" className="text-gray-300">Prompt</Label>
              <Textarea
                id="ai-prompt"
                placeholder="Describe what you want to generate..."
                value={aiPrompt}
                onChange={(e) => setAiPrompt(e.target.value)}
                className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
                required
                data-testid="ai-prompt-input"
              />
            </div>
            <Button type="submit" className="w-full" data-testid="generate-ai-submit-btn">
              <Sparkles className="w-4 h-4 mr-2" />
              Generate (Mocked)
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default ProjectEditor;