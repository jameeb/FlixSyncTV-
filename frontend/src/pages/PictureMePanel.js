import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { 
  Sparkles, Wand2, Loader2, Play, Eye, CheckCircle2, 
  AlertCircle, Zap, Lightbulb, Image as ImageIcon, Palette,
  Layers, Maximize, Box, ArrowLeft, Upload, Edit3, Type, Paintbrush
} from 'lucide-react';
import { toast } from 'sonner';
import { useWorkflow } from '@/contexts/WorkflowContext';
import { WorkflowBar, NextStepButton } from '@/components/WorkflowBar';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from '@/components/ui/switch';
import { humanizeModelName } from '@/utils/layerLabels';

const PictureMePanel = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const projectIdFromUrl = searchParams.get('project');
  
  const { currentWorkflow, loadWorkflow, addAsset, assets } = useWorkflow();
  
  const [prompt, setPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [activeFusion, setActiveFusion] = useState(null);
  const [fusionStatus, setFusionStatus] = useState(null);
  const [examples, setExamples] = useState([]);
  const [capabilities, setCapabilities] = useState([]);
  const [showExamples, setShowExamples] = useState(true);
  const [generatedCharacters, setGeneratedCharacters] = useState([]);

  // Qwen-Image-Edit-2511 state
  const [showQwenEdit, setShowQwenEdit] = useState(false);
  const [qwenEditMode, setQwenEditMode] = useState('appearance');
  const [qwenEditPrompt, setQwenEditPrompt] = useState('');
  const [qwenImageUrl, setQwenImageUrl] = useState('');
  const [qwenEditing, setQwenEditing] = useState(false);
  const [qwenResult, setQwenResult] = useState(null);
  const [qwenPresets, setQwenPresets] = useState({});

  useEffect(() => {
    fetchExamples();
    fetchCapabilities();
    fetchQwenPresets();
  }, []);

  useEffect(() => {
    if (projectIdFromUrl) {
      loadWorkflow(projectIdFromUrl);
    }
  }, [projectIdFromUrl, loadWorkflow]);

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
      const res = await api.get('/pictureme/fusion/examples');
      setExamples(res.data.examples || []);
    } catch (err) {
      console.error('Failed to fetch examples:', err);
    }
  };

  const fetchCapabilities = async () => {
    try {
      const res = await api.get('/pictureme/fusion/capabilities');
      setCapabilities(res.data.capabilities || []);
    } catch (err) {
      console.error('Failed to fetch capabilities:', err);
    }
  };

  const fetchQwenPresets = async () => {
    try {
      const res = await api.get('/pictureme/qwen-edit/presets');
      setQwenPresets(res.data.presets || {});
    } catch (err) {
      console.error('Failed to fetch Qwen presets:', err);
    }
  };

  const handleQwenEdit = async () => {
    if (!qwenEditPrompt.trim()) {
      toast.error('Please enter an edit instruction');
      return;
    }

    setQwenEditing(true);
    setQwenResult(null);

    try {
      const payload = {
        image_urls: qwenImageUrl ? [qwenImageUrl] : [],
        prompt: qwenEditPrompt,
        edit_mode: qwenEditMode,
        size: 1024
      };

      const res = await api.post('/pictureme/qwen-edit', payload);
      
      if (res.data.success) {
        setQwenResult(res.data);
        toast.success('Image edited successfully!');
        
        // Add to workflow assets if in workflow
        if (currentWorkflow && res.data.output_url) {
          addAsset({
            type: 'edited_image',
            url: res.data.output_url,
            edit_mode: qwenEditMode,
            prompt: qwenEditPrompt
          });
        }
      } else {
        toast.error('Image editing failed');
      }
    } catch (err) {
      console.error('Qwen edit failed:', err);
      toast.error('Failed to edit image');
    } finally {
      setQwenEditing(false);
    }
  };

  const analyzePrompt = async () => {
    if (!prompt || prompt.length < 10) {
      toast.error('Please enter a detailed prompt (at least 10 characters)');
      return;
    }

    setAnalyzing(true);

    try {
      const res = await api.post('/pictureme/fusion/analyze', {
        prompt,
        width: 1024,
        height: 1024
      });

      setAnalysis(res.data);
      setShowExamples(false);
      toast.success(`AI selected ${res.data.total_models} models for your image`);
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
      const res = await api.post('/pictureme/fusion/create', {
        prompt,
        width: 1024,
        height: 1024,
        guidance_scale: 7.5,
        num_inference_steps: 20
      });

      setActiveFusion(res.data.fusion_id);
      setAnalysis(res.data.analysis);
      setShowExamples(false);
      toast.success('Image generation started!');

      // Get initial status
      await checkFusionStatus(res.data.fusion_id);
    } catch (err) {
      console.error('Fusion creation failed:', err);
      toast.error(err.response?.data?.detail || 'Failed to create fusion');
    } finally {
      setLoading(false);
    }
  };

  const checkFusionStatus = async (fusionId) => {
    try {
      const res = await api.get(`/pictureme/fusion/status/${fusionId}`);
      setFusionStatus(res.data);

      // Show completion toast
      if (res.data.status === 'completed' && fusionStatus?.status !== 'completed') {
        toast.success('Image generation completed!');
      } else if (res.data.status === 'failed' && fusionStatus?.status !== 'failed') {
        toast.error('Image generation failed');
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
      'Base Image Generation': ImageIcon,
      'Scene & Style Synthesis': Layers,
      'Detailed Painting': Palette,
      'Image Editing & Compositing': Layers,
      'Image Enhancement': Sparkles,
      'Super-Resolution': Maximize,
      '3D Depth Rendering': Box
    };
    return iconMap[capability] || Sparkles;
  };

  return (
    <div className="container mx-auto py-8 px-4 max-w-7xl">
      {/* Workflow Progress Bar */}
      {projectIdFromUrl && <WorkflowBar projectId={projectIdFromUrl} />}
      
      {/* Back Button */}
      <div className="mb-4 flex justify-between items-center">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => navigate('/creator')}
          className="hover:bg-gray-100"
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Dashboard
        </Button>
        {projectIdFromUrl && <NextStepButton projectId={projectIdFromUrl} />}
      </div>
      
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
          <div className="relative">
            <Palette className="h-10 w-10 text-pink-500" />
            <Sparkles className="h-5 w-5 text-yellow-400 absolute -top-1 -right-1" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="bg-gradient-to-r from-pink-600 via-purple-600 to-blue-600 bg-clip-text text-transparent">
                PictureMe
              </span>
              <span className="text-2xl text-gray-400">|</span>
              <span className="text-2xl text-gray-300">Character Design</span>
            </div>
          </div>
        </h1>
        <p className="text-gray-600 ml-14">
          <strong>AI-Powered Character & Image Generation</strong> - Design characters for your project. 
          Characters will be automatically available in CreatorOne for video generation.
        </p>
      </div>

      {/* Main Prompt Input */}
      <Card className="mb-6 border-2 border-pink-500/30 bg-gradient-to-br from-pink-950/10 to-purple-950/10">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Zap className="h-5 w-5 text-yellow-500" />
            Describe Your Cinematic Image
          </CardTitle>
          <CardDescription>
            Be as detailed as you want - the AI will understand and select the right models
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Example: Create a cinematic portrait with dramatic lighting and artistic painting style, enhanced quality and 4K resolution with depth and dimension..."
            rows={5}
            className="mb-4 text-base"
          />
          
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
              className="bg-gradient-to-r from-pink-600 to-purple-600 hover:from-pink-700 hover:to-purple-700"
            >
              {loading ? (
                <>
                  <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                  Creating...
                </>
              ) : (
                <>
                  <Play className="mr-2 h-5 w-5" />
                  Generate Image Now
                </>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* AI Analysis Preview */}
      {analysis && !fusionStatus && (
        <Card className="mb-6 border-pink-500/30 bg-pink-950/10">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-pink-400" />
              AI Analysis Results
            </CardTitle>
            <CardDescription>
              The AI has selected {analysis.total_models} models for your image ({analysis.estimated_complexity} complexity)
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {/* Selected Models */}
              <div>
                <h3 className="font-semibold mb-2 flex items-center gap-2">
                  <ImageIcon className="h-4 w-4" />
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
                    <div key={index} className="text-sm bg-pink-50/10 p-2 rounded">
                      <span className="font-semibold text-pink-400">{model}:</span> {reason}
                    </div>
                  ))}
                </div>
              </div>

              {/* Estimated Time */}
              <div className="flex items-center gap-2 text-sm text-gray-400">
                <Loader2 className="h-4 w-4" />
                Estimated generation time: {Math.round(analysis.estimated_time_seconds / 60)} minutes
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
          fusionStatus.status === 'processing' ? 'border-pink-500 bg-pink-950/10' :
          'border-gray-500'
        }`}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              {fusionStatus.status === 'completed' && <CheckCircle2 className="h-5 w-5 text-green-500" />}
              {fusionStatus.status === 'failed' && <AlertCircle className="h-5 w-5 text-red-500" />}
              {fusionStatus.status === 'processing' && <Loader2 className="h-5 w-5 text-pink-500 animate-spin" />}
              Image Generation {fusionStatus.status === 'completed' ? 'Complete' : 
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
                    'bg-pink-500'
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
                        isCurrent ? 'border-pink-500 bg-pink-50/10 animate-pulse' :
                        'border-gray-300 bg-gray-50/10'
                      }`}
                    >
                      <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                        isCompleted ? 'bg-green-500 text-white' :
                        isCurrent ? 'bg-pink-500 text-white' :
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
                      {isCurrent && <Loader2 className="h-4 w-4 text-pink-500 animate-spin" />}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Completion Message */}
            {fusionStatus.status === 'completed' && fusionStatus.final_output && (
              <div className="mt-4 p-4 bg-green-50/10 border border-green-500 rounded-lg">
                <p className="font-semibold text-green-700 mb-2 flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5" />
                  Image Generation Complete!
                </p>
                <p className="text-sm text-gray-600 mb-2">Your cinematic image has been created successfully.</p>
                <p className="text-xs text-gray-500">Output: {fusionStatus.final_output}</p>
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
                  Note: Models require proper installation and configuration.
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Qwen-Image-Edit-2511 Section */}
      <Card className="mb-6 border-cyan-500/30 bg-gradient-to-br from-cyan-950/10 to-blue-950/10" data-testid="qwen-edit-card">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Edit3 className="h-5 w-5 text-cyan-500" />
              <CardTitle className="text-cyan-100">Qwen-Image-Edit-2511</CardTitle>
              <Badge className="bg-cyan-500/20 text-cyan-300 border-cyan-500/30">
                20B MMDiT
              </Badge>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowQwenEdit(!showQwenEdit)}
              className="text-cyan-400 hover:text-cyan-300"
              data-testid="toggle-qwen-edit"
            >
              {showQwenEdit ? 'Hide' : 'Show Editor'}
            </Button>
          </div>
          <CardDescription className="text-gray-400">
            Production-grade image editing: appearance changes, semantic transforms, text editing, style transfer
          </CardDescription>
        </CardHeader>
        
        {showQwenEdit && (
          <CardContent>
            <div className="space-y-4">
              {/* Edit Mode Selection */}
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                {[
                  { id: 'appearance', label: 'Appearance', icon: Paintbrush, desc: 'Add/remove/modify' },
                  { id: 'semantic', label: 'Semantic', icon: Layers, desc: 'Style/pose/scene' },
                  { id: 'text', label: 'Text Edit', icon: Type, desc: 'On-image text' },
                  { id: 'inpaint', label: 'Inpaint', icon: Wand2, desc: 'Fill regions' },
                  { id: 'outpaint', label: 'Outpaint', icon: Maximize, desc: 'Extend boundaries' },
                  { id: 'style_transfer', label: 'Style Transfer', icon: Palette, desc: 'Apply styles' }
                ].map((mode) => {
                  const Icon = mode.icon;
                  const isActive = qwenEditMode === mode.id;
                  return (
                    <button
                      key={mode.id}
                      onClick={() => setQwenEditMode(mode.id)}
                      className={`p-3 rounded-lg border transition-all text-left ${
                        isActive 
                          ? 'border-cyan-500 bg-cyan-500/20 text-white' 
                          : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-cyan-500/50'
                      }`}
                      data-testid={`edit-mode-${mode.id}`}
                    >
                      <div className="flex items-center gap-2 mb-1">
                        <Icon className={`w-4 h-4 ${isActive ? 'text-cyan-400' : 'text-gray-500'}`} />
                        <span className="font-medium text-sm">{mode.label}</span>
                      </div>
                      <p className="text-xs text-gray-500">{mode.desc}</p>
                    </button>
                  );
                })}
              </div>

              {/* Image URL Input */}
              <div>
                <Label className="text-sm text-gray-400 mb-1 block">Source Image URL (optional)</Label>
                <Input
                  value={qwenImageUrl}
                  onChange={(e) => setQwenImageUrl(e.target.value)}
                  placeholder="https://example.com/image.jpg or leave empty for text-to-image"
                  className="bg-gray-800 border-gray-700 text-white"
                  data-testid="qwen-image-url"
                />
              </div>

              {/* Edit Prompt */}
              <div>
                <Label className="text-sm text-gray-400 mb-1 block">Edit Instruction *</Label>
                <Textarea
                  value={qwenEditPrompt}
                  onChange={(e) => setQwenEditPrompt(e.target.value)}
                  placeholder={
                    qwenEditMode === 'appearance' ? "Add a red hat to the person" :
                    qwenEditMode === 'semantic' ? "Change to sunset lighting with golden hour colors" :
                    qwenEditMode === 'text' ? "Replace 'SALE' text with 'NEW ARRIVAL'" :
                    qwenEditMode === 'inpaint' ? "Remove the background clutter" :
                    qwenEditMode === 'outpaint' ? "Extend the sky upward" :
                    "Apply oil painting style from reference"
                  }
                  className="bg-gray-800 border-gray-700 text-white min-h-[80px]"
                  data-testid="qwen-edit-prompt"
                />
              </div>

              {/* Presets */}
              {Object.keys(qwenPresets).length > 0 && (
                <div>
                  <Label className="text-sm text-gray-400 mb-2 block">Quick Presets</Label>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(qwenPresets).map(([key, preset]) => (
                      <Button
                        key={key}
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          setQwenEditMode(preset.edit_mode);
                          setQwenEditPrompt(preset.description);
                        }}
                        className="text-xs border-gray-600 hover:border-cyan-500"
                        data-testid={`preset-${key}`}
                      >
                        {preset.name}
                      </Button>
                    ))}
                  </div>
                </div>
              )}

              {/* Generate Button */}
              <Button
                onClick={handleQwenEdit}
                disabled={qwenEditing || !qwenEditPrompt.trim()}
                className="w-full bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-700 hover:to-blue-700"
                data-testid="qwen-edit-btn"
              >
                {qwenEditing ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Processing...</>
                ) : (
                  <><Edit3 className="w-4 h-4 mr-2" /> Edit Image</>
                )}
              </Button>

              {/* Result */}
              {qwenResult && (
                <div className="mt-4 p-4 bg-green-900/20 border border-green-500/30 rounded-lg">
                  <div className="flex items-center gap-2 text-green-400 mb-2">
                    <CheckCircle2 className="w-4 h-4" />
                    <span className="font-medium">Edit Complete</span>
                  </div>
                  <div className="text-sm text-gray-400 space-y-1">
                    <p>Mode: <span className="text-white">{qwenResult.metadata?.edit_mode}</span></p>
                    <p>Size: <span className="text-white">{qwenResult.metadata?.size}</span></p>
                    <p>Time: <span className="text-white">{qwenResult.metadata?.generation_time_seconds?.toFixed(2)}s</span></p>
                  </div>
                </div>
              )}

              {/* Capabilities Info */}
              <div className="mt-4 p-3 bg-gray-900/50 rounded-lg border border-gray-700/50">
                <h4 className="text-xs font-semibold text-gray-400 mb-2">Qwen-Image-Edit-2511 Features:</h4>
                <ul className="text-xs text-gray-500 space-y-1">
                  <li>• <span className="text-cyan-400">Multi-image:</span> Up to 3 input images for complex edits</li>
                  <li>• <span className="text-cyan-400">Character consistency:</span> Enhanced for multi-person scenes</li>
                  <li>• <span className="text-cyan-400">LoRA support:</span> Custom style fine-tuning</li>
                  <li>• <span className="text-cyan-400">Multilingual:</span> Prompts in any language</li>
                </ul>
              </div>
            </div>
          </CardContent>
        )}
      </Card>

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
                  className="p-4 border rounded-lg text-left hover:border-pink-500 hover:bg-pink-50/10 transition-all group"
                >
                  <h3 className="font-semibold mb-2 group-hover:text-pink-400">{example.title}</h3>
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
              <Sparkles className="h-5 w-5 text-pink-500" />
              PictureMe Capabilities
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
                    className="p-4 border rounded-lg hover:border-pink-500/50 transition-all"
                  >
                    <div className="flex items-start gap-3 mb-2">
                      <Icon className="h-5 w-5 text-pink-400 flex-shrink-0 mt-1" />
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

export default PictureMePanel;
