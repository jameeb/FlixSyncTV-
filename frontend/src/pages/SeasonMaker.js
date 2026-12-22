import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { 
  Film, Home, Plus, Folder, Play, Calendar, 
  Layers, ArrowRight, Search, TrendingUp, ArrowLeft
} from 'lucide-react';
import { toast } from 'sonner';
import { useWorkflow } from '@/contexts/WorkflowContext';
import { WorkflowBar, NextStepButton } from '@/components/WorkflowBar';

const SeasonMaker = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const projectIdFromUrl = searchParams.get('project');
  
  const { currentWorkflow, loadWorkflow, createWorkflow } = useWorkflow();
  
  const [projects, setProjects] = useState([]);
  const [allSeasons, setAllSeasons] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [showNewProjectModal, setShowNewProjectModal] = useState(false);
  const [newSeasonTitle, setNewSeasonTitle] = useState('');
  const [newSeasonOutline, setNewSeasonOutline] = useState('');
  const [episodeFormat, setEpisodeFormat] = useState('standard');
  const [showAITools, setShowAITools] = useState(false);
  const [aiPrompt, setAiPrompt] = useState('');
  const [aiGenerating, setAiGenerating] = useState(false);
  const [generatedContent, setGeneratedContent] = useState('');
  const [sacarrAnalysis, setSacarrAnalysis] = useState(null);
  const [stats, setStats] = useState({
    totalProjects: 0,
    totalSeasons: 0,
    totalEpisodes: 0
  });

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    // Load workflow if project ID is in URL
    if (projectIdFromUrl) {
      loadWorkflow(projectIdFromUrl);
    }
  }, [projectIdFromUrl, loadWorkflow]);

  const loadData = async () => {
    setLoading(true);
    try {
      const projectsRes = await api.get('/creator/projects');
      const projectsList = projectsRes.data || [];
      setProjects(projectsList);

      // Load all seasons for all projects
      const seasonsData = [];
      let totalEpisodes = 0;

      for (const project of projectsList) {
        try {
          const seasonsRes = await api.get(`/creator/projects/${project.id}/seasons`);
          const seasons = seasonsRes.data || [];
          
          for (const season of seasons) {
            // Get episode count for each season
            try {
              const episodesRes = await api.get(`/creator/seasons/${season.id}/episodes`);
              const episodeCount = episodesRes.data?.length || 0;
              totalEpisodes += episodeCount;
              
              seasonsData.push({
                ...season,
                projectId: project.id,
                projectTitle: project.title,
                episodeCount
              });
            } catch (err) {
              // Silently handle - just use 0 episodes
              seasonsData.push({
                ...season,
                projectId: project.id,
                projectTitle: project.title,
                episodeCount: 0
              });
            }
          }
        } catch (err) {
          // Silently handle - just skip this project's seasons
          console.error(`Failed to load seasons for project ${project.id}`, err);
        }
      }

      setAllSeasons(seasonsData);
      setStats({
        totalProjects: projectsList.length,
        totalSeasons: seasonsData.length,
        totalEpisodes
      });
    } catch (err) {
      console.error('Failed to load data:', err);
      // Silently handle - Season Maker endpoints may not be implemented yet
      // Just show empty state instead of error toast
      setProjects([]);
      setAllSeasons([]);
      setStats({ totalProjects: 0, totalSeasons: 0, totalEpisodes: 0 });
    } finally {
      setLoading(false);
    }
  };

  const handleCreateSeason = async () => {
    if (!newSeasonTitle.trim()) {
      toast.error('Please enter a season title');
      return;
    }

    try {
      // First, create a project if none exist, or use existing
      let projectId;
      
      if (projects.length === 0) {
        // Create a default project
        const projectRes = await api.post('/creator/projects', {
          title: 'My Series',
          type: 'series'
        });
        projectId = projectRes.data.project.id;
      } else {
        // Use the first project
        projectId = projects[0].id;
      }

      // Create the season
      const seasonRes = await api.post(`/creator/projects/${projectId}/seasons`, {
        title: newSeasonTitle,
        description: newSeasonOutline || 'Season outline',
        episode_format: episodeFormat
      });
      
      // Create workflow for this project
      await createWorkflow(projectId, 'season', newSeasonTitle);
      
      const formatNames = {
        'micro': 'Micro Series',
        'standard': 'Standard',
        'premium': 'Premium Standard'
      };
      
      toast.success(`Season created as ${formatNames[episodeFormat]}! Workflow started.`);
      setShowNewProjectModal(false);
      setNewSeasonTitle('');
      setNewSeasonOutline('');
      setEpisodeFormat('standard');
      await loadData();
      
      // Navigate to the project with workflow
      navigate(`/creator/season-maker?project=${projectId}`);
    } catch (err) {
      console.error('Failed to create season:', err);
      toast.error('Failed to create season');
    }
  };

  const handleAIGeneration = async () => {
    if (!aiPrompt.trim()) {
      toast.error('Please enter a prompt');
      return;
    }

    setAiGenerating(true);
    setGeneratedContent('');
    setSacarrAnalysis(null);

    try {
      // Step 1: Generate content
      toast.info('Generating content with AI...');
      const generateRes = await api.post('/sacarr/generate-script', {
        concept: aiPrompt,
        include_sacarr: true
      });

      if (!generateRes.data.success) throw new Error(generateRes.data.error);
      const content = generateRes.data.script;
      setGeneratedContent(content);

      // Step 2: Automatically run S.A.C.A.R.R analysis
      toast.info('Analyzing with S.A.C.A.R.R framework...');
      const analysisRes = await api.post('/sacarr/plot-analysis', {
        plot_summary: content
      });

      if (!analysisRes.data.success) throw new Error(analysisRes.data.error);
      setSacarrAnalysis({ analysis: analysisRes.data.analysis });
      toast.success('Content generated and analyzed!');
    } catch (err) {
      console.error('AI generation failed:', err);
      toast.error(err.message || 'Failed to generate content');
    } finally {
      setAiGenerating(false);
    }
  };

  const filteredSeasons = allSeasons.filter(season =>
    season.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    season.projectTitle.toLowerCase().includes(searchQuery.toLowerCase())
  );

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center">
        <div className="text-white text-xl">Loading Season Maker...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Workflow Progress Bar */}
      {projectIdFromUrl && <WorkflowBar projectId={projectIdFromUrl} />}
      
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator')}
              className="text-white hover:bg-slate-800"
            >
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back
            </Button>
            <div className="flex items-center gap-2">
              <Layers className="w-7 h-7 text-purple-400" />
              <span className="text-2xl font-bold text-white">Season Maker</span>
            </div>
          </div>
          <div className="flex items-center gap-4">
            {projectIdFromUrl && <NextStepButton projectId={projectIdFromUrl} />}
            <Button variant="ghost" onClick={() => navigate('/')}>
              <Home className="w-4 h-4 mr-2" />
              Home
            </Button>
            <Button variant="ghost" onClick={() => navigate('/creator')}>
              <Film className="w-4 h-4 mr-2" />
              Dashboard
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-12">
        {/* Stats Overview */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <Card className="bg-gradient-to-br from-blue-900/30 to-blue-800/20 border-blue-700/50">
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-blue-300 mb-1">Total Projects</p>
                  <p className="text-4xl font-bold text-white">{stats.totalProjects}</p>
                </div>
                <Folder className="w-12 h-12 text-blue-400 opacity-50" />
              </div>
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-purple-900/30 to-purple-800/20 border-purple-700/50">
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-purple-300 mb-1">Total Seasons</p>
                  <p className="text-4xl font-bold text-white">{stats.totalSeasons}</p>
                </div>
                <Layers className="w-12 h-12 text-purple-400 opacity-50" />
              </div>
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-emerald-900/30 to-emerald-800/20 border-emerald-700/50">
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-emerald-300 mb-1">Total Episodes</p>
                  <p className="text-4xl font-bold text-white">{stats.totalEpisodes}</p>
                </div>
                <Play className="w-12 h-12 text-emerald-400 opacity-50" />
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Quick Actions */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          <Card className="bg-slate-900/50 border-slate-800 hover:border-purple-500/50 transition-all cursor-pointer group">
            <CardContent 
              className="p-6"
              onClick={() => setShowNewProjectModal(true)}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className="w-12 h-12 rounded-lg bg-gradient-to-br from-purple-600 to-blue-600 flex items-center justify-center">
                    <Plus className="w-6 h-6 text-white" />
                  </div>
                  <div>
                    <h3 className="text-lg font-semibold text-white group-hover:text-purple-400 transition-colors">
                      Add a Season
                    </h3>
                    <p className="text-sm text-gray-400">Create a new season with outline</p>
                  </div>
                </div>
                <ArrowRight className="w-6 h-6 text-gray-600 group-hover:text-purple-400 transition-colors" />
              </div>
            </CardContent>
          </Card>

          <Card className="bg-slate-900/50 border-slate-800 hover:border-emerald-500/50 transition-all cursor-pointer group">
            <CardContent 
              className="p-6"
              onClick={() => setShowAITools(true)}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className="w-12 h-12 rounded-lg bg-gradient-to-br from-emerald-600 to-teal-600 flex items-center justify-center">
                    <TrendingUp className="w-6 h-6 text-white" />
                  </div>
                  <div>
                    <h3 className="text-lg font-semibold text-white group-hover:text-emerald-400 transition-colors">
                      AI Content Generation
                    </h3>
                    <p className="text-sm text-gray-400">Generate scripts with S.A.C.A.R.R framework</p>
                  </div>
                </div>
                <ArrowRight className="w-6 h-6 text-gray-600 group-hover:text-emerald-400 transition-colors" />
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Search */}
        <div className="mb-6">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 w-5 h-5" />
            <Input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search seasons or projects..."
              className="pl-10 bg-slate-900/50 border-slate-700 text-white"
            />
          </div>
        </div>

        {/* All Seasons List */}
        <div className="mb-6">
          <h2 className="text-2xl font-bold text-white mb-4 flex items-center gap-2">
            <Layers className="w-6 h-6 text-purple-400" />
            All Seasons
          </h2>
        </div>

        {filteredSeasons.length === 0 ? (
          <Card className="bg-slate-900/50 border-slate-800">
            <CardContent className="text-center py-16">
              <Layers className="w-16 h-16 mx-auto mb-4 text-gray-600" />
              <p className="text-gray-400 mb-4">
                {searchQuery ? 'No seasons found matching your search' : 'No seasons yet. Click "Add a Season" above to get started!'}
              </p>
            </CardContent>
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredSeasons.map((season) => (
              <Card 
                key={season.id}
                className="bg-slate-900/50 border-slate-800 hover:border-purple-500/50 transition-all cursor-pointer group"
                onClick={() => navigate(`/creator/project/${season.projectId}/season/${season.id}`)}
              >
                <CardContent className="p-6">
                  <div className="mb-4">
                    <div className="flex items-center justify-between mb-2">
                      <div className="w-14 h-14 rounded-lg bg-gradient-to-br from-purple-600 to-blue-600 flex items-center justify-center text-white font-bold text-lg">
                        S{season.season_number}
                      </div>
                      <div className="text-right">
                        <p className="text-2xl font-bold text-white">{season.episodeCount}</p>
                        <p className="text-xs text-gray-400">Episodes</p>
                      </div>
                    </div>
                    <h3 className="text-lg font-semibold text-white mb-1 group-hover:text-purple-400 transition-colors">
                      {season.title}
                    </h3>
                    <p className="text-sm text-gray-400 flex items-center gap-1">
                      <Folder className="w-3 h-3" />
                      {season.projectTitle}
                    </p>
                  </div>
                  <Button 
                    variant="outline" 
                    className="w-full"
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(`/creator/project/${season.projectId}/season/${season.id}`);
                    }}
                  >
                    <Calendar className="w-4 h-4 mr-2" />
                    Manage Episodes
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </main>

      {/* Add Season Modal */}
      {showNewProjectModal && (
        <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-700 rounded-lg p-6 w-full max-w-lg">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-2xl font-bold text-white">Add a Season</h2>
              <button
                onClick={() => {
                  setShowNewProjectModal(false);
                  setNewSeasonTitle('');
                  setNewSeasonOutline('');
                  setEpisodeFormat('standard');
                }}
                className="text-gray-400 hover:text-white transition-colors"
              >
                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            
            <div className="space-y-4">
              <div>
                <label className="block text-sm text-gray-400 mb-2">Title</label>
                <Input
                  value={newSeasonTitle}
                  onChange={(e) => setNewSeasonTitle(e.target.value)}
                  placeholder="e.g., Season 1: The Beginning"
                  className="bg-slate-800 border-slate-600 text-white"
                  autoFocus
                />
              </div>

              <div>
                <label className="block text-sm text-gray-400 mb-2">Season Outline</label>
                <textarea
                  value={newSeasonOutline}
                  onChange={(e) => setNewSeasonOutline(e.target.value)}
                  placeholder="Describe the season arc, key episodes, character development..."
                  className="w-full h-32 bg-slate-800 border border-slate-600 rounded-lg p-3 text-white resize-none"
                />
              </div>

              <div>
                <label className="block text-sm text-gray-400 mb-2">Episode Format</label>
                <div className="grid grid-cols-3 gap-3">
                  <button
                    onClick={() => setEpisodeFormat('micro')}
                    className={`p-4 rounded-lg border-2 transition-all text-left ${
                      episodeFormat === 'micro'
                        ? 'border-blue-500 bg-blue-500/20'
                        : 'border-slate-700 bg-slate-800 hover:border-slate-600'
                    }`}
                  >
                    <div className="text-sm font-bold text-white mb-1">Micro</div>
                    <div className="text-xs text-gray-400">10–15 min</div>
                  </button>

                  <button
                    onClick={() => setEpisodeFormat('standard')}
                    className={`p-4 rounded-lg border-2 transition-all text-left ${
                      episodeFormat === 'standard'
                        ? 'border-purple-500 bg-purple-500/20'
                        : 'border-slate-700 bg-slate-800 hover:border-slate-600'
                    }`}
                  >
                    <div className="text-sm font-bold text-white mb-1">Standard</div>
                    <div className="text-xs text-gray-400">20–30 min</div>
                  </button>

                  <button
                    onClick={() => setEpisodeFormat('premium')}
                    className={`p-4 rounded-lg border-2 transition-all text-left ${
                      episodeFormat === 'premium'
                        ? 'border-amber-500 bg-amber-500/20'
                        : 'border-slate-700 bg-slate-800 hover:border-slate-600'
                    }`}
                  >
                    <div className="text-sm font-bold text-white mb-1">Premium</div>
                    <div className="text-xs text-gray-400">45–60 min</div>
                  </button>
                </div>
                <p className="text-xs text-gray-500 mt-2">
                  {episodeFormat === 'micro' && '⚡ Quick-watch content, perfect for mobile'}
                  {episodeFormat === 'standard' && '📺 Traditional TV episode length'}
                  {episodeFormat === 'premium' && '🎬 Cinematic, feature-length episodes'}
                </p>
              </div>
            </div>

            <div className="flex gap-3 mt-6">
              <Button
                onClick={handleCreateSeason}
                className="flex-1 bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
              >
                Create Season
              </Button>
              <Button
                onClick={() => {
                  setShowNewProjectModal(false);
                  setNewSeasonTitle('');
                  setNewSeasonOutline('');
                  setEpisodeFormat('standard');
                }}
                variant="outline"
                className="border-slate-600"
              >
                Cancel
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* AI Content Generation Modal with S.A.C.A.R.R */}
      {showAITools && (
        <div className="fixed inset-0 bg-black/80 z-50 overflow-y-auto">
          <div className="min-h-screen flex items-center justify-center p-4">
            <div className="bg-slate-900 border border-slate-700 rounded-lg w-full max-w-4xl max-h-[90vh] overflow-y-auto">
              {/* Header */}
              <div className="sticky top-0 bg-slate-900 border-b border-slate-700 p-6 flex items-center justify-between">
                <div>
                  <h2 className="text-2xl font-bold text-white mb-1">AI Content Generation</h2>
                  <p className="text-sm text-emerald-400">Powered by S.A.C.A.R.R Storytelling Framework</p>
                </div>
                <Button
                  onClick={() => {
                    setShowAITools(false);
                    setAiPrompt('');
                    setGeneratedContent('');
                    setSacarrAnalysis(null);
                  }}
                  variant="ghost"
                  className="text-white"
                >
                  ✕
                </Button>
              </div>

              <div className="p-6 space-y-6">
                {/* S.A.C.A.R.R Framework Info */}
                <div className="bg-emerald-600/10 border border-emerald-600/30 rounded-lg p-4">
                  <h3 className="text-emerald-400 font-bold mb-2">S.A.C.A.R.R Framework</h3>
                  <p className="text-sm text-gray-300 mb-2">
                    Every generation automatically includes storytelling analysis:
                  </p>
                  <div className="grid grid-cols-2 gap-2 text-xs text-gray-400">
                    <div>• <strong>S</strong>ituation - Context</div>
                    <div>• <strong>A</strong>ction - Plot movement</div>
                    <div>• <strong>C</strong>onflict - Tension</div>
                    <div>• <strong>A</strong>rc - Character development</div>
                    <div>• <strong>R</strong>esolution - Closure</div>
                    <div>• <strong>R</strong>esonance - Impact</div>
                  </div>
                </div>

                {/* Input */}
                <div>
                  <label className="block text-sm text-gray-400 mb-2">
                    Describe what you want to create
                  </label>
                  <textarea
                    value={aiPrompt}
                    onChange={(e) => setAiPrompt(e.target.value)}
                    placeholder="Example: Write a pilot episode for a sci-fi series about a detective who can see into parallel universes..."
                    className="w-full h-32 bg-slate-800 border border-slate-600 rounded-lg p-3 text-white resize-none"
                    disabled={aiGenerating}
                  />
                </div>

                <Button
                  onClick={handleAIGeneration}
                  disabled={aiGenerating || !aiPrompt.trim()}
                  className="w-full bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700"
                >
                  {aiGenerating ? (
                    <>
                      <TrendingUp className="w-4 h-4 mr-2 animate-spin" />
                      Generating with S.A.C.A.R.R...
                    </>
                  ) : (
                    <>
                      <TrendingUp className="w-4 h-4 mr-2" />
                      Generate Content
                    </>
                  )}
                </Button>

                {/* Generated Content */}
                {generatedContent && (
                  <div className="space-y-4">
                    <div>
                      <h3 className="text-lg font-bold text-white mb-2">Generated Content</h3>
                      <div className="bg-slate-800 border border-slate-600 rounded-lg p-4 text-gray-300 whitespace-pre-wrap max-h-64 overflow-y-auto">
                        {generatedContent}
                      </div>
                      <Button
                        onClick={() => {
                          navigator.clipboard.writeText(generatedContent);
                          toast.success('Copied to clipboard!');
                        }}
                        variant="outline"
                        className="mt-2 border-slate-600"
                        size="sm"
                      >
                        Copy to Clipboard
                      </Button>
                    </div>

                    {/* S.A.C.A.R.R Analysis */}
                    {sacarrAnalysis && (
                      <div className="bg-emerald-600/5 border border-emerald-600/20 rounded-lg p-4">
                        <h3 className="text-emerald-400 font-bold mb-3 flex items-center gap-2">
                          <TrendingUp className="w-5 h-5" />
                          S.A.C.A.R.R Analysis
                        </h3>
                        <div className="space-y-3 text-sm">
                          {Object.entries(sacarrAnalysis).map(([key, value]) => (
                            <div key={key}>
                              <strong className="text-emerald-300 capitalize">{key}:</strong>
                              <p className="text-gray-300 mt-1">{value}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Empty State */}
                {!generatedContent && !aiGenerating && (
                  <div className="text-center py-8 text-gray-500">
                    <TrendingUp className="w-12 h-12 mx-auto mb-3 opacity-50" />
                    <p>Enter a prompt and click Generate to create content</p>
                    <p className="text-xs mt-2">S.A.C.A.R.R analysis included automatically</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SeasonMaker;
