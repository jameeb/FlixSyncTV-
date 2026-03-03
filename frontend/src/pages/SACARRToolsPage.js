import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../components/ui/card';
import { Badge } from '../components/ui/badge';
import { Textarea } from '../components/ui/textarea';
import { Input } from '../components/ui/input';
import { toast } from 'sonner';
import { 
  Zap, Target, Eye, Heart, Lightbulb, CheckCircle2, 
  ArrowRight, Sparkles, ArrowLeft, FileText, Users, 
  MessageSquare, TrendingUp, BarChart3, Wand2, 
  Copy, RefreshCw, ChevronDown, ChevronUp
} from 'lucide-react';

const SACARR_STAGES = [
  { id: 'stimulation', name: 'Stimulation', icon: Zap, color: 'text-yellow-400', bgColor: 'bg-yellow-500/20', borderColor: 'border-yellow-500/50', description: 'Immediate hook', tips: 'Start with conflict, mystery, or striking visuals' },
  { id: 'anticipation', name: 'Anticipation', icon: Target, color: 'text-blue-400', bgColor: 'bg-blue-500/20', borderColor: 'border-blue-500/50', description: 'Build suspense', tips: 'Create questions, stakes, and forward momentum' },
  { id: 'captivation', name: 'Captivation', icon: Eye, color: 'text-purple-400', bgColor: 'bg-purple-500/20', borderColor: 'border-purple-500/50', description: 'Maintain traction', tips: 'Develop characters, escalate tension' },
  { id: 'affection', name: 'Affection', icon: Heart, color: 'text-red-400', bgColor: 'bg-red-500/20', borderColor: 'border-red-500/50', description: 'Emotional bonds', tips: 'Show vulnerability, relatable struggles' },
  { id: 'revelation', name: 'Revelation', icon: Lightbulb, color: 'text-orange-400', bgColor: 'bg-orange-500/20', borderColor: 'border-orange-500/50', description: 'Twists & evolution', tips: 'Surprise but satisfy, transform characters' },
  { id: 'retention', name: 'Retention', icon: CheckCircle2, color: 'text-green-400', bgColor: 'bg-green-500/20', borderColor: 'border-green-500/50', description: 'Lasting impact', tips: 'Satisfying resolution, lingering emotions' }
];

const TOOLS = [
  { id: 'script', name: 'Script Generator', icon: FileText, description: 'Generate full scripts with S.A.C.A.R.R. structure' },
  { id: 'character', name: 'Character Builder', icon: Users, description: 'Create deep, multidimensional characters' },
  { id: 'dialogue', name: 'Dialogue Crafter', icon: MessageSquare, description: 'Generate authentic dialogue with subtext' },
  { id: 'plot', name: 'Plot Analyzer', icon: BarChart3, description: 'Analyze and improve story structure' },
  { id: 'optimize', name: 'Content Optimizer', icon: Wand2, description: 'Optimize any content for engagement' }
];

