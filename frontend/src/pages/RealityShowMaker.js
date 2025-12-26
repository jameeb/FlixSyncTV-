import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Slider } from '@/components/ui/slider';
import { ScrollArea } from '@/components/ui/scroll-area';
import { 
  Users, Tv, Drama, BarChart3, Play, Pause, SkipForward, 
  Crown, Heart, Swords, MessageSquare, Home, Loader2,
  Sparkles, Trophy, AlertTriangle, ArrowLeft, Plus,
  ChevronRight, Star, Flame, Shield, Target, Zap
} from 'lucide-react';
import { toast } from 'sonner';
import { useWorkflow } from '@/contexts/WorkflowContext';
import { WorkflowBar, NextStepButton } from '@/components/WorkflowBar';

const RealityShowMaker = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const projectIdFromUrl = searchParams.get('project');
  
  const { currentWorkflow, loadWorkflow, createWorkflow } = useWorkflow();
  
  // Show Setup State
  const [showName, setShowName] = useState('');
  const [showType, setShowType] = useState('competition');
  const [numContestants, setNumContestants] = useState(12);
  const [environmentType, setEnvironmentType] = useState('luxury_mansion');
  const [dramaLevel, setDramaLevel] = useState('high');
  
  // Simulation State
  const [contestants, setContestants] = useState([]);
  const [environment, setEnvironment] = useState(null);
  const [currentEpisode, setCurrentEpisode] = useState(0);
  const [episodeHistory, setEpisodeHistory] = useState([]);
  const [currentEpisodeData, setCurrentEpisodeData] = useState(null);
  
  // UI State
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (projectIdFromUrl) {
      loadWorkflow(projectIdFromUrl);
    }
  }, [projectIdFromUrl, loadWorkflow]);
  const [loadingStep, setLoadingStep] = useState('');
  const [activeTab, setActiveTab] = useState('setup');
  const [selectedContestant, setSelectedContestant] = useState(null);

  // Generate Cast using Neighborly Engine
  const handleGenerateCast = async () => {
    if (!showName.trim()) {
      toast.error('Please enter a show name');
      return;
    }
    
    setLoading(true);
    setLoadingStep('Casting contestants...');
    
    try {
      const res = await api.post('/reality-show/neighborly/generate-cast', {
        show_name: showName,
        show_type: showType,
        num_contestants: numContestants,
        age_range: [21, 45],
        include_archetypes: ['villain', 'hero', 'underdog', 'strategist', 'wildcard', 'romantic']
      });
      
      if (res.data.success) {
        setContestants(res.data.contestants);
        toast.success(`Cast of ${res.data.cast_size} contestants generated!`);
        setActiveTab('cast');
      }
    } catch (err) {
      toast.error('Failed to generate cast: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
      setLoadingStep('');
    }
  };

  // Create Environment using AgentSociety Engine
  const handleCreateEnvironment = async () => {
    setLoading(true);
    setLoadingStep('Building the set...');
    
    try {
      const res = await api.post('/reality-show/agentsociety/create-environment', {
        show_name: showName,
        environment_type: environmentType,
        contestant_count: contestants.length,
        include_twists: true
      });
      
      if (res.data.success) {
        setEnvironment(res.data.environment);
        toast.success('Environment created!');
        setActiveTab('environment');
      }
    } catch (err) {
      toast.error('Failed to create environment: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
      setLoadingStep('');
    }
  };

  // Run Episode using all engines
  const handleRunEpisode = async () => {
    if (!contestants.length || !environment) {
      toast.error('Please generate cast and environment first');
      return;
    }
    
    setLoading(true);
    const nextEpisode = currentEpisode + 1;
    setLoadingStep(`Filming Episode ${nextEpisode}...`);
    
    try {
      const res = await api.post('/reality-show/run-episode', {
        show_name: showName,
        show_type: showType,
        episode_number: nextEpisode,
        contestants: contestants,
        environment: environment,
        previous_events: episodeHistory.flatMap(ep => ep.drama_summary || []),
        drama_level: dramaLevel,
        elimination_type: 'vote',
        safe_contestants: []
      });
      
      if (res.data.success) {
        setCurrentEpisode(nextEpisode);
        setCurrentEpisodeData(res.data);
        setEpisodeHistory([...episodeHistory, res.data]);
        
        // Update contestants with new stats and remove eliminated
        if (res.data.eliminated) {
          setContestants(contestants.filter(c => 
            c.id !== res.data.eliminated.id && c.name !== res.data.eliminated.name
          ));
          toast.info(`${res.data.eliminated.name} has been eliminated!`);
        }
        
        // Update contestant stats from standings
        if (res.data.standings) {
          setContestants(prev => prev.map(c => {
            const standing = res.data.standings.find(s => s.id === c.id || s.name === c.name);
            if (standing) {
              return {
                ...c,
                stats: {
                  influence: standing.influence,
                  likability: standing.likability,
                  threat_level: standing.threat_level,
                  alliances: standing.alliances,
                  enemies: standing.enemies
                }
              };
            }
            return c;
          }));
        }
        
        toast.success(`Episode ${nextEpisode} complete!`);
        setActiveTab('episode');
      }
    } catch (err) {
      toast.error('Failed to run episode: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
      setLoadingStep('');
    }
  };

  const getArchetypeIcon = (archetype) => {
    const icons = {
      'Hero': <Shield className="w-4 h-4 text-blue-400" />,
      'Villain': <Flame className="w-4 h-4 text-red-400" />,
      'Underdog': <Heart className="w-4 h-4 text-pink-400" />,
      'Strategist': <Target className="w-4 h-4 text-purple-400" />,
      'Wildcard': <Zap className="w-4 h-4 text-yellow-400" />,
      'Romantic': <Heart className="w-4 h-4 text-rose-400" />
    };
    return icons[archetype] || <Star className="w-4 h-4 text-gray-400" />;
  };

  const getArchetypeColor = (archetype) => {
    const colors = {
      'Hero': 'bg-blue-500/20 text-blue-400 border-blue-500/30',
      'Villain': 'bg-red-500/20 text-red-400 border-red-500/30',
      'Underdog': 'bg-pink-500/20 text-pink-400 border-pink-500/30',
      'Strategist': 'bg-purple-500/20 text-purple-400 border-purple-500/30',
      'Wildcard': 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
      'Romantic': 'bg-rose-500/20 text-rose-400 border-rose-500/30'
    };
    return colors[archetype] || 'bg-gray-500/20 text-gray-400 border-gray-500/30';
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-red-950/30 to-slate-950">
      {/* Workflow Progress Bar */}
      {projectIdFromUrl && <WorkflowBar projectId={projectIdFromUrl} />}
      
      {/* Header */}
      <header className="border-b border-red-900/50 bg-slate-900/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={() => navigate('/creator')}>
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back
            </Button>
            <div className="flex items-center gap-2">
              <div className="p-2 bg-gradient-to-br from-red-500 to-orange-500 rounded-lg">
                <Tv className="w-6 h-6 text-white" />
              </div>
              <div>
                <span className="text-xl font-bold text-white">Reality Show Maker</span>
                <p className="text-xs text-red-400">AI-Powered Drama Simulation</p>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {projectIdFromUrl && <NextStepButton projectId={projectIdFromUrl} />}
            {currentEpisode > 0 && (
              <Badge className="bg-red-600/50 text-red-200 border-red-500">
                Episode {currentEpisode}
              </Badge>
            )}
            <Badge className="bg-orange-600/50 text-orange-200 border-orange-500">
              {contestants.length} Contestants
            </Badge>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Engine Status */}
        <div className="grid grid-cols-4 gap-4 mb-8">
          <Card className={`bg-slate-900/70 border-blue-500/30 ${contestants.length > 0 ? 'ring-2 ring-blue-500/50' : ''}`}>
            <CardContent className="p-4 flex items-center gap-3">
              <div className="p-2 rounded-lg bg-blue-500/20">
                <Users className="w-5 h-5 text-blue-400" />
              </div>
              <div>
                <p className="text-white font-semibold text-sm">Neighborly</p>
                <p className="text-gray-400 text-xs">Character Foundation</p>
              </div>
              {contestants.length > 0 && <Badge className="ml-auto bg-green-500/20 text-green-400">Active</Badge>}
            </CardContent>
          </Card>
          
          <Card className={`bg-slate-900/70 border-green-500/30 ${environment ? 'ring-2 ring-green-500/50' : ''}`}>
            <CardContent className="p-4 flex items-center gap-3">
              <div className="p-2 rounded-lg bg-green-500/20">
                <Home className="w-5 h-5 text-green-400" />
              </div>
              <div>
                <p className="text-white font-semibold text-sm">AgentSociety</p>
                <p className="text-gray-400 text-xs">Environment Rules</p>
              </div>
              {environment && <Badge className="ml-auto bg-green-500/20 text-green-400">Active</Badge>}
            </CardContent>
          </Card>
          
          <Card className={`bg-slate-900/70 border-red-500/30 ${currentEpisode > 0 ? 'ring-2 ring-red-500/50' : ''}`}>
            <CardContent className="p-4 flex items-center gap-3">
              <div className="p-2 rounded-lg bg-red-500/20">
                <Drama className="w-5 h-5 text-red-400" />
              </div>
              <div>
                <p className="text-white font-semibold text-sm">OASIS</p>
                <p className="text-gray-400 text-xs">Social Drama Engine</p>
              </div>
              {currentEpisode > 0 && <Badge className="ml-auto bg-green-500/20 text-green-400">Active</Badge>}
            </CardContent>
          </Card>
          
          <Card className={`bg-slate-900/70 border-purple-500/30 ${currentEpisode > 0 ? 'ring-2 ring-purple-500/50' : ''}`}>
            <CardContent className="p-4 flex items-center gap-3">
              <div className="p-2 rounded-lg bg-purple-500/20">
                <BarChart3 className="w-5 h-5 text-purple-400" />
              </div>
              <div>
                <p className="text-white font-semibold text-sm">GenSim</p>
                <p className="text-gray-400 text-xs">Elimination Logic</p>
              </div>
              {currentEpisode > 0 && <Badge className="ml-auto bg-green-500/20 text-green-400">Active</Badge>}
            </CardContent>
          </Card>
        </div>

        {/* Main Content */}
        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList className="bg-slate-900/80 border border-red-500/30 mb-6">
            <TabsTrigger value="setup" className="data-[state=active]:bg-red-600">
              <Sparkles className="w-4 h-4 mr-2" />
              Setup
            </TabsTrigger>
            <TabsTrigger value="cast" className="data-[state=active]:bg-red-600" disabled={!contestants.length}>
              <Users className="w-4 h-4 mr-2" />
              Cast
            </TabsTrigger>
            <TabsTrigger value="environment" className="data-[state=active]:bg-red-600" disabled={!environment}>
              <Home className="w-4 h-4 mr-2" />
              Environment
            </TabsTrigger>
            <TabsTrigger value="episode" className="data-[state=active]:bg-red-600" disabled={!currentEpisodeData}>
              <Play className="w-4 h-4 mr-2" />
              Episode
            </TabsTrigger>
            <TabsTrigger value="history" className="data-[state=active]:bg-red-600" disabled={!episodeHistory.length}>
              <BarChart3 className="w-4 h-4 mr-2" />
              History
            </TabsTrigger>
          </TabsList>

          {/* Setup Tab */}
          <TabsContent value="setup">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="bg-slate-900/70 border-slate-700">
                <CardHeader>
                  <CardTitle className="text-white flex items-center gap-2">
                    <Tv className="w-5 h-5 text-red-400" />
                    Show Configuration
                  </CardTitle>
                  <CardDescription>Define your reality show parameters</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <Label className="text-gray-300">Show Name</Label>
                    <Input
                      value={showName}
                      onChange={(e) => setShowName(e.target.value)}
                      placeholder="e.g., The Ultimate Challenge"
                      className="bg-slate-800 border-slate-600 text-white"
                    />
                  </div>
                  
                  <div>
                    <Label className="text-gray-300">Show Type</Label>
                    <Select value={showType} onValueChange={setShowType}>
                      <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="competition">Competition (Survivor-style)</SelectItem>
                        <SelectItem value="dating">Dating Show (Bachelor-style)</SelectItem>
                        <SelectItem value="survival">Survival Challenge</SelectItem>
                        <SelectItem value="social_experiment">Social Experiment (Big Brother-style)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  
                  <div>
                    <Label className="text-gray-300">Number of Contestants: {numContestants}</Label>
                    <Slider
                      value={[numContestants]}
                      onValueChange={(v) => setNumContestants(v[0])}
                      min={6}
                      max={20}
                      step={1}
                      className="mt-2"
                    />
                  </div>
                  
                  <div>
                    <Label className="text-gray-300">Environment</Label>
                    <Select value={environmentType} onValueChange={setEnvironmentType}>
                      <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="luxury_mansion">Luxury Mansion</SelectItem>
                        <SelectItem value="tropical_island">Tropical Island</SelectItem>
                        <SelectItem value="urban_loft">Urban Loft</SelectItem>
                        <SelectItem value="wilderness_camp">Wilderness Camp</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  
                  <div>
                    <Label className="text-gray-300">Drama Level</Label>
                    <Select value={dramaLevel} onValueChange={setDramaLevel}>
                      <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="low">Low (Documentary style)</SelectItem>
                        <SelectItem value="medium">Medium (Standard reality)</SelectItem>
                        <SelectItem value="high">High (Maximum drama)</SelectItem>
                        <SelectItem value="explosive">Explosive (Chaos mode)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  
                  <Button 
                    onClick={handleGenerateCast}
                    disabled={loading || !showName.trim()}
                    className="w-full bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-700 hover:to-orange-700"
                  >
                    {loading && loadingStep.includes('Casting') ? (
                      <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> {loadingStep}</>
                    ) : (
                      <><Users className="w-4 h-4 mr-2" /> Generate Cast (Neighborly)</>
                    )}
                  </Button>
                </CardContent>
              </Card>

              {/* Workflow Guide */}
              <Card className="bg-slate-900/70 border-slate-700">
                <CardHeader>
                  <CardTitle className="text-white">Workflow</CardTitle>
                  <CardDescription>Follow these steps to create your show</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    {[
                      { step: 1, name: 'Generate Cast', engine: 'Neighborly', desc: 'Create contestants with personalities', done: contestants.length > 0 },
                      { step: 2, name: 'Create Environment', engine: 'AgentSociety', desc: 'Build the setting and rules', done: !!environment },
                      { step: 3, name: 'Run Episodes', engine: 'OASIS + GenSim', desc: 'Generate drama and eliminations', done: currentEpisode > 0 },
                      { step: 4, name: 'Review & Continue', engine: 'Story', desc: 'Watch the drama unfold', done: false }
                    ].map((item) => (
                      <div key={item.step} className={`flex items-center gap-4 p-3 rounded-lg ${item.done ? 'bg-green-500/10 border border-green-500/30' : 'bg-slate-800/50'}`}>
                        <div className={`w-8 h-8 rounded-full flex items-center justify-center ${item.done ? 'bg-green-500' : 'bg-slate-700'}`}>
                          {item.done ? '✓' : item.step}
                        </div>
                        <div className="flex-1">
                          <p className="text-white font-medium">{item.name}</p>
                          <p className="text-gray-400 text-sm">{item.desc}</p>
                        </div>
                        <Badge variant="outline" className="text-xs">{item.engine}</Badge>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Cast Tab */}
          <TabsContent value="cast">
            <div className="space-y-6">
              <div className="flex justify-between items-center">
                <h2 className="text-2xl font-bold text-white">The Cast of {showName}</h2>
                <Button 
                  onClick={handleCreateEnvironment}
                  disabled={loading || !contestants.length}
                  className="bg-gradient-to-r from-green-600 to-teal-600"
                >
                  {loading && loadingStep.includes('Building') ? (
                    <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> {loadingStep}</>
                  ) : (
                    <><Home className="w-4 h-4 mr-2" /> Create Environment</>
                  )}
                </Button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {contestants.map((contestant, idx) => (
                  <Card 
                    key={contestant.id || idx} 
                    className="bg-slate-900/70 border-slate-700 hover:border-red-500/50 transition-all cursor-pointer"
                    onClick={() => setSelectedContestant(contestant)}
                  >
                    <CardContent className="p-4">
                      <div className="flex items-start justify-between mb-3">
                        <div>
                          <h3 className="text-white font-bold text-lg">{contestant.name}</h3>
                          <p className="text-gray-400 text-sm">{contestant.age}, {contestant.occupation}</p>
                        </div>
                        <Badge className={getArchetypeColor(contestant.archetype)}>
                          {getArchetypeIcon(contestant.archetype)}
                          <span className="ml-1">{contestant.archetype}</span>
                        </Badge>
                      </div>
                      
                      <div className="flex flex-wrap gap-1 mb-3">
                        {(contestant.personality_traits || []).slice(0, 3).map((trait, i) => (
                          <Badge key={i} variant="outline" className="text-xs text-gray-300">
                            {trait}
                          </Badge>
                        ))}
                      </div>
                      
                      <p className="text-gray-400 text-sm line-clamp-2 mb-3">
                        {contestant.backstory || contestant.strategy}
                      </p>
                      
                      {contestant.stats && (
                        <div className="grid grid-cols-3 gap-2 text-center">
                          <div className="bg-slate-800 rounded p-1">
                            <p className="text-xs text-gray-400">Influence</p>
                            <p className="text-white font-bold">{Math.round(contestant.stats.influence || 50)}</p>
                          </div>
                          <div className="bg-slate-800 rounded p-1">
                            <p className="text-xs text-gray-400">Likability</p>
                            <p className="text-white font-bold">{Math.round(contestant.stats.likability || 50)}</p>
                          </div>
                          <div className="bg-slate-800 rounded p-1">
                            <p className="text-xs text-gray-400">Threat</p>
                            <p className="text-white font-bold">{Math.round(contestant.stats.threat_level || 50)}</p>
                          </div>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>
          </TabsContent>

          {/* Environment Tab */}
          <TabsContent value="environment">
            {environment && (
              <div className="space-y-6">
                <div className="flex justify-between items-center">
                  <h2 className="text-2xl font-bold text-white">{environment.name || 'The House'}</h2>
                  <Button 
                    onClick={handleRunEpisode}
                    disabled={loading}
                    className="bg-gradient-to-r from-red-600 to-orange-600"
                  >
                    {loading ? (
                      <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> {loadingStep}</>
                    ) : (
                      <><Play className="w-4 h-4 mr-2" /> Run Episode {currentEpisode + 1}</>
                    )}
                  </Button>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* Locations */}
                  <Card className="bg-slate-900/70 border-slate-700">
                    <CardHeader>
                      <CardTitle className="text-white">Locations</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <div className="grid grid-cols-2 gap-3">
                        {(environment.locations || []).map((loc, idx) => (
                          <div key={idx} className="bg-slate-800 rounded-lg p-3">
                            <p className="text-white font-medium">{loc.name}</p>
                            <p className="text-gray-400 text-xs">
                              {loc.privacy} • Cap: {loc.capacity}
                            </p>
                          </div>
                        ))}
                      </div>
                    </CardContent>
                  </Card>

                  {/* Rules */}
                  <Card className="bg-slate-900/70 border-slate-700">
                    <CardHeader>
                      <CardTitle className="text-white">House Rules</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ul className="space-y-2">
                        {(environment.rules || []).map((rule, idx) => (
                          <li key={idx} className="flex items-center gap-2 text-gray-300">
                            <AlertTriangle className="w-4 h-4 text-yellow-400" />
                            {rule}
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  </Card>

                  {/* Schedule */}
                  <Card className="bg-slate-900/70 border-slate-700 lg:col-span-2">
                    <CardHeader>
                      <CardTitle className="text-white">Daily Schedule</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <div className="grid grid-cols-4 gap-3">
                        {Object.entries(environment.schedule || {}).map(([time, activity]) => (
                          <div key={time} className="bg-slate-800 rounded-lg p-3 text-center">
                            <p className="text-red-400 font-mono text-sm">{time}</p>
                            <p className="text-white text-sm">{activity}</p>
                          </div>
                        ))}
                      </div>
                    </CardContent>
                  </Card>
                </div>
              </div>
            )}
          </TabsContent>

          {/* Episode Tab */}
          <TabsContent value="episode">
            {currentEpisodeData && (
              <div className="space-y-6">
                <div className="flex justify-between items-center">
                  <div>
                    <h2 className="text-2xl font-bold text-white">
                      Episode {currentEpisode}: {currentEpisodeData.episode_content?.title || 'The Drama Unfolds'}
                    </h2>
                    <p className="text-gray-400">{showName}</p>
                  </div>
                  <Button 
                    onClick={handleRunEpisode}
                    disabled={loading || contestants.length <= 2}
                    className="bg-gradient-to-r from-red-600 to-orange-600"
                  >
                    {loading ? (
                      <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> {loadingStep}</>
                    ) : (
                      <><SkipForward className="w-4 h-4 mr-2" /> Next Episode</>
                    )}
                  </Button>
                </div>

                {/* Episode Content */}
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                  {/* Interactions */}
                  <Card className="bg-slate-900/70 border-slate-700 lg:col-span-2">
                    <CardHeader>
                      <CardTitle className="text-white flex items-center gap-2">
                        <Drama className="w-5 h-5 text-red-400" />
                        Key Moments
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ScrollArea className="h-[400px]">
                        <div className="space-y-4">
                          {(currentEpisodeData.interactions || []).map((interaction, idx) => (
                            <div key={idx} className="bg-slate-800 rounded-lg p-4">
                              <div className="flex items-center justify-between mb-2">
                                <Badge className={
                                  interaction.type === 'argument' ? 'bg-red-500/20 text-red-400' :
                                  interaction.type === 'alliance' ? 'bg-blue-500/20 text-blue-400' :
                                  interaction.type === 'romance' ? 'bg-pink-500/20 text-pink-400' :
                                  interaction.type === 'betrayal' ? 'bg-orange-500/20 text-orange-400' :
                                  'bg-gray-500/20 text-gray-400'
                                }>
                                  {interaction.type?.toUpperCase()}
                                </Badge>
                                <span className="text-gray-400 text-sm">{interaction.location}</span>
                              </div>
                              <p className="text-white mb-2">{interaction.summary}</p>
                              <div className="flex items-center gap-2">
                                <span className="text-gray-400 text-sm">Participants:</span>
                                {(interaction.participants || []).map((p, i) => (
                                  <Badge key={i} variant="outline" className="text-xs">{p}</Badge>
                                ))}
                              </div>
                              <div className="mt-2 flex items-center gap-1">
                                <span className="text-gray-400 text-sm">Drama:</span>
                                {[...Array(Math.round(interaction.drama_score || 5))].map((_, i) => (
                                  <Flame key={i} className="w-4 h-4 text-orange-400" />
                                ))}
                              </div>
                            </div>
                          ))}
                        </div>
                      </ScrollArea>
                    </CardContent>
                  </Card>

                  {/* Standings & Elimination */}
                  <div className="space-y-6">
                    {/* Elimination */}
                    {currentEpisodeData.eliminated && (
                      <Card className="bg-red-900/30 border-red-500/50">
                        <CardHeader>
                          <CardTitle className="text-red-400 flex items-center gap-2">
                            <AlertTriangle className="w-5 h-5" />
                            Eliminated
                          </CardTitle>
                        </CardHeader>
                        <CardContent>
                          <div className="text-center">
                            <p className="text-white text-xl font-bold">{currentEpisodeData.eliminated.name}</p>
                            <p className="text-gray-400">Score: {currentEpisodeData.eliminated.survival_score}</p>
                          </div>
                        </CardContent>
                      </Card>
                    )}

                    {/* Standings */}
                    <Card className="bg-slate-900/70 border-slate-700">
                      <CardHeader>
                        <CardTitle className="text-white flex items-center gap-2">
                          <Trophy className="w-5 h-5 text-yellow-400" />
                          Current Standings
                        </CardTitle>
                      </CardHeader>
                      <CardContent>
                        <div className="space-y-2">
                          {(currentEpisodeData.standings || []).slice(0, 8).map((standing, idx) => (
                            <div key={idx} className="flex items-center justify-between bg-slate-800 rounded p-2">
                              <div className="flex items-center gap-2">
                                <span className={`w-6 h-6 rounded-full flex items-center justify-center text-sm ${
                                  idx === 0 ? 'bg-yellow-500 text-black' :
                                  idx === 1 ? 'bg-gray-400 text-black' :
                                  idx === 2 ? 'bg-orange-600 text-white' :
                                  'bg-slate-700 text-white'
                                }`}>
                                  {standing.rank}
                                </span>
                                <span className="text-white">{standing.name}</span>
                              </div>
                              <span className="text-gray-400 text-sm">{standing.survival_score}</span>
                            </div>
                          ))}
                        </div>
                      </CardContent>
                    </Card>
                  </div>
                </div>

                {/* Episode Summary */}
                {currentEpisodeData.episode_content?.summary && (
                  <Card className="bg-slate-900/70 border-slate-700">
                    <CardHeader>
                      <CardTitle className="text-white">Episode Summary</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="text-gray-300 whitespace-pre-wrap">
                        {currentEpisodeData.episode_content.summary}
                      </p>
                    </CardContent>
                  </Card>
                )}

                {/* Next Episode Teaser */}
                {currentEpisodeData.episode_content?.next_episode_teaser && (
                  <Card className="bg-gradient-to-r from-red-900/50 to-orange-900/50 border-red-500/30">
                    <CardContent className="p-6 text-center">
                      <p className="text-red-400 uppercase text-sm tracking-wider mb-2">Next Time On {showName}</p>
                      <p className="text-white text-lg italic">
                        "{currentEpisodeData.episode_content.next_episode_teaser}"
                      </p>
                    </CardContent>
                  </Card>
                )}
              </div>
            )}
          </TabsContent>

          {/* History Tab */}
          <TabsContent value="history">
            <div className="space-y-4">
              <h2 className="text-2xl font-bold text-white">Episode History</h2>
              {episodeHistory.map((ep, idx) => (
                <Card key={idx} className="bg-slate-900/70 border-slate-700">
                  <CardContent className="p-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h3 className="text-white font-bold">Episode {ep.episode_number}</h3>
                        <p className="text-gray-400 text-sm">
                          {ep.interactions?.length || 0} interactions
                        </p>
                      </div>
                      {ep.eliminated && (
                        <Badge className="bg-red-500/20 text-red-400">
                          Eliminated: {ep.eliminated.name}
                        </Badge>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
};

export default RealityShowMaker;
