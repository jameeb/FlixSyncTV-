import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { 
  Wand2, FileText, BookOpen, MessageSquare, Users, TrendingUp,
  Home, Film, Loader2, Sparkles, Zap, Target, Eye, Heart, 
  Lightbulb, CheckCircle2, ArrowRight, Copy, Download, ArrowLeft,
  Drama, Clapperboard, PenTool, Brain
} from 'lucide-react';
import { toast } from 'sonner';

// S.A.C.A.R.R. Framework Stages
const SACARR_STAGES = [
  { id: 'stimulation', name: 'Stimulation', icon: Zap, color: 'text-yellow-400', bgColor: 'bg-yellow-500/20', description: 'Immediate hook that grabs attention', tips: 'Start with conflict, mystery, or striking visuals' },
  { id: 'anticipation', name: 'Anticipation', icon: Target, color: 'text-blue-400', bgColor: 'bg-blue-500/20', description: 'Build suspense and motivation', tips: 'Create questions, stakes, and forward momentum' },
  { id: 'captivation', name: 'Captivation', icon: Eye, color: 'text-purple-400', bgColor: 'bg-purple-500/20', description: 'Maintain narrative traction', tips: 'Develop characters, escalate tension, reveal layers' },
  { id: 'affection', name: 'Affection', icon: Heart, color: 'text-red-400', bgColor: 'bg-red-500/20', description: 'Create emotional bonds', tips: 'Show vulnerability, relatable struggles, empathy' },
  { id: 'revelation', name: 'Revelation', icon: Lightbulb, color: 'text-orange-400', bgColor: 'bg-orange-500/20', description: 'Deliver twists and evolution', tips: 'Surprise but satisfy, transform characters' },
  { id: 'retention', name: 'Retention', icon: CheckCircle2, color: 'text-green-400', bgColor: 'bg-green-500/20', description: 'Memorable, lasting impact', tips: 'Satisfying resolution, lingering emotions, call-back' }
];