export default function SACARRToolsPage() {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [activeTool, setActiveTool] = useState('script');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [frameworkInfo, setFrameworkInfo] = useState(null);
  const [expandedTips, setExpandedTips] = useState(false);

  // Script Generator State
  const [scriptForm, setScriptForm] = useState({
    concept: '', genre: 'drama', format: 'short', num_scenes: 5, tone: 'dramatic', characters: ''
  });

  // Character Builder State
  const [characterForm, setCharacterForm] = useState({
    character_name: '', role: 'protagonist', arc_type: 'transformation', backstory_prompt: '', traits: ''
  });

  // Dialogue Crafter State
  const [dialogueForm, setDialogueForm] = useState({
    scene_context: '', characters: '', emotion: 'neutral', subtext: '', num_suggestions: 3
  });

  // Plot Analyzer State
  const [plotForm, setPlotForm] = useState({ plot_summary: '', genre: 'drama' });

  // Content Optimizer State
  const [optimizeForm, setOptimizeForm] = useState({ content: '', content_type: 'script' });

  useEffect(() => {
    fetchFrameworkInfo();
  }, []);

  const fetchFrameworkInfo = async () => {
    try {
      const res = await api.get('/sacarr/info');
      setFrameworkInfo(res.data);
    } catch (err) {
      console.error('Failed to fetch S.A.C.A.R.R. info:', err);
    }
  };

  const handleGenerateScript = async () => {
    if (!scriptForm.concept.trim()) {
      toast.error('Please enter a concept');
      return;
    }
    setLoading(true);
    setResult(null);
    try {
      const payload = {
        ...scriptForm,
        characters: scriptForm.characters ? scriptForm.characters.split(',').map(c => c.trim()) : null,
        include_sacarr: true
      };
      const res = await api.post('/sacarr/generate-script', payload);
      if (res.data.success) {
        setResult({ type: 'script', data: res.data });
        toast.success('Script generated successfully!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate script');
    } finally {
      setLoading(false);
    }
  };

  const handleBuildCharacter = async () => {
    if (!characterForm.character_name.trim()) {
      toast.error('Please enter a character name');
      return;
    }
    setLoading(true);
    setResult(null);
    try {
      const payload = {
        ...characterForm,
        traits: characterForm.traits ? characterForm.traits.split(',').map(t => t.trim()) : null
      };
      const res = await api.post('/sacarr/character-development', payload);
      if (res.data.success) {
        setResult({ type: 'character', data: res.data });
        toast.success('Character profile created!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to build character');
    } finally {
      setLoading(false);
    }
  };

  const handleCraftDialogue = async () => {
    if (!dialogueForm.scene_context.trim() || !dialogueForm.characters.trim()) {
      toast.error('Please enter scene context and characters');
      return;
    }
    setLoading(true);
    setResult(null);
    try {
      const payload = {
        ...dialogueForm,
        characters: dialogueForm.characters.split(',').map(c => c.trim())
      };
      const res = await api.post('/sacarr/dialogue-suggestions', payload);
      if (res.data.success) {
        setResult({ type: 'dialogue', data: res.data });
        toast.success('Dialogue suggestions ready!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate dialogue');
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyzePlot = async () => {
    if (!plotForm.plot_summary.trim()) {
      toast.error('Please enter a plot summary');
      return;
    }
    setLoading(true);
    setResult(null);
    try {
      const res = await api.post('/sacarr/plot-analysis', { ...plotForm, analyze_sacarr: true });
      if (res.data.success) {
        setResult({ type: 'plot', data: res.data });
        toast.success('Plot analysis complete!');
      } else {
        toast.error(res.data.error || 'Analysis failed');
      }
    } catch (err) {
      toast.error('Failed to analyze plot');
    } finally {
      setLoading(false);
    }
  };

  const handleOptimizeContent = async () => {
    if (!optimizeForm.content.trim()) {
      toast.error('Please enter content to optimize');
      return;
    }
    setLoading(true);
    setResult(null);
    try {
      const res = await api.post('/sacarr/optimize', optimizeForm);
      if (res.data.success) {
        setResult({ type: 'optimize', data: res.data });
        toast.success('Content optimized!');
      } else {
        toast.error(res.data.error || 'Optimization failed');
      }
    } catch (err) {
      toast.error('Failed to optimize content');
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    toast.success('Copied to clipboard');
  };

  const renderToolForm = () => {
    switch (activeTool) {
      case 'script':
        return (
          <div className="space-y-4">
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Story Concept *</label>
              <Textarea
                value={scriptForm.concept}
                onChange={(e) => setScriptForm({ ...scriptForm, concept: e.target.value })}
                placeholder="A young inventor discovers her late grandmother's time machine..."
                className="bg-gray-800 border-gray-700 text-white min-h-[100px]"
                data-testid="script-concept-input"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Genre</label>
                <select
                  value={scriptForm.genre}
                  onChange={(e) => setScriptForm({ ...scriptForm, genre: e.target.value })}
                  className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                  data-testid="script-genre-select"
                >
                  <option value="drama">Drama</option>
                  <option value="comedy">Comedy</option>
                  <option value="thriller">Thriller</option>
                  <option value="horror">Horror</option>
                  <option value="sci-fi">Sci-Fi</option>
                  <option value="romance">Romance</option>
                  <option value="action">Action</option>
                </select>
              </div>
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Format</label>
                <select
                  value={scriptForm.format}
                  onChange={(e) => setScriptForm({ ...scriptForm, format: e.target.value })}
                  className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                  data-testid="script-format-select"
                >
                  <option value="micro">Micro (1-2 min)</option>
                  <option value="short">Short (5-15 min)</option>
                  <option value="micro_series">Micro Series</option>
                  <option value="feature">Feature</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Number of Scenes</label>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={scriptForm.num_scenes}
                  onChange={(e) => setScriptForm({ ...scriptForm, num_scenes: parseInt(e.target.value) || 5 })}
                  className="bg-gray-800 border-gray-700 text-white"
                  data-testid="script-scenes-input"
                />
              </div>
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Tone</label>
                <select
                  value={scriptForm.tone}
                  onChange={(e) => setScriptForm({ ...scriptForm, tone: e.target.value })}
                  className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                  data-testid="script-tone-select"
                >
                  <option value="dramatic">Dramatic</option>
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                  <option value="comedic">Comedic</option>
                  <option value="suspenseful">Suspenseful</option>
                </select>
              </div>
            </div>
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Characters (comma-separated)</label>
              <Input
                value={scriptForm.characters}
                onChange={(e) => setScriptForm({ ...scriptForm, characters: e.target.value })}
                placeholder="Maya, Professor Chen, The Watcher"
                className="bg-gray-800 border-gray-700 text-white"
                data-testid="script-characters-input"
              />
            </div>
            <Button
              onClick={handleGenerateScript}
              disabled={loading}
              className="w-full bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
              data-testid="generate-script-btn"
            >
              {loading ? <><RefreshCw className="w-4 h-4 mr-2 animate-spin" /> Generating...</> : <><FileText className="w-4 h-4 mr-2" /> Generate Script</>}
            </Button>
          </div>
        );

      case 'character':
        return (
          <div className="space-y-4">
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Character Name *</label>
              <Input
                value={characterForm.character_name}
                onChange={(e) => setCharacterForm({ ...characterForm, character_name: e.target.value })}
                placeholder="Eleanor Vance"
                className="bg-gray-800 border-gray-700 text-white"
                data-testid="character-name-input"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Role</label>
                <select
                  value={characterForm.role}
                  onChange={(e) => setCharacterForm({ ...characterForm, role: e.target.value })}
                  className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                  data-testid="character-role-select"
                >
                  <option value="protagonist">Protagonist</option>
                  <option value="antagonist">Antagonist</option>
                  <option value="supporting">Supporting</option>
                  <option value="mentor">Mentor</option>
                  <option value="love_interest">Love Interest</option>
                </select>
              </div>
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Arc Type</label>
                <select
                  value={characterForm.arc_type}
                  onChange={(e) => setCharacterForm({ ...characterForm, arc_type: e.target.value })}
                  className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                  data-testid="character-arc-select"
                >
                  <option value="transformation">Transformation</option>
                  <option value="growth">Growth</option>
                  <option value="fall">Fall</option>
                  <option value="redemption">Redemption</option>
                  <option value="steadfast">Steadfast</option>
                </select>
              </div>
            </div>
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Key Traits (comma-separated)</label>
              <Input
                value={characterForm.traits}
                onChange={(e) => setCharacterForm({ ...characterForm, traits: e.target.value })}
                placeholder="Determined, secretive, brilliant, emotionally guarded"
                className="bg-gray-800 border-gray-700 text-white"
                data-testid="character-traits-input"
              />
            </div>
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Backstory Direction</label>
              <Textarea
                value={characterForm.backstory_prompt}
                onChange={(e) => setCharacterForm({ ...characterForm, backstory_prompt: e.target.value })}
                placeholder="Lost her parents young, raised by an eccentric aunt..."
                className="bg-gray-800 border-gray-700 text-white min-h-[80px]"
                data-testid="character-backstory-input"
              />
            </div>
            <Button
              onClick={handleBuildCharacter}
              disabled={loading}
              className="w-full bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-700 hover:to-orange-700"
              data-testid="build-character-btn"
            >
              {loading ? <><RefreshCw className="w-4 h-4 mr-2 animate-spin" /> Building...</> : <><Users className="w-4 h-4 mr-2" /> Build Character</>}
            </Button>
          </div>
        );

      case 'dialogue':
        return (
          <div className="space-y-4">
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Scene Context *</label>
              <Textarea
                value={dialogueForm.scene_context}
                onChange={(e) => setDialogueForm({ ...dialogueForm, scene_context: e.target.value })}
                placeholder="Two old friends meet at a funeral, haven't spoken in 10 years since a betrayal..."
                className="bg-gray-800 border-gray-700 text-white min-h-[80px]"
                data-testid="dialogue-context-input"
              />
            </div>
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Characters (comma-separated) *</label>
              <Input
                value={dialogueForm.characters}
                onChange={(e) => setDialogueForm({ ...dialogueForm, characters: e.target.value })}
                placeholder="Sarah, Michael"
                className="bg-gray-800 border-gray-700 text-white"
                data-testid="dialogue-characters-input"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Emotion</label>
                <select
                  value={dialogueForm.emotion}
                  onChange={(e) => setDialogueForm({ ...dialogueForm, emotion: e.target.value })}
                  className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                  data-testid="dialogue-emotion-select"
                >
                  <option value="neutral">Neutral</option>
                  <option value="tense">Tense</option>
                  <option value="angry">Angry</option>
                  <option value="sad">Sad</option>
                  <option value="romantic">Romantic</option>
                  <option value="comedic">Comedic</option>
                  <option value="fearful">Fearful</option>
                </select>
              </div>
              <div>
                <label className="text-sm text-gray-400 mb-1 block">Suggestions</label>
                <Input
                  type="number"
                  min={1}
                  max={5}
                  value={dialogueForm.num_suggestions}
                  onChange={(e) => setDialogueForm({ ...dialogueForm, num_suggestions: parseInt(e.target.value) || 3 })}
                  className="bg-gray-800 border-gray-700 text-white"
                  data-testid="dialogue-suggestions-input"
                />
              </div>
            </div>
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Subtext (what's unspoken)</label>
              <Input
                value={dialogueForm.subtext}
                onChange={(e) => setDialogueForm({ ...dialogueForm, subtext: e.target.value })}
                placeholder="Sarah still loves Michael but won't admit it"
                className="bg-gray-800 border-gray-700 text-white"
                data-testid="dialogue-subtext-input"
              />
            </div>
            <Button
              onClick={handleCraftDialogue}
              disabled={loading}
              className="w-full bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-700 hover:to-cyan-700"
              data-testid="craft-dialogue-btn"
            >
              {loading ? <><RefreshCw className="w-4 h-4 mr-2 animate-spin" /> Crafting...</> : <><MessageSquare className="w-4 h-4 mr-2" /> Craft Dialogue</>}
            </Button>
          </div>
        );

      case 'plot':
        return (
          <div className="space-y-4">
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Plot Summary *</label>
              <Textarea
                value={plotForm.plot_summary}
                onChange={(e) => setPlotForm({ ...plotForm, plot_summary: e.target.value })}
                placeholder="A detective investigating a series of murders discovers the killer is someone from her past. As she gets closer to the truth, she must confront her own dark history..."
                className="bg-gray-800 border-gray-700 text-white min-h-[150px]"
                data-testid="plot-summary-input"
              />
            </div>
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Genre</label>
              <select
                value={plotForm.genre}
                onChange={(e) => setPlotForm({ ...plotForm, genre: e.target.value })}
                className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                data-testid="plot-genre-select"
              >
                <option value="drama">Drama</option>
                <option value="thriller">Thriller</option>
                <option value="horror">Horror</option>
                <option value="comedy">Comedy</option>
                <option value="romance">Romance</option>
                <option value="sci-fi">Sci-Fi</option>
                <option value="fantasy">Fantasy</option>
              </select>
            </div>
            <Button
              onClick={handleAnalyzePlot}
              disabled={loading}
              className="w-full bg-gradient-to-r from-green-600 to-teal-600 hover:from-green-700 hover:to-teal-700"
              data-testid="analyze-plot-btn"
            >
              {loading ? <><RefreshCw className="w-4 h-4 mr-2 animate-spin" /> Analyzing...</> : <><BarChart3 className="w-4 h-4 mr-2" /> Analyze Plot</>}
            </Button>
          </div>
        );

      case 'optimize':
        return (
          <div className="space-y-4">
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Content to Optimize *</label>
              <Textarea
                value={optimizeForm.content}
                onChange={(e) => setOptimizeForm({ ...optimizeForm, content: e.target.value })}
                placeholder="Paste your script, story, or scene here to optimize for S.A.C.A.R.R. engagement..."
                className="bg-gray-800 border-gray-700 text-white min-h-[200px]"
                data-testid="optimize-content-input"
              />
            </div>
            <div>
              <label className="text-sm text-gray-400 mb-1 block">Content Type</label>
              <select
                value={optimizeForm.content_type}
                onChange={(e) => setOptimizeForm({ ...optimizeForm, content_type: e.target.value })}
                className="w-full bg-gray-800 border border-gray-700 rounded-md px-3 py-2 text-white"
                data-testid="optimize-type-select"
              >
                <option value="script">Script</option>
                <option value="story">Story</option>
                <option value="scene">Scene</option>
                <option value="pitch">Pitch</option>
                <option value="synopsis">Synopsis</option>
              </select>
            </div>
            <Button
              onClick={handleOptimizeContent}
              disabled={loading}
              className="w-full bg-gradient-to-r from-yellow-600 to-orange-600 hover:from-yellow-700 hover:to-orange-700"
              data-testid="optimize-content-btn"
            >
              {loading ? <><RefreshCw className="w-4 h-4 mr-2 animate-spin" /> Optimizing...</> : <><Wand2 className="w-4 h-4 mr-2" /> Optimize Content</>}
            </Button>
          </div>
        );

      default:
        return null;
    }
  };

  const renderResult = () => {
    if (!result) return null;

    const getResultText = () => {
      switch (result.type) {
        case 'script': return result.data.script;
        case 'character': return result.data.character_profile;
        case 'dialogue': return result.data.suggestions;
        case 'plot': return result.data.analysis;
        case 'optimize': return result.data.optimization;
        default: return '';
      }
    };

    const text = getResultText();

    return (
      <Card className="bg-gray-800/50 border-green-500/30" data-testid="result-card">
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between">
            <CardTitle className="text-white text-lg flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5 text-green-400" />
              Result
            </CardTitle>
            <Button
              variant="outline"
              size="sm"
              onClick={() => copyToClipboard(text)}
              className="border-gray-600 hover:bg-gray-700"
              data-testid="copy-result-btn"
            >
              <Copy className="w-4 h-4 mr-1" /> Copy
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="bg-gray-900 rounded-lg p-4 max-h-[500px] overflow-y-auto">
            <pre className="text-gray-300 whitespace-pre-wrap text-sm font-mono">{text}</pre>
          </div>
        </CardContent>
      </Card>
    );
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-gray-900 via-gray-900 to-black" data-testid="sacarr-tools-page">
      {/* Header */}
      <div className="border-b border-gray-800 bg-gray-900/80 backdrop-blur-sm sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Button
                variant="ghost"
                onClick={() => navigate('/creator')}
                className="text-gray-400 hover:text-white"
                data-testid="back-btn"
              >
                <ArrowLeft className="w-5 h-5" />
              </Button>
              <div>
                <h1 className="text-2xl font-bold text-white flex items-center gap-2">
                  <Sparkles className="w-6 h-6 text-purple-400" />
                  S.A.C.A.R.R. AI Tools
                </h1>
                <p className="text-sm text-gray-400">6-Stage Storytelling Framework</p>
              </div>
            </div>
            <Badge className="bg-purple-600/20 text-purple-400 border-purple-500/50" data-testid="ai-powered-badge">
              AI-Powered
            </Badge>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 py-6">
        {/* Framework Overview */}
        <Card className="bg-gradient-to-r from-purple-900/30 via-blue-900/30 to-purple-900/30 border-purple-500/30 mb-6" data-testid="framework-overview">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <CardTitle className="text-white">The S.A.C.A.R.R. Framework</CardTitle>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setExpandedTips(!expandedTips)}
                className="text-gray-400"
                data-testid="toggle-tips-btn"
              >
                {expandedTips ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </Button>
            </div>
            <CardDescription className="text-gray-400">
              Maximize audience engagement with this proven 6-stage storytelling structure
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
              {SACARR_STAGES.map((stage, index) => {
                const Icon = stage.icon;
                return (
                  <div
                    key={stage.id}
                    className={`${stage.bgColor} ${stage.borderColor} border rounded-lg p-3 transition-all hover:scale-105`}
                    data-testid={`stage-${stage.id}`}
                  >
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-xs font-bold text-gray-500">{index + 1}</span>
                      <Icon className={`w-4 h-4 ${stage.color}`} />
                    </div>
                    <h3 className="text-sm font-semibold text-white">{stage.name}</h3>
                    <p className="text-xs text-gray-400">{stage.description}</p>
                    {expandedTips && (
                      <p className="text-xs text-gray-500 mt-2 italic">{stage.tips}</p>
                    )}
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <div className="grid lg:grid-cols-3 gap-6">
          {/* Tools Selector */}
          <div className="lg:col-span-1">
            <Card className="bg-gray-800/50 border-gray-700 sticky top-24" data-testid="tools-selector">
              <CardHeader>
                <CardTitle className="text-white text-lg">AI Tools</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {TOOLS.map((tool) => {
                  const Icon = tool.icon;
                  const isActive = activeTool === tool.id;
                  return (
                    <button
                      key={tool.id}
                      onClick={() => { setActiveTool(tool.id); setResult(null); }}
                      className={`w-full text-left p-3 rounded-lg transition-all flex items-start gap-3 ${
                        isActive 
                          ? 'bg-purple-600/30 border border-purple-500/50 text-white' 
                          : 'bg-gray-700/30 border border-gray-700 text-gray-400 hover:bg-gray-700/50 hover:text-white'
                      }`}
                      data-testid={`tool-btn-${tool.id}`}
                    >
                      <Icon className={`w-5 h-5 mt-0.5 ${isActive ? 'text-purple-400' : 'text-gray-500'}`} />
                      <div>
                        <h3 className="font-medium">{tool.name}</h3>
                        <p className="text-xs text-gray-500">{tool.description}</p>
                      </div>
                    </button>
                  );
                })}
              </CardContent>
            </Card>
          </div>

          {/* Tool Form & Results */}
          <div className="lg:col-span-2 space-y-6">
            <Card className="bg-gray-800/50 border-gray-700" data-testid="tool-form-card">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  {TOOLS.find(t => t.id === activeTool)?.icon && 
                    React.createElement(TOOLS.find(t => t.id === activeTool).icon, { className: 'w-5 h-5 text-purple-400' })}
                  {TOOLS.find(t => t.id === activeTool)?.name}
                </CardTitle>
              </CardHeader>
              <CardContent>
                {renderToolForm()}
              </CardContent>
            </Card>

            {renderResult()}
          </div>
        </div>
      </div>
    </div>
  );
}
