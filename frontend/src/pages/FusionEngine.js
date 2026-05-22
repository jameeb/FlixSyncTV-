import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { 
  Sparkles, Wand2, Loader2, Play, Eye, CheckCircle2, 
  AlertCircle, Zap, Lightbulb, Film, Music, Infinity,
  User, Layers, Palette, Image as ImageIcon, ArrowLeft
} from 'lucide-react';
import { toast } from 'sonner';
import { humanizeModelName } from '@/utils/layerLabels';

const FusionEngine = () => {
  const { api } = useAuth();
  
  const [prompt, setPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [activeFusion, setActiveFusion] = useState(null);
  const [fusionStatus, setFusionStatus] = useState(null);
  const [examples, setExamples] = useState([]);
  const [capabilities, setCapabilities] = useState([]);
  const [showExamples, setShowExamples] = useState(true);
  const [mode, setMode] = useState('MULTIMEDIA');   // PanelVerse: STATIC | MULTIMEDIA
  const [panelStyle, setPanelStyle] = useState('western');

  useEffect(() => {
    fetchExamples();
    fetchCapabilities();
  }, []);

  useEffect(() => {
    // Poll for fusion status if active
    if (activeFusion && fusionStatus?.status === 'processing') {
      const interval = setInterval(() => {
        checkFusionStatus(activeFusion);
      }, 3000);
      return () => clearInterval(interval);
    }
  }, [activeFusion, fusionStatus]);

  const fetchExamples = async () => {
    try {
      const res = await api.get('/creatorone/fusion/examples');
      setExamples(res.data.examples || []);
    } catch (err) {
      console.error('Failed to fetch examples:', err);
    }
  };

  const fetchCapabilities = async () => {
    try {
      const res = await api.get('/creatorone/fusion/capabilities');
      setCapabilities(res.data.capabilities || []);
    } catch (err) {
      console.error('Failed to fetch capabilities:', err);
    }
  };

  const analyzePrompt = async () => {
    if (!prompt || prompt.length < 10) {
      toast.error('Please enter a detailed prompt (at least 10 characters)');
      return;
    }

    setAnalyzing(true);

    try {
      const res = await api.post('/creatorone/fusion/analyze', {
        prompt,
        resolution: '720p',
        fps: 24
      });

      setAnalysis(res.data);
      setShowExamples(false);
      toast.success(`AI selected ${res.data.total_models} models for your video`);
    } catch (err) {
      console.error('Analysis failed:', err);
      toast.error(err.response?.data?.detail || 'Failed to analyze prompt');
    } finally {
      setAnalyzing(false);
    }
  };

  const createFusion = async () => {
    if (!prompt || prompt.length < 10) {
      toast.error('Please enter a detailed prompt (at least 10 characters)');
      return;
    }

    setLoading(true);

    try {
      const res = await api.post('/creatorone/fusion/create', {
        prompt,
        resolution: '720p',
        fps: 24,
        guidance_scale: 7.5,
        num_inference_steps: 50,
        mode,
        panel_style: mode === 'STATIC' ? panelStyle : null,
      });

      setActiveFusion(res.data.fusion_id);
      setAnalysis(res.data.analysis);
      setShowExamples(false);
      
      // STATIC returns completed immediately
      if (res.data.status === 'completed') {
        setFusionStatus({
          ...res.data,
          fusion_id: res.data.fusion_id,
          current_model_index: res.data.analysis?.total_models || 0,
          total_models: res.data.analysis?.total_models || 0,
          progress_percentage: 100,
          model_outputs: {},
          final_output: null,
          final_output_url: null,
          output_mode: 'static_panel',
        });
        toast.success(`Static panel generated (${res.data.analysis?.style || 'panel'} style)!`);
      } else {
        toast.success('Fusion generation started!');
        await checkFusionStatus(res.data.fusion_id);
      }
    } catch (err) {
      console.error('Fusion creation failed:', err);
      toast.error(err.response?.data?.detail || 'Failed to create fusion');
    } finally {
      setLoading(false);
    }
  };

  const checkFusionStatus = async (fusionId) => {
    try {
      const res = await api.get(`/creatorone/fusion/status/${fusionId}`);
      setFusionStatus(res.data);

      // Show completion toast
      if (res.data.status === 'completed' && fusionStatus?.status !== 'completed') {
        toast.success('Video generation completed!');
      } else if (res.data.status === 'failed' && fusionStatus?.status !== 'failed') {
        toast.error('Video generation failed');
      }
    } catch (err) {
      console.error('Failed to check fusion status:', err);
    }
  };

  const loadExample = (example) => {
    setPrompt(example.prompt);
    setAnalysis(null);
    setActiveFusion(null);
    setFusionStatus(null);
    setShowExamples(false);
    toast.success(`Loaded example: ${example.title}`);
  };

  const getCapabilityIcon = (capability) => {
    const iconMap = {
      'Cinematic Scene Generation': Film,
      'Character Animation': User,
      'Audio Synchronization': Music,
      'Infinite Length Generation': Infinity,
      'Multi-Shot Narrative': Layers,
      'Character Transfer & Identity': User,
      'Style & Clothing Edit': Palette,
      'Image to Video': ImageIcon
    };
    return iconMap[capability] || Sparkles;
  };

  return (
    <div className="container mx-auto py-8 px-4 max-w-7xl">
      {/* Back Button */}
      <div className="mb-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => window.history.back()}
          className="hover:bg-gray-100"
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Dashboard
        </Button>
      </div>
      
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
          <div className="relative">
            <Wand2 className="h-10 w-10 text-purple-500" />
            <Sparkles className="h-5 w-5 text-yellow-400 absolute -top-1 -right-1 animate-pulse" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="bg-gradient-to-r from-purple-600 via-pink-600 to-blue-600 bg-clip-text text-transparent">
                CreatorOne
              </span>
              <span className="text-2xl text-gray-400">|</span>
              <span className="text-2xl text-gray-300">Cinematic Video Generation</span>
            </div>
          </div>
        </h1>
        <p className="text-gray-600 ml-14">
          <strong>AI-Powered Single-Prompt Video Generation</strong> - Just describe what you want, 
          and our AI automatically selects and combines the perfect models to create your cinematic video.
        </p>
      </div>

      {/* Main Prompt Input */}
      <Card className="mb-6 border-2 border-purple-500/30 bg-gradient-to-br from-purple-950/10 to-blue-950/10">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Zap className="h-5 w-5 text-yellow-500" />
            Describe Your Cinematic Video
          </CardTitle>
          <CardDescription>
            Be as detailed as you want - the AI will understand and select the right models
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Example: Create a cinematic hero's journey with a warrior character walking through dramatic landscapes, showing facial expressions of determination, accompanied by epic orchestral music..."
            rows={5}
            className="mb-4 text-base"
          />

          {/* PanelVerse Mode Selector */}
          <div className="mb-4 p-4 bg-slate-900/40 border border-slate-700/60 rounded-lg space-y-3" data-testid="panelverse-mode-selector">
            <div className="flex items-center gap-2 text-sm font-semibold text-gray-300">
              <Layers className="w-4 h-4 text-purple-400" />
              Panel Mode
              <span className="text-xs text-gray-500 font-normal">— PanelVerse</span>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setMode('STATIC')}
                className={`p-3 rounded-lg border text-left transition-all ${
                  mode === 'STATIC'
                    ? 'border-amber-500 bg-amber-500/10 text-white'
                    : 'border-slate-700 bg-slate-800/40 text-gray-400 hover:border-amber-500/40'
                }`}
                data-testid="mode-static-btn"
              >
                <div className="flex items-center gap-2 mb-1">
                  <ImageIcon className="w-4 h-4 text-amber-400" />
                  <span className="font-semibold">Static Panel</span>
                </div>
                <p className="text-xs text-gray-500">Reading mode · No animation · PNG + PSD output</p>
              </button>
              <button
                type="button"
                onClick={() => setMode('MULTIMEDIA')}
                className={`p-3 rounded-lg border text-left transition-all ${
                  mode === 'MULTIMEDIA'
                    ? 'border-pink-500 bg-pink-500/10 text-white'
                    : 'border-slate-700 bg-slate-800/40 text-gray-400 hover:border-pink-500/40'
                }`}
                data-testid="mode-multimedia-btn"
              >
                <div className="flex items-center gap-2 mb-1">
                  <Film className="w-4 h-4 text-pink-400" />
                  <span className="font-semibold">Multimedia</span>
                </div>
                <p className="text-xs text-gray-500">Watching mode · Full motion · MP4 video output</p>
              </button>
            </div>

            {/* Panel Style — only when STATIC */}
            {mode === 'STATIC' && (
              <div data-testid="panel-style-selector">
                <p className="text-xs uppercase tracking-wide text-gray-500 mb-2 mt-1">Panel Style</p>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { id: 'western', label: 'Western', hint: 'Bold inks · Halftone' },
                    { id: 'manga', label: 'Manga', hint: 'B&W · Screentones' },
                    { id: 'webtoon', label: 'Webtoon', hint: 'Vertical · Full color' },
                  ].map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => setPanelStyle(s.id)}
                      className={`p-2 rounded-lg border text-center transition-all ${
                        panelStyle === s.id
                          ? 'border-amber-400 bg-amber-400/10 text-white'
                          : 'border-slate-700 bg-slate-800/30 text-gray-400 hover:border-amber-400/40'
                      }`}
                      data-testid={`panel-style-${s.id}`}
                    >
                      <div className="text-sm font-semibold">{s.label}</div>
                      <div className="text-[10px] text-gray-500">{s.hint}</div>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
          
          <div className="flex gap-3 flex-wrap">
            <Button
              onClick={analyzePrompt}
              disabled={analyzing || loading || !prompt}
              variant="outline"
              size="lg"
            >
              {analyzing ? (
                <>
                  <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                  Analyzing...
                </>
              ) : (
                <>
                  <Eye className="mr-2 h-5 w-5" />
                  Preview AI Selection
                </>
              )}
            </Button>
            
            <Button
              onClick={createFusion}
              disabled={loading || analyzing || !prompt}
              size="lg"
              className="bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700"
              data-testid="generate-fusion-btn"
            >
              {loading ? (
                <>
                  <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                  Creating...
                </>
              ) : (
                <>
                  <Play className="mr-2 h-5 w-5" />
                  {mode === 'STATIC' ? 'Generate Panel Now' : 'Generate Video Now'}
                </>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* AI Analysis Preview */}
      {analysis && !fusionStatus && (
        <Card className="mb-6 border-blue-500/30 bg-blue-950/10">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-blue-400" />
              AI Analysis Results
            </CardTitle>
            <CardDescription>
              The AI has selected {analysis.total_models} models for your video ({analysis.estimated_complexity} complexity)
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {/* Selected Models */}
              <div>
                <h3 className="font-semibold mb-2 flex items-center gap-2">
                  <Film className="h-4 w-4" />
                  Selected Models ({analysis.total_models})
                </h3>
                <div className="flex flex-wrap gap-2">
                  {analysis.selected_models.map((model, index) => (
                    <Badge key={index} variant="outline" className="text-sm py-1 px-3">
                      {index + 1}. {model}
                    </Badge>
                  ))}
                </div>
              </div>

              {/* Reasoning */}
              <div>
                <h3 className="font-semibold mb-2 flex items-center gap-2">
                  <Lightbulb className="h-4 w-4" />
                  Why These Models?
                </h3>
                <div className="space-y-2">
                  {Object.entries(analysis.reasoning).map(([model, reason], index) => (
                    <div key={index} className="text-sm bg-blue-50/10 p-2 rounded">
                      <span className="font-semibold text-blue-400">{model}:</span> {reason}
                    </div>
                  ))}
                </div>
              </div>

              {/* Estimated Time */}
              <div className="flex items-center gap-2 text-sm text-gray-400">
                <Loader2 className="h-4 w-4" />
                Estimated generation time: {analysis.estimated_time_minutes} minutes
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Fusion Status */}
      {fusionStatus && (
        <Card className={`mb-6 border-2 ${
          fusionStatus.status === 'completed' ? 'border-green-500 bg-green-950/10' :
          fusionStatus.status === 'failed' ? 'border-red-500 bg-red-950/10' :
          fusionStatus.status === 'processing' ? 'border-blue-500 bg-blue-950/10' :
          'border-gray-500'
        }`}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              {fusionStatus.status === 'completed' && <CheckCircle2 className="h-5 w-5 text-green-500" />}
              {fusionStatus.status === 'failed' && <AlertCircle className="h-5 w-5 text-red-500" />}
              {fusionStatus.status === 'processing' && <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />}
              Video Generation {fusionStatus.status === 'completed' ? 'Complete' : 
                               fusionStatus.status === 'failed' ? 'Failed' : 'In Progress'}
            </CardTitle>
            <CardDescription>
              Fusion ID: {fusionStatus.fusion_id}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {/* Progress Bar */}
            <div className="mb-6">
              <div className="flex justify-between text-sm mb-2">
                <span>Processing model {fusionStatus.current_model_index + 1} of {fusionStatus.total_models}</span>
                <span>{Math.round(fusionStatus.progress_percentage)}%</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-4">
                <div
                  className={`h-4 rounded-full transition-all duration-500 ${
                    fusionStatus.status === 'completed' ? 'bg-green-500' :
                    fusionStatus.status === 'failed' ? 'bg-red-500' :
                    'bg-blue-500'
                  }`}
                  style={{ width: `${fusionStatus.progress_percentage}%` }}
                />
              </div>
            </div>

            {/* Selected Models with Status */}
            <div className="space-y-2 mb-4">
              <h3 className="font-semibold text-sm mb-2">Model Pipeline:</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {fusionStatus.analysis.selected_models.map((model, index) => {
                  const isCompleted = index < fusionStatus.current_model_index;
                  const isCurrent = index === fusionStatus.current_model_index;
                  const isPending = index > fusionStatus.current_model_index;
                  
                  return (
                    <div
                      key={index}
                      className={`p-3 rounded-lg border flex items-center gap-3 ${
                        isCompleted ? 'border-green-500 bg-green-50/10' :
                        isCurrent ? 'border-blue-500 bg-blue-50/10 animate-pulse' :
                        'border-gray-300 bg-gray-50/10'
                      }`}
                    >
                      <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                        isCompleted ? 'bg-green-500 text-white' :
                        isCurrent ? 'bg-blue-500 text-white' :
                        'bg-gray-300 text-gray-600'
                      }`}>
                        {index + 1}
                      </div>
                      <div className="flex-1">
                        <p className="font-semibold text-sm">{humanizeModelName(model)}</p>
                        <p className="text-xs text-gray-500">
                          {isCompleted ? 'Completed' : isCurrent ? 'Processing...' : 'Pending'}
                        </p>
                      </div>
                      {isCompleted && <CheckCircle2 className="h-4 w-4 text-green-500" />}
                      {isCurrent && <Loader2 className="h-4 w-4 text-blue-500 animate-spin" />}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Static Panel Completion (PanelVerse STATIC mode) */}
            {fusionStatus.status === 'completed' && fusionStatus.analysis?.mode === 'STATIC' && (
              <div className="mt-4 p-4 bg-amber-950/20 border border-amber-500/40 rounded-lg space-y-3">
                <p className="font-semibold text-amber-300 flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5" />
                  Static Panel Generated ({fusionStatus.analysis.style})
                </p>
                <p className="text-xs text-amber-200/80">
                  Reading mode · No animation · {fusionStatus.analysis.layers?.length || 0} layers
                </p>
                {fusionStatus.analysis.png_url && (
                  <img
                    src={`${process.env.REACT_APP_BACKEND_URL}${fusionStatus.analysis.png_url}`}
                    alt="Static panel preview"
                    className="w-full rounded-lg border border-slate-700 bg-black"
                    data-testid="static-panel-preview"
                  />
                )}
                <div className="flex gap-3 flex-wrap">
                  {fusionStatus.analysis.png_url && (
                    <a
                      href={`${process.env.REACT_APP_BACKEND_URL}${fusionStatus.analysis.png_url}`}
                      download
                      className="text-sm text-blue-400 hover:text-blue-300 underline"
                      data-testid="panel-png-download"
                    >
                      Download PNG
                    </a>
                  )}
                  {fusionStatus.analysis.psd_url && (
                    <a
                      href={`${process.env.REACT_APP_BACKEND_URL}${fusionStatus.analysis.psd_url}`}
                      download
                      className="text-sm text-blue-400 hover:text-blue-300 underline"
                      data-testid="panel-psd-download"
                    >
                      Download PSD (layered)
                    </a>
                  )}
                </div>
              </div>
            )}

            {/* Completion Message (MULTIMEDIA mode) */}
            {fusionStatus.status === 'completed' && fusionStatus.final_output && fusionStatus.analysis?.mode !== 'STATIC' && (
              <div className="mt-4 p-4 bg-green-50/10 border border-green-500 rounded-lg space-y-3">
                <p className="font-semibold text-green-700 flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5" />
                  Video Generation Complete!
                </p>
                {fusionStatus.output_mode === 'demo' && (
                  <div className="text-xs text-amber-300 bg-amber-900/20 border border-amber-500/30 rounded px-3 py-2">
                    <strong>Demo Preview Mode</strong> — this is a placeholder video. The full pipeline ran but no GPU is available
                    in the preview environment. Deploy to a GPU host (AMD ROCm 6.2+) to generate real cinematic video output.
                  </div>
                )}
                {fusionStatus.final_output_url && (
                  <video
                    src={`${process.env.REACT_APP_BACKEND_URL}${fusionStatus.final_output_url}`}
                    controls
                    autoPlay
                    loop
                    className="w-full rounded-lg border border-slate-700 bg-black"
                    data-testid="fusion-final-video"
                  >
                    Your browser does not support video playback.
                  </video>
                )}
                {fusionStatus.final_output_url && (
                  <a
                    href={`${process.env.REACT_APP_BACKEND_URL}${fusionStatus.final_output_url}`}
                    download
                    className="inline-block text-sm text-blue-400 hover:text-blue-300 underline"
                    data-testid="fusion-download-link"
                  >
                    Download MP4
                  </a>
                )}
              </div>
            )}

            {/* Error Message */}
            {fusionStatus.status === 'failed' && fusionStatus.error_message && (
              <div className="mt-4 p-4 bg-red-50/10 border border-red-500 rounded-lg">
                <p className="font-semibold text-red-700 mb-2 flex items-center gap-2">
                  <AlertCircle className="h-5 w-5" />
                  Generation Failed
                </p>
                <p className="text-sm text-gray-600">{fusionStatus.error_message}</p>
                <p className="text-xs text-gray-500 mt-2">
                  Note: Models require AMD GPU with ROCm and model files to be installed.
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Examples Section */}
      {showExamples && examples.length > 0 && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lightbulb className="h-5 w-5 text-yellow-500" />
              Example Prompts - Get Inspired
            </CardTitle>
            <CardDescription>
              Click any example to load it and see what the AI can do
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {examples.map((example, index) => (
                <button
                  key={index}
                  onClick={() => loadExample(example)}
                  className="p-4 border rounded-lg text-left hover:border-purple-500 hover:bg-purple-50/10 transition-all group"
                >
                  <h3 className="font-semibold mb-2 group-hover:text-purple-400">{example.title}</h3>
                  <p className="text-xs text-gray-400 mb-3 line-clamp-2">{example.prompt}</p>
                  <div className="flex flex-wrap gap-1 mb-2">
                    {example.capabilities.slice(0, 3).map((cap, idx) => (
                      <Badge key={idx} variant="outline" className="text-xs">
                        {cap}
                      </Badge>
                    ))}
                    {example.capabilities.length > 3 && (
                      <Badge variant="outline" className="text-xs">
                        +{example.capabilities.length - 3}
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs text-gray-500 capitalize">
                    Complexity: {example.complexity}
                  </p>
                </button>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Capabilities Section */}
      {capabilities.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-purple-500" />
              CreatorOne Capabilities
            </CardTitle>
            <CardDescription>
              What the AI can automatically detect and generate
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {capabilities.map((capability, index) => {
                const Icon = getCapabilityIcon(capability.capability);
                return (
                  <div
                    key={index}
                    className="p-4 border rounded-lg hover:border-purple-500/50 transition-all"
                  >
                    <div className="flex items-start gap-3 mb-2">
                      <Icon className="h-5 w-5 text-purple-400 flex-shrink-0 mt-1" />
                      <div>
                        <h3 className="font-semibold">{capability.capability}</h3>
                        <p className="text-xs text-gray-500 mt-1">{capability.description}</p>
                      </div>
                    </div>
                    <div className="mt-3">
                      <p className="text-xs text-gray-400 mb-1">Trigger words:</p>
                      <div className="flex flex-wrap gap-1">
                        {capability.keywords.slice(0, 4).map((keyword, idx) => (
                          <Badge key={idx} variant="secondary" className="text-xs">
                            {keyword}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export default FusionEngine;