const AIToolsPanel = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [activeTab, setActiveTab] = useState('script');
  
  // Script Generation State
  const [scriptConcept, setScriptConcept] = useState('');
  const [scriptGenre, setScriptGenre] = useState('drama');
  const [scriptFormat, setScriptFormat] = useState('short');
  const [scriptScenes, setScriptScenes] = useState(5);
  const [scriptCharacters, setScriptCharacters] = useState('');
  const [scriptTone, setScriptTone] = useState('dramatic');
  
  // Scene Breakdown State
  const [breakdownScript, setBreakdownScript] = useState('');
  const [breakdownDetail, setBreakdownDetail] = useState('detailed');
  
  // Dialogue State
  const [dialogueContext, setDialogueContext] = useState('');
  const [dialogueCharacters, setDialogueCharacters] = useState('');
  const [dialogueEmotion, setDialogueEmotion] = useState('neutral');
  const [dialogueSubtext, setDialogueSubtext] = useState('');
  
  // Character Development State
  const [charName, setCharName] = useState('');
  const [charRole, setCharRole] = useState('protagonist');
  const [charBackstory, setCharBackstory] = useState('');
  const [charTraits, setCharTraits] = useState('');
  const [charArc, setCharArc] = useState('transformation');
  
  // Plot Analysis State
  const [plotSummary, setPlotSummary] = useState('');
  const [plotGenre, setPlotGenre] = useState('drama');

  const handleScriptGeneration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    
    try {
      const charactersArray = scriptCharacters.split(',').map(c => c.trim()).filter(c => c);
      
      const res = await api.post('/sacarr/generate-script', {
        concept: scriptConcept,
        genre: scriptGenre,
        format: scriptFormat,
        num_scenes: parseInt(scriptScenes),
        characters: charactersArray.length > 0 ? charactersArray : null,
        tone: scriptTone,
        include_sacarr: true
      });
      
      setResult({ type: 'script', data: res.data });
      if (res.data.success) {
        toast.success('Script generated successfully!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate script: ' + (err.response?.data?.detail || err.message));
      setResult({ type: 'error', data: { error: err.message } });
    } finally {
      setLoading(false);
    }
  };

  const handleSceneBreakdown = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    
    try {
      const res = await api.post('/sacarr/scene-breakdown', {
        script_text: breakdownScript,
        detail_level: breakdownDetail
      });
      
      setResult({ type: 'breakdown', data: res.data });
      if (res.data.success) {
        toast.success('Scene breakdown complete!');
      }
    } catch (err) {
      toast.error('Failed to breakdown scenes: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
    }
  };

  const handleDialogueSuggestion = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    
    try {
      const charactersArray = dialogueCharacters.split(',').map(c => c.trim()).filter(c => c);
      
      const res = await api.post('/sacarr/dialogue-suggestions', {
        scene_context: dialogueContext,
        characters: charactersArray,
        emotion: dialogueEmotion,
        subtext: dialogueSubtext || null,
        num_suggestions: 3
      });
      
      setResult({ type: 'dialogue', data: res.data });
      if (res.data.success) {
        toast.success('Dialogue suggestions generated!');
      }
    } catch (err) {
      toast.error('Failed to generate dialogue: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
    }
  };

  const handleCharacterDevelopment = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    
    try {
      const traitsArray = charTraits.split(',').map(t => t.trim()).filter(t => t);
      
      const res = await api.post('/sacarr/character-development', {
        character_name: charName,
        role: charRole,
        backstory_prompt: charBackstory || null,
        traits: traitsArray.length > 0 ? traitsArray : null,
        arc_type: charArc
      });
      
      setResult({ type: 'character', data: res.data });
      if (res.data.success) {
        toast.success('Character profile generated!');
      }
    } catch (err) {
      toast.error('Failed to develop character: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
    }
  };

  const handlePlotAnalysis = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    
    try {
      const res = await api.post('/sacarr/plot-analysis', {
        plot_summary: plotSummary,
        genre: plotGenre,
        analyze_sacarr: true
      });
      
      setResult({ type: 'plot', data: res.data });
      if (res.data.success) {
        toast.success('Plot analysis complete!');
      }
    } catch (err) {
      toast.error('Failed to analyze plot: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    toast.success('Copied to clipboard!');
  };

  const renderResult = () => {
    if (!result) return null;
    
    const content = result.data?.script || result.data?.breakdown || result.data?.suggestions || 
                    result.data?.character_profile || result.data?.analysis;
    
    if (!content) {
      if (result.data?.error) {
        return (
          <Card className="bg-red-900/20 border-red-500/30">
            <CardContent className="pt-6">
              <p className="text-red-400">{result.data.error}</p>
            </CardContent>
          </Card>
        );
      }
      return null;
    }
    
    return (
      <Card className="bg-slate-900/70 border-purple-500/30">
        <CardHeader className="pb-2">
          <CardTitle className="text-white flex items-center justify-between">
            <span className="flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5 text-green-400" />
              Generated Content
            </span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => copyToClipboard(content)}>
                <Copy className="w-4 h-4 mr-1" />
                Copy
              </Button>
            </div>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="bg-slate-800/80 rounded-lg p-4 max-h-[500px] overflow-y-auto">
            <pre className="text-gray-200 whitespace-pre-wrap font-mono text-sm">
              {content}
            </pre>
          </div>
        </CardContent>
      </Card>
    );
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-purple-900/50 bg-slate-900/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={() => navigate('/creator')}>
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back
            </Button>
            <div className="flex items-center gap-2">
              <div className="p-2 bg-gradient-to-br from-purple-500 to-pink-500 rounded-lg">
                <Sparkles className="w-6 h-6 text-white" />
              </div>
              <div>
                <span className="text-xl font-bold text-white">AI Tool Panel</span>
                <p className="text-xs text-purple-400">Powered by S.A.C.A.R.R. Storytelling Framework</p>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Badge className="bg-purple-600/50 text-purple-200 border-purple-500">
              <Sparkles className="w-3 h-3 mr-1" />
              S.A.C.A.R.R.
            </Badge>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* S.A.C.A.R.R. Framework Overview */}
        <Card className="bg-gradient-to-r from-purple-900/40 to-blue-900/40 border-purple-500/30 mb-8">
          <CardHeader>
            <CardTitle className="text-white flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-purple-400" />
              S.A.C.A.R.R. Storytelling Framework
            </CardTitle>
            <CardDescription className="text-gray-300">
              6-stage framework for maximum audience engagement and narrative impact
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
              {SACARR_STAGES.map((stage, index) => {
                const Icon = stage.icon;
                return (
                  <div
                    key={stage.id}
                    className={`${stage.bgColor} rounded-lg p-3 border border-white/10 hover:border-white/20 transition-all hover:scale-105`}
                  >
                    <div className="flex items-center gap-2 mb-2">
                      <div className={`p-1.5 rounded-md bg-black/20`}>
                        <Icon className={`w-4 h-4 ${stage.color}`} />
                      </div>
                      <span className="text-xs font-bold text-white">{index + 1}. {stage.name}</span>
                    </div>
                    <p className="text-xs text-gray-300 leading-tight">{stage.description}</p>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        {/* AI Tools Tabs */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Input Panel */}
          <div>
            <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
              <TabsList className="bg-slate-900/80 border border-purple-500/30 mb-4 grid grid-cols-5 gap-1 p-1">
                <TabsTrigger value="script" className="data-[state=active]:bg-purple-600 text-xs">
                  <Clapperboard className="w-3 h-3 mr-1" />
                  Script
                </TabsTrigger>
                <TabsTrigger value="scene" className="data-[state=active]:bg-purple-600 text-xs">
                  <Film className="w-3 h-3 mr-1" />
                  Scene
                </TabsTrigger>
                <TabsTrigger value="dialogue" className="data-[state=active]:bg-purple-600 text-xs">
                  <MessageSquare className="w-3 h-3 mr-1" />
                  Dialogue
                </TabsTrigger>
                <TabsTrigger value="character" className="data-[state=active]:bg-purple-600 text-xs">
                  <Users className="w-3 h-3 mr-1" />
                  Character
                </TabsTrigger>
                <TabsTrigger value="plot" className="data-[state=active]:bg-purple-600 text-xs">
                  <Brain className="w-3 h-3 mr-1" />
                  Plot
                </TabsTrigger>
              </TabsList>

              {/* Script Generation */}
              <TabsContent value="script">
                <Card className="bg-slate-900/70 border-slate-700">
                  <CardHeader>
                    <CardTitle className="text-white flex items-center gap-2">
                      <Clapperboard className="w-5 h-5 text-purple-400" />
                      Script Generation
                    </CardTitle>
                    <CardDescription>Generate complete scripts with S.A.C.A.R.R. structure</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleScriptGeneration} className="space-y-4">
                      <div>
                        <Label className="text-gray-300">Story Concept</Label>
                        <Textarea
                          value={scriptConcept}
                          onChange={(e) => setScriptConcept(e.target.value)}
                          placeholder="Describe your story concept in detail..."
                          className="bg-slate-800 border-slate-600 text-white min-h-[100px]"
                          required
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <Label className="text-gray-300">Genre</Label>
                          <Select value={scriptGenre} onValueChange={setScriptGenre}>
                            <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="drama">Drama</SelectItem>
                              <SelectItem value="comedy">Comedy</SelectItem>
                              <SelectItem value="thriller">Thriller</SelectItem>
                              <SelectItem value="horror">Horror</SelectItem>
                              <SelectItem value="sci-fi">Sci-Fi</SelectItem>
                              <SelectItem value="romance">Romance</SelectItem>
                              <SelectItem value="action">Action</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                        <div>
                          <Label className="text-gray-300">Format</Label>
                          <Select value={scriptFormat} onValueChange={setScriptFormat}>
                            <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="micro_series">Micro Series (&lt;20 min)</SelectItem>
                              <SelectItem value="short">Short (20-30 min)</SelectItem>
                              <SelectItem value="feature">Feature (1+ hour)</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <Label className="text-gray-300">Number of Scenes</Label>
                          <Input
                            type="number"
                            value={scriptScenes}
                            onChange={(e) => setScriptScenes(e.target.value)}
                            className="bg-slate-800 border-slate-600 text-white"
                            min="1"
                            max="20"
                          />
                        </div>
                        <div>
                          <Label className="text-gray-300">Tone</Label>
                          <Select value={scriptTone} onValueChange={setScriptTone}>
                            <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="dramatic">Dramatic</SelectItem>
                              <SelectItem value="lighthearted">Lighthearted</SelectItem>
                              <SelectItem value="dark">Dark</SelectItem>
                              <SelectItem value="uplifting">Uplifting</SelectItem>
                              <SelectItem value="suspenseful">Suspenseful</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                      </div>
                      <div>
                        <Label className="text-gray-300">Characters (comma-separated)</Label>
                        <Input
                          value={scriptCharacters}
                          onChange={(e) => setScriptCharacters(e.target.value)}
                          placeholder="e.g., Alex, Jordan, Detective Mills"
                          className="bg-slate-800 border-slate-600 text-white"
                        />
                      </div>
                      <Button 
                        type="submit" 
                        className="w-full bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700"
                        disabled={loading}
                      >
                        {loading ? (
                          <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Generating Script...</>
                        ) : (
                          <><Sparkles className="w-4 h-4 mr-2" /> Generate Script</>
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              </TabsContent>

              {/* Scene Breakdown */}
              <TabsContent value="scene">
                <Card className="bg-slate-900/70 border-slate-700">
                  <CardHeader>
                    <CardTitle className="text-white flex items-center gap-2">
                      <Film className="w-5 h-5 text-blue-400" />
                      Scene Breakdown
                    </CardTitle>
                    <CardDescription>Analyze and breakdown your script scene-by-scene</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleSceneBreakdown} className="space-y-4">
                      <div>
                        <Label className="text-gray-300">Script Text</Label>
                        <Textarea
                          value={breakdownScript}
                          onChange={(e) => setBreakdownScript(e.target.value)}
                          placeholder="Paste your script here for scene-by-scene analysis..."
                          className="bg-slate-800 border-slate-600 text-white min-h-[200px]"
                          required
                        />
                      </div>
                      <div>
                        <Label className="text-gray-300">Detail Level</Label>
                        <Select value={breakdownDetail} onValueChange={setBreakdownDetail}>
                          <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="basic">Basic</SelectItem>
                            <SelectItem value="detailed">Detailed</SelectItem>
                            <SelectItem value="comprehensive">Comprehensive</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <Button 
                        type="submit" 
                        className="w-full bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-700 hover:to-cyan-700"
                        disabled={loading}
                      >
                        {loading ? (
                          <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Analyzing...</>
                        ) : (
                          <><Eye className="w-4 h-4 mr-2" /> Breakdown Scenes</>
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              </TabsContent>

              {/* Dialogue Suggestions */}
              <TabsContent value="dialogue">
                <Card className="bg-slate-900/70 border-slate-700">
                  <CardHeader>
                    <CardTitle className="text-white flex items-center gap-2">
                      <MessageSquare className="w-5 h-5 text-green-400" />
                      Dialogue Suggestions
                    </CardTitle>
                    <CardDescription>Generate authentic dialogue options for your scenes</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleDialogueSuggestion} className="space-y-4">
                      <div>
                        <Label className="text-gray-300">Scene Context</Label>
                        <Textarea
                          value={dialogueContext}
                          onChange={(e) => setDialogueContext(e.target.value)}
                          placeholder="Describe the scene situation, setting, and what needs to happen..."
                          className="bg-slate-800 border-slate-600 text-white min-h-[100px]"
                          required
                        />
                      </div>
                      <div>
                        <Label className="text-gray-300">Characters (comma-separated)</Label>
                        <Input
                          value={dialogueCharacters}
                          onChange={(e) => setDialogueCharacters(e.target.value)}
                          placeholder="e.g., Sarah, Michael"
                          className="bg-slate-800 border-slate-600 text-white"
                          required
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <Label className="text-gray-300">Emotion</Label>
                          <Select value={dialogueEmotion} onValueChange={setDialogueEmotion}>
                            <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="neutral">Neutral</SelectItem>
                              <SelectItem value="tense">Tense</SelectItem>
                              <SelectItem value="romantic">Romantic</SelectItem>
                              <SelectItem value="angry">Angry</SelectItem>
                              <SelectItem value="sad">Sad</SelectItem>
                              <SelectItem value="joyful">Joyful</SelectItem>
                              <SelectItem value="fearful">Fearful</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                        <div>
                          <Label className="text-gray-300">Subtext (optional)</Label>
                          <Input
                            value={dialogueSubtext}
                            onChange={(e) => setDialogueSubtext(e.target.value)}
                            placeholder="What's unsaid between the lines"
                            className="bg-slate-800 border-slate-600 text-white"
                          />
                        </div>
                      </div>
                      <Button 
                        type="submit" 
                        className="w-full bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700"
                        disabled={loading}
                      >
                        {loading ? (
                          <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Generating...</>
                        ) : (
                          <><MessageSquare className="w-4 h-4 mr-2" /> Generate Dialogue</>
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              </TabsContent>

              {/* Character Development */}
              <TabsContent value="character">
                <Card className="bg-slate-900/70 border-slate-700">
                  <CardHeader>
                    <CardTitle className="text-white flex items-center gap-2">
                      <Users className="w-5 h-5 text-orange-400" />
                      Character Development
                    </CardTitle>
                    <CardDescription>Create deep, multidimensional character profiles</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleCharacterDevelopment} className="space-y-4">
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <Label className="text-gray-300">Character Name</Label>
                          <Input
                            value={charName}
                            onChange={(e) => setCharName(e.target.value)}
                            placeholder="Enter character name"
                            className="bg-slate-800 border-slate-600 text-white"
                            required
                          />
                        </div>
                        <div>
                          <Label className="text-gray-300">Role</Label>
                          <Select value={charRole} onValueChange={setCharRole}>
                            <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="protagonist">Protagonist</SelectItem>
                              <SelectItem value="antagonist">Antagonist</SelectItem>
                              <SelectItem value="supporting">Supporting</SelectItem>
                              <SelectItem value="mentor">Mentor</SelectItem>
                              <SelectItem value="love_interest">Love Interest</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                      </div>
                      <div>
                        <Label className="text-gray-300">Arc Type</Label>
                        <Select value={charArc} onValueChange={setCharArc}>
                          <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="transformation">Transformation (change who they are)</SelectItem>
                            <SelectItem value="growth">Growth (become better version)</SelectItem>
                            <SelectItem value="fall">Fall (tragic decline)</SelectItem>
                            <SelectItem value="redemption">Redemption (overcome past)</SelectItem>
                            <SelectItem value="steadfast">Steadfast (change the world around them)</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div>
                        <Label className="text-gray-300">Key Traits (comma-separated)</Label>
                        <Input
                          value={charTraits}
                          onChange={(e) => setCharTraits(e.target.value)}
                          placeholder="e.g., stubborn, loyal, secretly insecure"
                          className="bg-slate-800 border-slate-600 text-white"
                        />
                      </div>
                      <div>
                        <Label className="text-gray-300">Backstory Direction (optional)</Label>
                        <Textarea
                          value={charBackstory}
                          onChange={(e) => setCharBackstory(e.target.value)}
                          placeholder="Any specific backstory elements you want included..."
                          className="bg-slate-800 border-slate-600 text-white min-h-[80px]"
                        />
                      </div>
                      <Button 
                        type="submit" 
                        className="w-full bg-gradient-to-r from-orange-600 to-red-600 hover:from-orange-700 hover:to-red-700"
                        disabled={loading}
                      >
                        {loading ? (
                          <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Developing...</>
                        ) : (
                          <><Users className="w-4 h-4 mr-2" /> Develop Character</>
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              </TabsContent>

              {/* Plot Analysis */}
              <TabsContent value="plot">
                <Card className="bg-slate-900/70 border-slate-700">
                  <CardHeader>
                    <CardTitle className="text-white flex items-center gap-2">
                      <Brain className="w-5 h-5 text-pink-400" />
                      Plot Analysis
                    </CardTitle>
                    <CardDescription>Analyze your plot structure and get S.A.C.A.R.R. scores</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handlePlotAnalysis} className="space-y-4">
                      <div>
                        <Label className="text-gray-300">Plot Summary</Label>
                        <Textarea
                          value={plotSummary}
                          onChange={(e) => setPlotSummary(e.target.value)}
                          placeholder="Describe your complete plot from beginning to end..."
                          className="bg-slate-800 border-slate-600 text-white min-h-[200px]"
                          required
                        />
                      </div>
                      <div>
                        <Label className="text-gray-300">Genre</Label>
                        <Select value={plotGenre} onValueChange={setPlotGenre}>
                          <SelectTrigger className="bg-slate-800 border-slate-600 text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="drama">Drama</SelectItem>
                            <SelectItem value="comedy">Comedy</SelectItem>
                            <SelectItem value="thriller">Thriller</SelectItem>
                            <SelectItem value="horror">Horror</SelectItem>
                            <SelectItem value="sci-fi">Sci-Fi</SelectItem>
                            <SelectItem value="romance">Romance</SelectItem>
                            <SelectItem value="action">Action</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <Button 
                        type="submit" 
                        className="w-full bg-gradient-to-r from-pink-600 to-purple-600 hover:from-pink-700 hover:to-purple-700"
                        disabled={loading}
                      >
                        {loading ? (
                          <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Analyzing...</>
                        ) : (
                          <><Brain className="w-4 h-4 mr-2" /> Analyze Plot</>
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              </TabsContent>
            </Tabs>
          </div>

          {/* Output Panel */}
          <div className="space-y-4">
            <Card className="bg-slate-900/70 border-slate-700">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  <Wand2 className="w-5 h-5 text-purple-400" />
                  Generated Output
                </CardTitle>
              </CardHeader>
              <CardContent>
                {loading ? (
                  <div className="flex flex-col items-center justify-center py-16">
                    <div className="relative">
                      <div className="w-16 h-16 border-4 border-purple-500/30 rounded-full animate-spin border-t-purple-500"></div>
                      <Sparkles className="w-6 h-6 text-purple-400 absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2" />
                    </div>
                    <p className="text-gray-400 mt-4">AI is crafting your content...</p>
                    <p className="text-xs text-gray-500 mt-2">Using S.A.C.A.R.R. framework</p>
                  </div>
                ) : result ? (
                  renderResult()
                ) : (
                  <div className="flex flex-col items-center justify-center py-16 text-center">
                    <div className="p-4 bg-purple-500/10 rounded-full mb-4">
                      <Sparkles className="w-12 h-12 text-purple-400" />
                    </div>
                    <h3 className="text-lg font-semibold text-white mb-2">Ready to Create</h3>
                    <p className="text-gray-400 max-w-sm">
                      Fill out the form on the left and generate AI-powered content using the S.A.C.A.R.R. storytelling framework.
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Quick Tips */}
            <Card className="bg-slate-900/50 border-slate-700">
              <CardHeader className="pb-2">
                <CardTitle className="text-white text-sm flex items-center gap-2">
                  <Lightbulb className="w-4 h-4 text-yellow-400" />
                  S.A.C.A.R.R. Tips
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {SACARR_STAGES.slice(0, 3).map((stage, index) => {
                  const Icon = stage.icon;
                  return (
                    <div key={stage.id} className="flex items-start gap-2">
                      <div className={`p-1 rounded ${stage.bgColor}`}>
                        <Icon className={`w-3 h-3 ${stage.color}`} />
                      </div>
                      <div className="flex-1">
                        <span className="text-xs font-semibold text-white">{stage.name}:</span>
                        <span className="text-xs text-gray-400 ml-1">{stage.tips}</span>
                      </div>
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          </div>
        </div>
      </main>
    </div>
  );
};

export default AIToolsPanel;
