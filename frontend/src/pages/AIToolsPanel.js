import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { 
  Wand2, FileText, BookOpen, MessageSquare, Image, Video, 
  Home, Film, Loader2, CheckCircle, AlertCircle, Sparkles,
  Settings, RefreshCw
} from 'lucide-react';
import { toast } from 'sonner';

const AIToolsPanel = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  
  const [agentStatus, setAgentStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [generationResult, setGenerationResult] = useState(null);
  
  // Text Generation State
  const [textPrompt, setTextPrompt] = useState('');
  const [textLength, setTextLength] = useState(1024);
  const [textTemp, setTextTemp] = useState(0.7);
  
  // Script Generation State
  const [scriptConcept, setScriptConcept] = useState('');
  const [scriptGenre, setScriptGenre] = useState('drama');
  const [scriptLength, setScriptLength] = useState('short');
  
  // Story Generation State
  const [storyPrompt, setStoryPrompt] = useState('');
  const [storyStyle, setStoryStyle] = useState('cinematic');
  const [storyLength, setStoryLength] = useState(1000);
  
  // Dialogue Generation State
  const [sceneDescription, setSceneDescription] = useState('');
  const [characters, setCharacters] = useState('');
  const [dialogueTone, setDialogueTone] = useState('natural');
  
  // Image Generation State
  const [imagePrompt, setImagePrompt] = useState('');
  const [imageNegativePrompt, setImageNegativePrompt] = useState('');
  const [imageWidth, setImageWidth] = useState(512);
  const [imageHeight, setImageHeight] = useState(512);
  const [imageSteps, setImageSteps] = useState(20);
  const [imageGuidance, setImageGuidance] = useState(7.5);
  
  // Character Design State
  const [characterDescription, setCharacterDescription] = useState('');
  const [characterStyle, setCharacterStyle] = useState('anime');
  
  // Video Generation State
  const [videoPrompt, setVideoPrompt] = useState('');
  const [videoDuration, setVideoDuration] = useState(3);
  const [videoFps, setVideoFps] = useState(8);

  useEffect(() => {
    checkAgentStatus();
  }, []);

  const checkAgentStatus = async () => {
    try {
      const res = await api.get('/minimax/status');
      setAgentStatus(res.data);
    } catch (err) {
      console.error('Failed to get agent status:', err);
      setAgentStatus({ 
        model_loaded: false, 
        error: 'MiniMax Agent not initialized. GPU may be required.'
      });
    }
  };

  const handleTextGeneration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setGenerationResult(null);
    
    try {
      const res = await api.post('/minimax/generate', {
        prompt: textPrompt,
        max_length: parseInt(textLength),
        temperature: parseFloat(textTemp),
        top_p: 0.9
      });
      
      setGenerationResult(res.data);
      if (res.data.success) {
        toast.success('Text generated successfully!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate text: ' + (err.response?.data?.detail || err.message));
      setGenerationResult({ success: false, error: err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleScriptGeneration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setGenerationResult(null);
    
    try {
      const res = await api.post('/minimax/script', {
        concept: scriptConcept,
        genre: scriptGenre,
        length: scriptLength
      });
      
      setGenerationResult(res.data);
      if (res.data.success) {
        toast.success('Script generated successfully!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate script: ' + (err.response?.data?.detail || err.message));
      setGenerationResult({ success: false, error: err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleStoryGeneration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setGenerationResult(null);
    
    try {
      const res = await api.post('/minimax/story', {
        prompt: storyPrompt,
        style: storyStyle,
        length: parseInt(storyLength)
      });
      
      setGenerationResult(res.data);
      if (res.data.success) {
        toast.success('Story generated successfully!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate story: ' + (err.response?.data?.detail || err.message));
      setGenerationResult({ success: false, error: err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleDialogueGeneration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setGenerationResult(null);
    
    try {
      const characterList = characters.split(',').map(c => c.trim()).filter(c => c);
      
      const res = await api.post('/minimax/dialogue', {
        scene_description: sceneDescription,
        characters: characterList,
        tone: dialogueTone
      });
      
      setGenerationResult(res.data);
      if (res.data.success) {
        toast.success('Dialogue generated successfully!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate dialogue: ' + (err.response?.data?.detail || err.message));
      setGenerationResult({ success: false, error: err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleImageGeneration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setGenerationResult(null);
    
    try {
      const res = await api.post('/minimax/image', {
        prompt: imagePrompt,
        negative_prompt: imageNegativePrompt,
        width: parseInt(imageWidth),
        height: parseInt(imageHeight),
        steps: parseInt(imageSteps),
        guidance_scale: parseFloat(imageGuidance)
      });
      
      setGenerationResult(res.data);
      if (res.data.success) {
        toast.success('Image generated successfully!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate image: ' + (err.response?.data?.detail || err.message));
      setGenerationResult({ success: false, error: err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleCharacterDesign = async (e) => {
    e.preventDefault();
    setLoading(true);
    setGenerationResult(null);
    
    try {
      const res = await api.post('/minimax/character', {
        description: characterDescription,
        style: characterStyle
      });
      
      setGenerationResult(res.data);
      if (res.data.success) {
        toast.success('Character design generated!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to design character: ' + (err.response?.data?.detail || err.message));
      setGenerationResult({ success: false, error: err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleVideoGeneration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setGenerationResult(null);
    
    try {
      const res = await api.post('/minimax/video', {
        prompt: videoPrompt,
        duration: parseInt(videoDuration),
        fps: parseInt(videoFps)
      });
      
      setGenerationResult(res.data);
      if (res.data.success) {
        toast.success('Video generation started!');
      } else {
        toast.error(res.data.error || 'Generation failed');
      }
    } catch (err) {
      toast.error('Failed to generate video: ' + (err.response?.data?.detail || err.message));
      setGenerationResult({ success: false, error: err.message });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <Wand2 className="w-7 h-7 text-purple-400" />
            <span className="text-2xl font-bold text-white">AI Tools Panel</span>
          </div>
          <div className="flex items-center gap-4">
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
        {/* Agent Status Card */}
        <Card className="bg-slate-900/50 border-slate-800 mb-8">
          <CardHeader>
            <CardTitle className="text-white flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-purple-400" />
              MiniMax Agent M2 Status
              <Button 
                variant="ghost" 
                size="sm"
                onClick={checkAgentStatus}
                className="ml-auto"
              >
                <RefreshCw className="w-4 h-4" />
              </Button>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {agentStatus ? (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className={`p-4 rounded-lg ${agentStatus.model_loaded ? 'bg-green-900/20 border border-green-800' : 'bg-red-900/20 border border-red-800'}`}>
                  <p className="text-sm text-gray-400 mb-1">Model Status</p>
                  <p className={`text-lg font-bold ${agentStatus.model_loaded ? 'text-green-400' : 'text-red-400'}`}>
                    {agentStatus.model_loaded ? 'Loaded' : 'Not Loaded'}
                  </p>
                </div>
                <div className="bg-slate-800/50 p-4 rounded-lg">
                  <p className="text-sm text-gray-400 mb-1">Device</p>
                  <p className="text-lg font-bold text-white">{agentStatus.device || 'Unknown'}</p>
                </div>
                <div className="bg-slate-800/50 p-4 rounded-lg">
                  <p className="text-sm text-gray-400 mb-1">CUDA Available</p>
                  <p className="text-lg font-bold text-white">
                    {agentStatus.cuda_available ? 'Yes' : 'No (CPU)'}
                  </p>
                </div>
                <div className="bg-slate-800/50 p-4 rounded-lg">
                  <p className="text-sm text-gray-400 mb-1">Model</p>
                  <p className="text-xs font-medium text-white truncate">
                    {agentStatus.model ? agentStatus.model.split('/').pop() : 'N/A'}
                  </p>
                </div>
              </div>
            ) : (
              <div className="text-center py-4">
                <Loader2 className="w-8 h-8 text-purple-400 animate-spin mx-auto mb-2" />
                <p className="text-gray-400">Checking agent status...</p>
              </div>
            )}
            {agentStatus && !agentStatus.model_loaded && (
              <div className="mt-4 p-4 bg-yellow-900/20 border border-yellow-800 rounded-lg">
                <p className="text-yellow-400 text-sm">
                  ⚠️ MiniMax Agent requires GPU for optimal performance. 
                  The model will auto-download on first use (~3-5GB).
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* AI Tools Tabs */}
        <Tabs defaultValue="text" className="w-full">
          <TabsList className="bg-slate-900/50 border border-slate-800 mb-6 grid grid-cols-2 md:grid-cols-6 gap-2">
            <TabsTrigger value="text" className="data-[state=active]:bg-purple-600">
              <FileText className="w-4 h-4 mr-2" />
              Text
            </TabsTrigger>
            <TabsTrigger value="script" className="data-[state=active]:bg-purple-600">
              <BookOpen className="w-4 h-4 mr-2" />
              Script
            </TabsTrigger>
            <TabsTrigger value="story" className="data-[state=active]:bg-purple-600">
              <Sparkles className="w-4 h-4 mr-2" />
              Story
            </TabsTrigger>
            <TabsTrigger value="dialogue" className="data-[state=active]:bg-purple-600">
              <MessageSquare className="w-4 h-4 mr-2" />
              Dialogue
            </TabsTrigger>
            <TabsTrigger value="image" className="data-[state=active]:bg-purple-600">
              <Image className="w-4 h-4 mr-2" />
              Image
            </TabsTrigger>
            <TabsTrigger value="video" className="data-[state=active]:bg-purple-600">
              <Video className="w-4 h-4 mr-2" />
              Video
            </TabsTrigger>
          </TabsList>

          {/* Text Generation Tab */}
          <TabsContent value="text">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Text Generation</CardTitle>
                  <CardDescription className="text-gray-400">
                    Generate creative content with uncensored AI
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleTextGeneration} className="space-y-4">
                    <div>
                      <Label className="text-gray-300">Prompt</Label>
                      <Textarea
                        value={textPrompt}
                        onChange={(e) => setTextPrompt(e.target.value)}
                        placeholder="Enter your prompt here..."
                        className="bg-slate-800 border-slate-700 text-white min-h-[150px]"
                        required
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <Label className="text-gray-300">Max Length</Label>
                        <Input
                          type="number"
                          value={textLength}
                          onChange={(e) => setTextLength(e.target.value)}
                          className="bg-slate-800 border-slate-700 text-white"
                          min="100"
                          max="4096"
                        />
                      </div>
                      <div>
                        <Label className="text-gray-300">Temperature</Label>
                        <Input
                          type="number"
                          step="0.1"
                          value={textTemp}
                          onChange={(e) => setTextTemp(e.target.value)}
                          className="bg-slate-800 border-slate-700 text-white"
                          min="0.1"
                          max="2.0"
                        />
                      </div>
                    </div>
                    <Button 
                      type="submit" 
                      className="w-full bg-gradient-to-r from-purple-600 to-blue-600"
                      disabled={loading || !agentStatus?.model_loaded}
                    >
                      {loading ? (
                        <>
                          <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                          Generating...
                        </>
                      ) : (
                        <>
                          <Wand2 className="w-4 h-4 mr-2" />
                          Generate Text
                        </>
                      )}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Results Panel */}
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Generated Output</CardTitle>
                </CardHeader>
                <CardContent>
                  {generationResult ? (
                    generationResult.success ? (
                      <div className="space-y-4">
                        <div className="p-4 bg-slate-800 rounded-lg">
                          <p className="text-white whitespace-pre-wrap">
                            {generationResult.generated_text}
                          </p>
                        </div>
                        {generationResult.moderation && !generationResult.moderation.flags.safe && (
                          <div className="p-3 bg-yellow-900/20 border border-yellow-800 rounded-lg">
                            <p className="text-yellow-400 text-sm">
                              ⚠️ Content flagged for review (logged only, not filtered)
                            </p>
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="p-4 bg-red-900/20 border border-red-800 rounded-lg">
                        <p className="text-red-400">Error: {generationResult.error}</p>
                      </div>
                    )
                  ) : (
                    <div className="text-center py-12 text-gray-500">
                      <Wand2 className="w-12 h-12 mx-auto mb-3 text-gray-600" />
                      <p>Your generated content will appear here</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Script Writer Tab */}
          <TabsContent value="script">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Script Writer</CardTitle>
                  <CardDescription className="text-gray-400">
                    Generate scripts based on your concept
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleScriptGeneration} className="space-y-4">
                    <div>
                      <Label className="text-gray-300">Concept</Label>
                      <Textarea
                        value={scriptConcept}
                        onChange={(e) => setScriptConcept(e.target.value)}
                        placeholder="Describe your script concept..."
                        className="bg-slate-800 border-slate-700 text-white min-h-[150px]"
                        required
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <Label className="text-gray-300">Genre</Label>
                        <Select value={scriptGenre} onValueChange={setScriptGenre}>
                          <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="drama">Drama</SelectItem>
                            <SelectItem value="comedy">Comedy</SelectItem>
                            <SelectItem value="action">Action</SelectItem>
                            <SelectItem value="thriller">Thriller</SelectItem>
                            <SelectItem value="horror">Horror</SelectItem>
                            <SelectItem value="sci-fi">Sci-Fi</SelectItem>
                            <SelectItem value="romance">Romance</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div>
                        <Label className="text-gray-300">Length</Label>
                        <Select value={scriptLength} onValueChange={setScriptLength}>
                          <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="short">Short (5-10 min)</SelectItem>
                            <SelectItem value="medium">Medium (20-30 min)</SelectItem>
                            <SelectItem value="long">Long (Feature)</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>
                    <Button 
                      type="submit" 
                      className="w-full bg-gradient-to-r from-purple-600 to-blue-600"
                      disabled={loading || !agentStatus?.model_loaded}
                    >
                      {loading ? (
                        <>
                          <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                          Writing Script...
                        </>
                      ) : (
                        <>
                          <BookOpen className="w-4 h-4 mr-2" />
                          Generate Script
                        </>
                      )}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Results Panel */}
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Generated Script</CardTitle>
                </CardHeader>
                <CardContent>
                  {generationResult ? (
                    generationResult.success ? (
                      <div className="p-4 bg-slate-800 rounded-lg">
                        <p className="text-white whitespace-pre-wrap font-mono text-sm">
                          {generationResult.generated_text}
                        </p>
                      </div>
                    ) : (
                      <div className="p-4 bg-red-900/20 border border-red-800 rounded-lg">
                        <p className="text-red-400">Error: {generationResult.error}</p>
                      </div>
                    )
                  ) : (
                    <div className="text-center py-12 text-gray-500">
                      <BookOpen className="w-12 h-12 mx-auto mb-3 text-gray-600" />
                      <p>Your generated script will appear here</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Story Generator Tab */}
          <TabsContent value="story">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Story Generator</CardTitle>
                  <CardDescription className="text-gray-400">
                    Create compelling stories in various styles
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleStoryGeneration} className="space-y-4">
                    <div>
                      <Label className="text-gray-300">Story Prompt</Label>
                      <Textarea
                        value={storyPrompt}
                        onChange={(e) => setStoryPrompt(e.target.value)}
                        placeholder="Enter your story idea..."
                        className="bg-slate-800 border-slate-700 text-white min-h-[150px]"
                        required
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <Label className="text-gray-300">Style</Label>
                        <Select value={storyStyle} onValueChange={setStoryStyle}>
                          <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="cinematic">Cinematic</SelectItem>
                            <SelectItem value="literary">Literary</SelectItem>
                            <SelectItem value="pulp">Pulp Fiction</SelectItem>
                            <SelectItem value="noir">Noir</SelectItem>
                            <SelectItem value="epic">Epic Fantasy</SelectItem>
                            <SelectItem value="minimalist">Minimalist</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div>
                        <Label className="text-gray-300">Length (tokens)</Label>
                        <Input
                          type="number"
                          value={storyLength}
                          onChange={(e) => setStoryLength(e.target.value)}
                          className="bg-slate-800 border-slate-700 text-white"
                          min="500"
                          max="4096"
                        />
                      </div>
                    </div>
                    <Button 
                      type="submit" 
                      className="w-full bg-gradient-to-r from-purple-600 to-blue-600"
                      disabled={loading || !agentStatus?.model_loaded}
                    >
                      {loading ? (
                        <>
                          <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                          Writing Story...
                        </>
                      ) : (
                        <>
                          <Sparkles className="w-4 h-4 mr-2" />
                          Generate Story
                        </>
                      )}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Results Panel */}
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Generated Story</CardTitle>
                </CardHeader>
                <CardContent>
                  {generationResult ? (
                    generationResult.success ? (
                      <div className="p-4 bg-slate-800 rounded-lg max-h-[500px] overflow-y-auto">
                        <p className="text-white whitespace-pre-wrap">
                          {generationResult.generated_text}
                        </p>
                      </div>
                    ) : (
                      <div className="p-4 bg-red-900/20 border border-red-800 rounded-lg">
                        <p className="text-red-400">Error: {generationResult.error}</p>
                      </div>
                    )
                  ) : (
                    <div className="text-center py-12 text-gray-500">
                      <Sparkles className="w-12 h-12 mx-auto mb-3 text-gray-600" />
                      <p>Your generated story will appear here</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Dialogue Generator Tab */}
          <TabsContent value="dialogue" className="mt-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Dialogue Generator</CardTitle>
                  <CardDescription className="text-gray-400">
                    Generate realistic dialogue for your scenes
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleDialogueGeneration} className="space-y-4">
                    <div>
                      <Label className="text-gray-300">Scene Description</Label>
                      <Textarea
                        value={sceneDescription}
                        onChange={(e) => setSceneDescription(e.target.value)}
                        placeholder="Describe the scene..."
                        className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-gray-300">Characters (comma-separated)</Label>
                      <Input
                        value={characters}
                        onChange={(e) => setCharacters(e.target.value)}
                        placeholder="John, Sarah, Detective"
                        className="bg-slate-800 border-slate-700 text-white"
                        required
                      />
                    </div>
                    <div>
                      <Label className="text-gray-300">Tone</Label>
                      <Select value={dialogueTone} onValueChange={setDialogueTone}>
                        <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="natural">Natural</SelectItem>
                          <SelectItem value="dramatic">Dramatic</SelectItem>
                          <SelectItem value="witty">Witty</SelectItem>
                          <SelectItem value="tense">Tense</SelectItem>
                          <SelectItem value="casual">Casual</SelectItem>
                          <SelectItem value="formal">Formal</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <Button 
                      type="submit" 
                      className="w-full bg-gradient-to-r from-purple-600 to-blue-600"
                      disabled={loading || !agentStatus?.model_loaded}
                    >
                      {loading ? (
                        <>
                          <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                          Writing Dialogue...
                        </>
                      ) : (
                        <>
                          <MessageSquare className="w-4 h-4 mr-2" />
                          Generate Dialogue
                        </>
                      )}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Results Panel */}
              <Card className="bg-slate-900/50 border-slate-800">
                <CardHeader>
                  <CardTitle className="text-white">Generated Dialogue</CardTitle>
                </CardHeader>
                <CardContent>
                  {generationResult ? (
                    generationResult.success ? (
                      <div className="p-4 bg-slate-800 rounded-lg">
                        <p className="text-white whitespace-pre-wrap font-mono text-sm">
                          {generationResult.generated_text}
                        </p>
                      </div>
                    ) : (
                      <div className="p-4 bg-red-900/20 border border-red-800 rounded-lg">
                        <p className="text-red-400">Error: {generationResult.error}</p>
                      </div>
                    )
                  ) : (
                    <div className="text-center py-12 text-gray-500">
                      <MessageSquare className="w-12 h-12 mx-auto mb-3 text-gray-600" />
                      <p>Your generated dialogue will appear here</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
};

export default AIToolsPanel;
