import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Sparkles, Palette, ArrowLeft } from 'lucide-react';
import { toast } from 'sonner';
import { useWorkflow } from '@/contexts/WorkflowContext';
import { WorkflowBar, NextStepButton } from '@/components/WorkflowBar';
import PromptInputCard from './picturemepanel/PromptInputCard';
import AnalysisPreviewCard from './picturemepanel/AnalysisPreviewCard';
import FusionStatusCard from './picturemepanel/FusionStatusCard';
import QwenEditCard from './picturemepanel/QwenEditCard';
import ExamplesCard from './picturemepanel/ExamplesCard';
import CapabilitiesCard from './picturemepanel/CapabilitiesCard';

const PictureMePanel = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const projectIdFromUrl = searchParams.get('project');

  const { currentWorkflow, loadWorkflow, addAsset } = useWorkflow();

  const [prompt, setPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [activeFusion, setActiveFusion] = useState(null);
  const [fusionStatus, setFusionStatus] = useState(null);
  const [examples, setExamples] = useState([]);
  const [capabilities, setCapabilities] = useState([]);
  const [showExamples, setShowExamples] = useState(true);

  // Qwen-Image-Edit-2511 state
  const [showQwenEdit, setShowQwenEdit] = useState(false);
  const [qwenEditMode, setQwenEditMode] = useState('appearance');
  const [qwenEditPrompt, setQwenEditPrompt] = useState('');
  const [qwenImageUrl, setQwenImageUrl] = useState('');
  const [qwenEditing, setQwenEditing] = useState(false);
  const [qwenResult, setQwenResult] = useState(null);
  const [qwenPresets, setQwenPresets] = useState({});

  useEffect(() => {
    (async () => {
      try {
        const [ex, caps, presets] = await Promise.all([
          api.get('/pictureme/fusion/examples'),
          api.get('/pictureme/fusion/capabilities'),
          api.get('/pictureme/qwen-edit/presets'),
        ]);
        setExamples(ex.data.examples || []);
        setCapabilities(caps.data.capabilities || []);
        setQwenPresets(presets.data.presets || {});
      } catch (err) {
        console.error('Failed to load PictureMe metadata:', err);
      }
    })();
  }, [api]);

  useEffect(() => {
    if (projectIdFromUrl) loadWorkflow(projectIdFromUrl);
  }, [projectIdFromUrl, loadWorkflow]);

  useEffect(() => {
    if (!activeFusion || fusionStatus?.status !== 'processing') return;
    const interval = setInterval(() => checkFusionStatus(activeFusion), 3000);
    return () => clearInterval(interval);
  }, [activeFusion, fusionStatus]);

  const checkFusionStatus = async (fusionId) => {
    try {
      const res = await api.get(`/pictureme/fusion/status/${fusionId}`);
      const prev = fusionStatus?.status;
      setFusionStatus(res.data);
      if (res.data.status === 'completed' && prev !== 'completed') {
        toast.success('Image generation completed!');
      } else if (res.data.status === 'failed' && prev !== 'failed') {
        toast.error('Image generation failed');
      }
    } catch (err) {
      console.error('Failed to check fusion status:', err);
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
      const res = await api.post('/pictureme/qwen-edit', {
        image_urls: qwenImageUrl ? [qwenImageUrl] : [],
        prompt: qwenEditPrompt,
        edit_mode: qwenEditMode,
        size: 1024,
      });
      if (res.data.success) {
        setQwenResult(res.data);
        toast.success('Image edited successfully!');
        if (currentWorkflow && res.data.output_url) {
          addAsset({
            type: 'edited_image',
            url: res.data.output_url,
            edit_mode: qwenEditMode,
            prompt: qwenEditPrompt,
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
      const res = await api.post('/pictureme/fusion/analyze', { prompt, width: 1024, height: 1024 });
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
        prompt, width: 1024, height: 1024, guidance_scale: 7.5, num_inference_steps: 20,
      });
      setActiveFusion(res.data.fusion_id);
      setAnalysis(res.data.analysis);
      setShowExamples(false);
      toast.success('Image generation started!');
      await checkFusionStatus(res.data.fusion_id);
    } catch (err) {
      console.error('Fusion creation failed:', err);
      toast.error(err.response?.data?.detail || 'Failed to create fusion');
    } finally {
      setLoading(false);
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

  return (
    <div className="container mx-auto py-8 px-4 max-w-7xl">
      {projectIdFromUrl && <WorkflowBar projectId={projectIdFromUrl} />}

      <div className="mb-4 flex justify-between items-center">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => navigate('/creator')}
          className="hover:bg-gray-100"
          data-testid="pictureme-back-btn"
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Dashboard
        </Button>
        {projectIdFromUrl && <NextStepButton projectId={projectIdFromUrl} />}
      </div>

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

      <PromptInputCard
        prompt={prompt}
        setPrompt={setPrompt}
        onAnalyze={analyzePrompt}
        onGenerate={createFusion}
        analyzing={analyzing}
        loading={loading}
      />

      {analysis && !fusionStatus && <AnalysisPreviewCard analysis={analysis} />}

      {fusionStatus && <FusionStatusCard fusionStatus={fusionStatus} />}

      <QwenEditCard
        show={showQwenEdit}
        setShow={setShowQwenEdit}
        editMode={qwenEditMode}
        setEditMode={setQwenEditMode}
        editPrompt={qwenEditPrompt}
        setEditPrompt={setQwenEditPrompt}
        imageUrl={qwenImageUrl}
        setImageUrl={setQwenImageUrl}
        presets={qwenPresets}
        editing={qwenEditing}
        result={qwenResult}
        onSubmit={handleQwenEdit}
      />

      {showExamples && examples.length > 0 && (
        <ExamplesCard examples={examples} onLoadExample={loadExample} />
      )}

      {capabilities.length > 0 && <CapabilitiesCard capabilities={capabilities} />}
    </div>
  );
};

export default PictureMePanel;
