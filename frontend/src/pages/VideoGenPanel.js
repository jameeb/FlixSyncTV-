import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { Switch } from '@/components/ui/switch';
import { 
  Video, Loader2, Play, Sparkles, Settings, Info, 
  Cpu, HardDrive, Clock, Zap, Film, Wand2, Edit3, ArrowLeft, Users,
  Box, Flame, Wind, Droplets, Camera, ChevronRight, Layers, Music, Volume2,
  Palette, Monitor, Tv, Clapperboard
} from 'lucide-react';
import { toast } from 'sonner';
import { useWorkflow } from '@/contexts/WorkflowContext';
import { WorkflowBar, NextStepButton } from '@/components/WorkflowBar';
import axios from 'axios';

const API = process.env.REACT_APP_BACKEND_URL;

// Maps internal engine keys to generic user-facing layer labels (v4.0 architecture).
// Underlying engine names (LTX, WAN, Blender, etc.) are intentionally hidden from the UI.
const LAYER_LABELS = {
  'ltx-studio': { name: 'Cinematic Video Layer', tag: 'Text/Image to Video', color: 'blue' },
  'wan-2.2': { name: 'Image-to-Video Layer', tag: 'Start/End Frame', color: 'cyan' },
  'wan': { name: 'Image-to-Video Layer', tag: 'Start/End Frame', color: 'cyan' },
  'unianimate-dit': { name: 'Performance Animation', tag: 'Pose-Driven', color: 'pink' },
  'unianimate': { name: 'Performance Animation', tag: 'Pose-Driven', color: 'pink' },
  'holocine': { name: 'Multi-Shot Narrative', tag: 'Cinematic Planning', color: 'indigo' },
  'skyreels': { name: 'Facial Performance', tag: 'Expressions & Motion', color: 'purple' },
  'ovi': { name: 'Audio-Driven Sync', tag: 'Timing Authority', color: 'green' },
  'stable-video-infinite': { name: 'Infinite Length Generator', tag: 'Looping Output', color: 'red' },
  'mocha': { name: 'Character Replacement', tag: 'Identity Transfer', color: 'yellow' },
  'framepack': { name: 'Frame Prediction', tag: 'Temporal Foundation', color: 'orange' },
  'lynx': { name: 'Identity Preservation', tag: 'Identity Lock', color: 'teal' },
  'lucy-edit': { name: 'Video Editor', tag: 'Edit & Refine', color: 'rose' }
};

const getLayerLabel = (modelKey) => LAYER_LABELS[modelKey] || { name: 'Generation Layer', tag: '', color: 'blue' };

const VideoGenPanel = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const projectIdFromUrl = searchParams.get('project');
  
  const { currentWorkflow, loadWorkflow, addAsset, assets } = useWorkflow();
  
  const [models, setModels] = useState([]);
  const [loading, setLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState('ltx-studio');
  const [jobStatus, setJobStatus] = useState(null);
  
  // Blender integration states
  const [blenderFlags, setBlenderFlags] = useState({
    physical_simulation: false,
    complex_camera_path: false,
    asset_3d_required: false,
    volumetric_lighting: false,
    destruction: false,
    rigid_body: false,
    cloth: false,
    fluid: false,
    requires_spatial_consistency: false,
    multi_angle_shot: false,
    vfx_heavy: false
  });
  const [pipelineInfo, setPipelineInfo] = useState(null);
  const [showBlenderOptions, setShowBlenderOptions] = useState(false);
  
  // HeartMuLa AI Music states
  const [showMusicOptions, setShowMusicOptions] = useState(false);
  const [musicEnabled, setMusicEnabled] = useState(false);
  const [musicGenre, setMusicGenre] = useState('cinematic');
  const [musicMood, setMusicMood] = useState('dramatic');
  const [musicTempo, setMusicTempo] = useState(120);
  const [musicVocalType, setMusicVocalType] = useState('instrumental');
  const [musicLyrics, setMusicLyrics] = useState('');
  const [musicGenerating, setMusicGenerating] = useState(false);
  const [generatedMusic, setGeneratedMusic] = useState(null);
  
  // OmniRender states
  const [showOmniRender, setShowOmniRender] = useState(false);
  const [omniRenderEnabled, setOmniRenderEnabled] = useState(false);
  const [omniRenderTier, setOmniRenderTier] = useState('creator_lite');
  const [omniRenderStyle, setOmniRenderStyle] = useState('adaptive');
  const [animeInspiration, setAnimeInspiration] = useState('');
  const [liveActionInspiration, setLiveActionInspiration] = useState('');
  const [omniRenderSamples, setOmniRenderSamples] = useState(128);
  const [omniRenderJob, setOmniRenderJob] = useState(null);
  const [omniRendering, setOmniRendering] = useState(false);
  
  // Common states
  const [prompt, setPrompt] = useState('');
  const [negativePrompt, setNegativePrompt] = useState('');
  const [resolution, setResolution] = useState('720p');
  const [fps, setFps] = useState(24);
  const [numFrames, setNumFrames] = useState(121);
  const [guidanceScale, setGuidanceScale] = useState(7.5);
  const [numSteps, setNumSteps] = useState(25);
  const [seed, setSeed] = useState('');
  
  // Model-specific states
  const [imageUrl, setImageUrl] = useState('');
  const [endImageUrl, setEndImageUrl] = useState('');
  const [audioUrl, setAudioUrl] = useState('');
  const [sourceVideoUrl, setSourceVideoUrl] = useState('');
  const [sourceMaskUrl, setSourceMaskUrl] = useState('');
  const [referenceImageUrl, setReferenceImageUrl] = useState('');
  const [referenceImage2Url, setReferenceImage2Url] = useState('');
  const [poseSequenceUrl, setPoseSequenceUrl] = useState('');
  const [audioDriven, setAudioDriven] = useState(false);
  const [numShots, setNumShots] = useState(4);
  const [shotDuration, setShotDuration] = useState(3.0);
  const [cameraMovement, setCameraMovement] = useState(true);
  const [facialExpression, setFacialExpression] = useState('');
  const [headMotion, setHeadMotion] = useState('');
  const [syncQuality, setSyncQuality] = useState('high');
  const [loopSeamlessly, setLoopSeamlessly] = useState(true);
  const [motionIntensity, setMotionIntensity] = useState('medium');
  const [identityStrength, setIdentityStrength] = useState(0.8);
  const [editType, setEditType] = useState('change');
  const [editStrength, setEditStrength] = useState(0.75);
  const [style, setStyle] = useState('cinematic');

  useEffect(() => {
    fetchModels();
  }, []);

  useEffect(() => {
    if (projectIdFromUrl) {
      loadWorkflow(projectIdFromUrl);
    }
  }, [projectIdFromUrl, loadWorkflow]);

  // Check pipeline when Blender flags change
  useEffect(() => {
    const anyFlagActive = Object.values(blenderFlags).some(v => v);
    if (anyFlagActive) {
      checkBlenderPipeline();
    } else {
      setPipelineInfo(null);
    }
  }, [blenderFlags]);

  const fetchModels = async () => {
    try {
      const res = await api.get('/videogen/models');
      setModels(res.data.models || []);
    } catch (err) {
      console.error('Failed to fetch models:', err);
      toast.error('Failed to load video generation models');
    }
  };

  const checkBlenderPipeline = async () => {
    try {
      const res = await axios.post(`${API}/api/blender/get-pipeline`, {
        ...blenderFlags,
        audio_driven: audioDriven,
        infinite_length: false
      });
      setPipelineInfo(res.data);
    } catch (err) {
      console.error('Failed to check Blender pipeline:', err);
    }
  };

  const toggleBlenderFlag = (flag) => {
    setBlenderFlags(prev => ({
      ...prev,
      [flag]: !prev[flag]
    }));
  };

  const generateMusic = async () => {
    setMusicGenerating(true);
    try {
      const res = await axios.post(`${API}/api/heartmula/generate`, {
        prompt: prompt ? `Background music for: ${prompt}` : 'Cinematic background music',
        lyrics: musicLyrics || null,
        genre: musicGenre,
        mood: musicMood,
        vocal_type: musicVocalType,
        tempo_bpm: musicTempo,
        duration: 'medium',
        sync_to_video: true,
        video_duration_seconds: (numFrames / fps)
      });
      
      if (res.data.success) {
        setGeneratedMusic(res.data);
        toast.success('Music generated successfully!');
      } else {
        toast.error('Music generation failed');
      }
    } catch (err) {
      console.error('Failed to generate music:', err);
      toast.error('Failed to generate music');
    } finally {
      setMusicGenerating(false);
    }
  };

  const submitOmniRender = async () => {
    setOmniRendering(true);
    try {
      const payload = {
        scene_id: `scene_${Date.now()}`,
        project_id: currentWorkflow?.project_id || null,
        style: omniRenderStyle,
        tier: omniRenderTier,
        anime_inspiration: omniRenderStyle === 'anime' || omniRenderStyle === 'hybrid' ? animeInspiration || null : null,
        live_action_inspiration: omniRenderStyle === 'live_action' || omniRenderStyle === 'hybrid' ? liveActionInspiration || null : null,
        resolution: resolution === '4k' ? [3840, 2160] : resolution === '1080p' ? [1920, 1080] : [1280, 720],
        fps: fps,
        samples: omniRenderSamples,
        output_format: 'exr',
        output_passes: ['beauty', 'depth', 'normal']
      };

      const res = await axios.post(`${API}/api/omnirender/render`, payload);
      
      if (res.data.success) {
        setOmniRenderJob(res.data);
        toast.success(`Render submitted! Job: ${res.data.job_id}`);
      } else {
        toast.error('Render submission failed');
      }
    } catch (err) {
      console.error('OmniRender failed:', err);
      toast.error('Failed to submit render');
    } finally {
      setOmniRendering(false);
    }
  };

  const getModelInfo = () => {
    return models.find(m => m.name.toLowerCase().replace(/\s+/g, '-').includes(selectedModel)) || {};
  };

  const handleGenerate = async () => {
    if (!prompt && selectedModel !== 'mocha' && selectedModel !== 'ovi' && selectedModel !== 'lucy-edit') {
      toast.error('Please enter a prompt');
      return;
    }

    setLoading(true);
    setJobStatus(null);

    try {
      let endpoint = '';
      let payload = {};

      switch (selectedModel) {
        case 'ltx-studio':
          endpoint = '/videogen/ltx-studio';
          payload = {
            prompt,
            negative_prompt: negativePrompt,
            image_url: imageUrl || null,
            num_frames: parseInt(numFrames),
            resolution,
            fps: parseInt(fps),
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'wan':
          endpoint = '/videogen/wan';
          payload = {
            prompt,
            negative_prompt: negativePrompt,
            image_url: imageUrl || null,
            end_image_url: endImageUrl || null,
            num_frames: parseInt(numFrames),
            resolution,
            fps: parseInt(fps),
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            audio_driven: audioDriven,
            audio_url: audioDriven ? audioUrl : null,
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'unianimate':
          endpoint = '/videogen/unianimate';
          payload = {
            prompt,
            reference_image_url: referenceImageUrl,
            pose_sequence_url: poseSequenceUrl || null,
            num_frames: parseInt(numFrames),
            resolution,
            fps: parseInt(fps),
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'holocine':
          endpoint = '/videogen/holocine';
          payload = {
            prompt,
            negative_prompt: negativePrompt,
            num_shots: parseInt(numShots),
            shot_duration: parseFloat(shotDuration),
            resolution,
            style,
            camera_movement: cameraMovement,
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'skyreels':
          endpoint = '/videogen/skyreels';
          payload = {
            prompt,
            reference_image_url: referenceImageUrl,
            num_frames: parseInt(numFrames),
            resolution,
            fps: parseInt(fps),
            facial_expression: facialExpression || null,
            head_motion: headMotion || null,
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'ovi':
          endpoint = '/videogen/ovi';
          payload = {
            audio_url: audioUrl,
            reference_image_url: referenceImageUrl || null,
            prompt: prompt || null,
            resolution,
            fps: parseInt(fps),
            sync_quality: syncQuality,
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'stable-video-infinite':
          endpoint = '/videogen/stable-video-infinite';
          payload = {
            prompt,
            initial_image_url: imageUrl || null,
            num_frames: parseInt(numFrames),
            resolution,
            fps: parseInt(fps),
            loop_seamlessly: loopSeamlessly,
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'mocha':
          endpoint = '/videogen/mocha';
          payload = {
            source_video_url: sourceVideoUrl,
            source_mask_url: sourceMaskUrl,
            reference_image_1_url: referenceImageUrl,
            reference_image_2_url: referenceImage2Url || null,
            prompt: prompt || null,
            num_inference_steps: parseInt(numSteps),
            guidance_scale: parseFloat(guidanceScale),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'framepack':
          endpoint = '/videogen/framepack';
          payload = {
            input_image_url: imageUrl,
            prompt,
            num_frames: parseInt(numFrames),
            resolution,
            fps: parseInt(fps),
            motion_intensity: motionIntensity,
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'lynx':
          endpoint = '/videogen/lynx';
          payload = {
            prompt,
            reference_image_url: referenceImageUrl,
            negative_prompt: negativePrompt,
            num_frames: parseInt(numFrames),
            resolution,
            fps: parseInt(fps),
            identity_strength: parseFloat(identityStrength),
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        case 'lucy-edit':
          endpoint = '/videogen/lucy-edit';
          payload = {
            source_video_url: sourceVideoUrl,
            edit_prompt: prompt,
            edit_type: editType,
            strength: parseFloat(editStrength),
            guidance_scale: parseFloat(guidanceScale),
            num_inference_steps: parseInt(numSteps),
            seed: seed ? parseInt(seed) : null
          };
          break;

        default:
          toast.error('Unknown model selected');
          setLoading(false);
          return;
      }

      const res = await api.post(endpoint, payload);
      setJobStatus(res.data);
      toast.success(res.data.message || 'Video generation started!');
      
      // Poll for status if job was queued
      if (res.data.job_id) {
        pollJobStatus(res.data.job_id);
      }
    } catch (err) {
      console.error('Generation failed:', err);
      toast.error(err.response?.data?.detail || 'Failed to start video generation');
    } finally {
      setLoading(false);
    }
  };

  const pollJobStatus = async (jobId) => {
    const interval = setInterval(async () => {
      try {
        const res = await api.get(`/videogen/status/${jobId}`);
        setJobStatus(res.data);
        
        if (res.data.status === 'completed' || res.data.status === 'failed') {
          clearInterval(interval);
          if (res.data.status === 'completed') {
            toast.success('Video generation completed!');
          } else {
            toast.error(res.data.error_message || 'Video generation failed');
          }
        }
      } catch (err) {
        console.error('Status poll failed:', err);
        clearInterval(interval);
      }
    }, 3000);
  };

  const renderModelSpecificFields = () => {
    const modelInfo = getModelInfo();

    switch (selectedModel) {
      case 'ltx-studio':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="imageUrl">Initial Image URL (Optional)</Label>
              <Input
                id="imageUrl"
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
                placeholder="https://example.com/image.jpg"
              />
              <p className="text-sm text-gray-500 mt-1">Leave empty for text-to-video</p>
            </div>
            <div>
              <Label htmlFor="resolution">Resolution</Label>
              <Select value={resolution} onValueChange={setResolution}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="480p">480p</SelectItem>
                  <SelectItem value="720p">720p</SelectItem>
                  <SelectItem value="1080p">1080p</SelectItem>
                  <SelectItem value="4K">4K</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        );

      case 'wan':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="imageUrl">Start Image URL (Optional)</Label>
              <Input
                id="imageUrl"
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
                placeholder="https://example.com/start.jpg"
              />
            </div>
            <div>
              <Label htmlFor="endImageUrl">End Image URL (Optional)</Label>
              <Input
                id="endImageUrl"
                value={endImageUrl}
                onChange={(e) => setEndImageUrl(e.target.value)}
                placeholder="https://example.com/end.jpg"
              />
            </div>
            <div className="flex items-center space-x-2">
              <input
                type="checkbox"
                id="audioDriven"
                checked={audioDriven}
                onChange={(e) => setAudioDriven(e.target.checked)}
                className="rounded"
              />
              <Label htmlFor="audioDriven">Audio-Driven Sync</Label>
            </div>
            {audioDriven && (
              <div>
                <Label htmlFor="audioUrl">Audio File URL</Label>
                <Input
                  id="audioUrl"
                  value={audioUrl}
                  onChange={(e) => setAudioUrl(e.target.value)}
                  placeholder="https://example.com/audio.mp3"
                />
              </div>
            )}
          </div>
        );

      case 'unianimate':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="referenceImageUrl">Reference Image URL *</Label>
              <Input
                id="referenceImageUrl"
                value={referenceImageUrl}
                onChange={(e) => setReferenceImageUrl(e.target.value)}
                placeholder="https://example.com/person.jpg"
                required
              />
              <p className="text-sm text-gray-500 mt-1">Image of the person to animate</p>
            </div>
            <div>
              <Label htmlFor="poseSequenceUrl">Pose Sequence URL (Optional)</Label>
              <Input
                id="poseSequenceUrl"
                value={poseSequenceUrl}
                onChange={(e) => setPoseSequenceUrl(e.target.value)}
                placeholder="https://example.com/poses.json"
              />
              <p className="text-sm text-gray-500 mt-1">JSON file with pose keypoints</p>
            </div>
          </div>
        );

      case 'holocine':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="numShots">Number of Shots</Label>
              <Input
                type="number"
                id="numShots"
                value={numShots}
                onChange={(e) => setNumShots(e.target.value)}
                min="1"
                max="8"
              />
            </div>
            <div>
              <Label htmlFor="shotDuration">Shot Duration (seconds)</Label>
              <Input
                type="number"
                step="0.5"
                id="shotDuration"
                value={shotDuration}
                onChange={(e) => setShotDuration(e.target.value)}
                min="1.0"
                max="10.0"
              />
            </div>
            <div>
              <Label htmlFor="style">Style</Label>
              <Select value={style} onValueChange={setStyle}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="cinematic">Cinematic</SelectItem>
                  <SelectItem value="documentary">Documentary</SelectItem>
                  <SelectItem value="animation">Animation</SelectItem>
                  <SelectItem value="action">Action</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="flex items-center space-x-2">
              <input
                type="checkbox"
                id="cameraMovement"
                checked={cameraMovement}
                onChange={(e) => setCameraMovement(e.target.checked)}
                className="rounded"
              />
              <Label htmlFor="cameraMovement">Enable Camera Movement</Label>
            </div>
          </div>
        );

      case 'skyreels':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="referenceImageUrl">Reference Image URL *</Label>
              <Input
                id="referenceImageUrl"
                value={referenceImageUrl}
                onChange={(e) => setReferenceImageUrl(e.target.value)}
                placeholder="https://example.com/person.jpg"
                required
              />
            </div>
            <div>
              <Label htmlFor="facialExpression">Facial Expression (Optional)</Label>
              <Input
                id="facialExpression"
                value={facialExpression}
                onChange={(e) => setFacialExpression(e.target.value)}
                placeholder="smiling, surprised, angry, etc."
              />
              <p className="text-sm text-gray-500 mt-1">33 expressions available</p>
            </div>
            <div>
              <Label htmlFor="headMotion">Head Motion (Optional)</Label>
              <Input
                id="headMotion"
                value={headMotion}
                onChange={(e) => setHeadMotion(e.target.value)}
                placeholder="nodding, shaking, tilting, etc."
              />
            </div>
          </div>
        );

      case 'ovi':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="audioUrl">Audio File URL *</Label>
              <Input
                id="audioUrl"
                value={audioUrl}
                onChange={(e) => setAudioUrl(e.target.value)}
                placeholder="https://example.com/audio.mp3"
                required
              />
            </div>
            <div>
              <Label htmlFor="referenceImageUrl">Reference Image URL (Optional)</Label>
              <Input
                id="referenceImageUrl"
                value={referenceImageUrl}
                onChange={(e) => setReferenceImageUrl(e.target.value)}
                placeholder="https://example.com/person.jpg"
              />
            </div>
            <div>
              <Label htmlFor="syncQuality">Sync Quality</Label>
              <Select value={syncQuality} onValueChange={setSyncQuality}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="low">Low (Fast)</SelectItem>
                  <SelectItem value="medium">Medium</SelectItem>
                  <SelectItem value="high">High (Best)</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        );

      case 'stable-video-infinite':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="imageUrl">Initial Image URL (Optional)</Label>
              <Input
                id="imageUrl"
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
                placeholder="https://example.com/image.jpg"
              />
            </div>
            <div className="flex items-center space-x-2">
              <input
                type="checkbox"
                id="loopSeamlessly"
                checked={loopSeamlessly}
                onChange={(e) => setLoopSeamlessly(e.target.checked)}
                className="rounded"
              />
              <Label htmlFor="loopSeamlessly">Loop Seamlessly</Label>
            </div>
            <p className="text-sm text-gray-500">
              Generates infinite-length video using error recycling technique
            </p>
          </div>
        );

      case 'mocha':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="sourceVideoUrl">Source Video URL *</Label>
              <Input
                id="sourceVideoUrl"
                value={sourceVideoUrl}
                onChange={(e) => setSourceVideoUrl(e.target.value)}
                placeholder="https://example.com/video.mp4"
                required
              />
            </div>
            <div>
              <Label htmlFor="sourceMaskUrl">Source Mask URL *</Label>
              <Input
                id="sourceMaskUrl"
                value={sourceMaskUrl}
                onChange={(e) => setSourceMaskUrl(e.target.value)}
                placeholder="https://example.com/mask.png"
                required
              />
            </div>
            <div>
              <Label htmlFor="referenceImageUrl">Reference Image 1 *</Label>
              <Input
                id="referenceImageUrl"
                value={referenceImageUrl}
                onChange={(e) => setReferenceImageUrl(e.target.value)}
                placeholder="https://example.com/new-character.jpg"
                required
              />
            </div>
            <div>
              <Label htmlFor="referenceImage2Url">Reference Image 2 (Optional)</Label>
              <Input
                id="referenceImage2Url"
                value={referenceImage2Url}
                onChange={(e) => setReferenceImage2Url(e.target.value)}
                placeholder="https://example.com/new-character-2.jpg"
              />
            </div>
          </div>
        );

      case 'framepack':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="imageUrl">Input Image URL *</Label>
              <Input
                id="imageUrl"
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
                placeholder="https://example.com/image.jpg"
                required
              />
            </div>
            <div>
              <Label htmlFor="motionIntensity">Motion Intensity</Label>
              <Select value={motionIntensity} onValueChange={setMotionIntensity}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="low">Low</SelectItem>
                  <SelectItem value="medium">Medium</SelectItem>
                  <SelectItem value="high">High</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        );

      case 'lynx':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="referenceImageUrl">Reference Image URL *</Label>
              <Input
                id="referenceImageUrl"
                value={referenceImageUrl}
                onChange={(e) => setReferenceImageUrl(e.target.value)}
                placeholder="https://example.com/person.jpg"
                required
              />
            </div>
            <div>
              <Label htmlFor="identityStrength">Identity Strength</Label>
              <Input
                type="number"
                step="0.1"
                id="identityStrength"
                value={identityStrength}
                onChange={(e) => setIdentityStrength(e.target.value)}
                min="0.0"
                max="1.0"
              />
              <p className="text-sm text-gray-500 mt-1">0.0 = weak, 1.0 = strong identity preservation</p>
            </div>
          </div>
        );

      case 'lucy-edit':
        return (
          <div className="space-y-4">
            <div>
              <Label htmlFor="sourceVideoUrl">Source Video URL *</Label>
              <Input
                id="sourceVideoUrl"
                value={sourceVideoUrl}
                onChange={(e) => setSourceVideoUrl(e.target.value)}
                placeholder="https://example.com/video.mp4"
                required
              />
            </div>
            <div>
              <Label htmlFor="editType">Edit Type</Label>
              <Select value={editType} onValueChange={setEditType}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="change">Change</SelectItem>
                  <SelectItem value="add">Add</SelectItem>
                  <SelectItem value="replace">Replace</SelectItem>
                  <SelectItem value="transform">Transform</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label htmlFor="editStrength">Edit Strength</Label>
              <Input
                type="number"
                step="0.05"
                id="editStrength"
                value={editStrength}
                onChange={(e) => setEditStrength(e.target.value)}
                min="0.0"
                max="1.0"
              />
            </div>
          </div>
        );

      default:
        return null;
    }
  };

  const modelInfo = getModelInfo();

  return (
    <div className="container mx-auto py-8 px-4">
      {/* Workflow Progress Bar */}
      {projectIdFromUrl && <WorkflowBar projectId={projectIdFromUrl} />}
      
      {/* Back button and header */}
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
      
      {/* Show characters from workflow if available */}
      {projectIdFromUrl && assets.characters?.length > 0 && (
        <Card className="mb-6 border-purple-500/30 bg-gradient-to-br from-purple-950/20 to-pink-950/20">
          <CardHeader className="pb-2">
            <CardTitle className="text-lg flex items-center gap-2">
              <Users className="w-5 h-5 text-purple-400" />
              Characters from PictureMe
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex gap-4 overflow-x-auto pb-2">
              {assets.characters.map((char, idx) => (
                <div key={idx} className="flex-shrink-0 text-center">
                  <div className="w-16 h-16 rounded-lg bg-slate-800 overflow-hidden mb-1">
                    {char.url ? (
                      <img src={char.url} alt={char.name} className="w-full h-full object-cover" />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center">
                        <Users className="w-6 h-6 text-gray-600" />
                      </div>
                    )}
                  </div>
                  <p className="text-xs text-gray-400 truncate w-16">{char.name}</p>
                </div>
              ))}
            </div>
            <p className="text-xs text-gray-500 mt-2">Click a character to use as reference image</p>
          </CardContent>
        </Card>
      )}
      
      <div className="mb-8">
        <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
          <Sparkles className="h-10 w-10 text-blue-500" />
          <div>
            <div className="flex items-center gap-2">
              <span className="bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
                CreatorOne
              </span>
              <span className="text-2xl text-gray-400">|</span>
              <span className="text-2xl text-gray-300">Video Generation</span>
            </div>
          </div>
        </h1>
        <p className="text-gray-600 ml-14">
          <strong>Generate videos from your storyboard.</strong> Use characters from PictureMe and transform them into animated scenes.
        </p>
      </div>

      {/* About CreatorOne */}
      <Card className="mb-6 border-blue-500/30 bg-gradient-to-br from-blue-950/20 to-purple-950/20">
        <CardContent className="pt-6">
          <div className="flex items-start gap-4">
            <div className="p-3 rounded-lg bg-blue-500/10 border border-blue-500/30">
              <Video className="h-6 w-6 text-blue-400" />
            </div>
            <div>
              <h3 className="text-xl font-semibold mb-2 text-blue-100">What is CreatorOne?</h3>
              <p className="text-gray-300 leading-relaxed mb-3">
                CreatorOne is your <strong className="text-blue-200">unified hub for ALL video and animation generation</strong> in CreatorHub. 
                A cinematic director that orchestrates a full 11-layer pipeline — from script intelligence and temporal foundation to physical
                reality, motion, facial performance, audio, and final output. All processing happens locally on your AMD GPU with zero external
                API calls.
              </p>
              <div className="flex flex-wrap gap-2">
                <span className="px-3 py-1 rounded-full text-xs bg-blue-500/20 text-blue-300 border border-blue-500/30">
                  ✨ Text-to-Video
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-blue-500/20 text-blue-300 border border-blue-500/30">
                  🖼️ Image-to-Video
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-purple-500/20 text-purple-300 border border-purple-500/30">
                  🎭 33 Facial Expressions
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-green-500/20 text-green-300 border border-green-500/30">
                  🎵 Audio-Driven Animation
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-orange-500/20 text-orange-300 border border-orange-500/30">
                  ✂️ Video Editing
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-pink-500/20 text-pink-300 border border-pink-500/30">
                  🕺 Pose Animation
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-yellow-500/20 text-yellow-300 border border-yellow-500/30">
                  👤 Character Transfer
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                  🎬 Multi-Shot Narratives
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-red-500/20 text-red-300 border border-red-500/30">
                  ♾️ Infinite Length
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-teal-500/20 text-teal-300 border border-teal-500/30">
                  🎯 4K Resolution
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">
                  🔒 100% Local & Open-Source
                </span>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Physical Reality Engine */}
      <Card className="mb-6 border-orange-500/30 bg-gradient-to-br from-orange-950/10 to-slate-900">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Box className="h-5 w-5 text-orange-500" />
              <CardTitle className="text-orange-100">Physical Reality Engine</CardTitle>
              <Badge className="bg-orange-500/20 text-orange-300 border-orange-500/30">
                Deterministic Execution
              </Badge>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowBlenderOptions(!showBlenderOptions)}
              className="text-orange-400 hover:text-orange-300"
              data-testid="physical-reality-toggle"
            >
              {showBlenderOptions ? 'Hide Options' : 'Show Options'}
            </Button>
          </div>
          <CardDescription className="text-gray-400">
            Enable 3D execution for physics, complex cameras, and volumetric effects. Routes to the geometry & physics layer for structured scene execution.
          </CardDescription>
        </CardHeader>
        
        {showBlenderOptions && (
          <CardContent>
            {/* Trigger Flags */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
              {[
                { key: 'physical_simulation', label: 'Physics Simulation', icon: Zap },
                { key: 'rigid_body', label: 'Rigid Body', icon: Box },
                { key: 'cloth', label: 'Cloth Simulation', icon: Wind },
                { key: 'fluid', label: 'Fluid Simulation', icon: Droplets },
                { key: 'destruction', label: 'Destruction FX', icon: Flame },
                { key: 'complex_camera_path', label: 'Complex Camera', icon: Camera },
                { key: 'volumetric_lighting', label: 'Volumetric Light', icon: Sparkles },
                { key: 'multi_angle_shot', label: 'Multi-Angle Shot', icon: Layers },
                { key: 'vfx_heavy', label: 'VFX Heavy', icon: Film },
                { key: 'asset_3d_required', label: '3D Assets', icon: Box },
                { key: 'requires_spatial_consistency', label: 'Spatial Consistency', icon: Layers },
              ].map(({ key, label, icon: Icon }) => (
                <div
                  key={key}
                  onClick={() => toggleBlenderFlag(key)}
                  className={`flex items-center gap-3 p-3 rounded-lg cursor-pointer transition-all ${
                    blenderFlags[key]
                      ? 'bg-orange-500/20 border border-orange-500/50'
                      : 'bg-slate-800/50 border border-slate-700/50 hover:border-slate-600'
                  }`}
                >
                  <Icon className={`w-4 h-4 ${blenderFlags[key] ? 'text-orange-400' : 'text-gray-500'}`} />
                  <span className={`text-sm ${blenderFlags[key] ? 'text-orange-300' : 'text-gray-400'}`}>
                    {label}
                  </span>
                </div>
              ))}
            </div>

            {/* Pipeline Visualization */}
            {pipelineInfo && (
              <div className="mt-4 p-4 bg-slate-800/50 rounded-lg border border-orange-500/20">
                <h4 className="text-sm font-semibold text-orange-300 mb-3 flex items-center gap-2">
                  <Layers className="w-4 h-4" />
                  Rendering Pipeline
                </h4>
                
                {/* Pipeline Stages — engine names hidden, generic role labels only */}
                <div className="flex items-center gap-2 overflow-x-auto pb-2">
                  {pipelineInfo.stages?.map((stage, idx) => (
                    <div key={idx} className="flex items-center">
                      <div className={`px-3 py-2 rounded-lg text-xs font-medium whitespace-nowrap ${
                        stage.engine === 'blender'
                          ? 'bg-orange-500/30 text-orange-300 border border-orange-500/50'
                          : 'bg-slate-700/50 text-gray-300 border border-slate-600/50'
                      }`}>
                        <div className="text-[11px] capitalize">{(stage.role || 'Layer').replace(/_/g, ' ')}</div>
                      </div>
                      {idx < pipelineInfo.stages.length - 1 && (
                        <ChevronRight className="w-4 h-4 text-gray-600 mx-1" />
                      )}
                    </div>
                  ))}
                </div>

                {/* Capabilities */}
                {pipelineInfo.uses_blender && (
                  <div className="mt-3 pt-3 border-t border-slate-700/50">
                    <div className="text-xs text-gray-400 mb-2">Layer Capabilities:</div>
                    <div className="flex flex-wrap gap-2">
                      {pipelineInfo.blender_capabilities?.map((cap, idx) => (
                        <Badge key={idx} className="bg-orange-500/10 text-orange-400 border-orange-500/30 text-xs">
                          {cap.replace(/_/g, ' ')}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                <p className="text-xs text-gray-500 mt-3">
                  {pipelineInfo.routing_reason}
                </p>
              </div>
            )}

            {/* Execution Rules — generic, no engine names */}
            <div className="mt-4 p-3 bg-slate-900/50 rounded-lg border border-slate-700/50">
              <h4 className="text-xs font-semibold text-gray-400 mb-2">Physical Reality Execution Rules:</h4>
              <ul className="text-xs text-gray-500 space-y-1">
                <li>• <span className="text-orange-400">Rule 1:</span> The physics layer never starts a scene — the temporal layer always opens</li>
                <li>• <span className="text-orange-400">Rule 2:</span> Cannot override visual layers — must match their tone</li>
                <li>• <span className="text-orange-400">Rule 3:</span> Deterministic — same input always produces the same output</li>
                <li>• <span className="text-orange-400">Rule 4:</span> Identity is owned by the identity layer, not the physics layer</li>
              </ul>
            </div>
          </CardContent>
        )}
      </Card>

      {/* HeartMuLa AI Music Generation */}
      <Card className="mb-6 border-purple-500/30 bg-gradient-to-br from-purple-950/10 to-slate-900" data-testid="heartmula-card">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Music className="h-5 w-5 text-purple-500" />
              <CardTitle className="text-purple-100">HeartMuLa AI Music</CardTitle>
              <Badge className="bg-purple-500/20 text-purple-300 border-purple-500/30">
                Open Source
              </Badge>
            </div>
            <div className="flex items-center gap-2">
              <Switch
                checked={musicEnabled}
                onCheckedChange={setMusicEnabled}
                data-testid="music-toggle"
              />
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowMusicOptions(!showMusicOptions)}
                className="text-purple-400 hover:text-purple-300"
              >
                {showMusicOptions ? 'Hide' : 'Options'}
              </Button>
            </div>
          </div>
          <CardDescription className="text-gray-400">
            Generate AI music and soundtracks for your videos. HeartMuLa creates studio-quality songs up to 6 minutes.
          </CardDescription>
        </CardHeader>
        
        {showMusicOptions && (
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
              <div>
                <Label className="text-xs text-gray-400">Genre</Label>
                <Select value={musicGenre} onValueChange={setMusicGenre}>
                  <SelectTrigger className="bg-slate-800 border-slate-700" data-testid="music-genre">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="cinematic">Cinematic</SelectItem>
                    <SelectItem value="electronic">Electronic</SelectItem>
                    <SelectItem value="orchestral">Orchestral</SelectItem>
                    <SelectItem value="ambient">Ambient</SelectItem>
                    <SelectItem value="pop">Pop</SelectItem>
                    <SelectItem value="rock">Rock</SelectItem>
                    <SelectItem value="jazz">Jazz</SelectItem>
                    <SelectItem value="lo-fi">Lo-Fi</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs text-gray-400">Mood</Label>
                <Select value={musicMood} onValueChange={setMusicMood}>
                  <SelectTrigger className="bg-slate-800 border-slate-700" data-testid="music-mood">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="dramatic">Dramatic</SelectItem>
                    <SelectItem value="epic">Epic</SelectItem>
                    <SelectItem value="energetic">Energetic</SelectItem>
                    <SelectItem value="calm">Calm</SelectItem>
                    <SelectItem value="mysterious">Mysterious</SelectItem>
                    <SelectItem value="romantic">Romantic</SelectItem>
                    <SelectItem value="tense">Tense</SelectItem>
                    <SelectItem value="happy">Happy</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs text-gray-400">Vocals</Label>
                <Select value={musicVocalType} onValueChange={setMusicVocalType}>
                  <SelectTrigger className="bg-slate-800 border-slate-700" data-testid="music-vocals">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="instrumental">Instrumental</SelectItem>
                    <SelectItem value="male vocals">Male Vocals</SelectItem>
                    <SelectItem value="female vocals">Female Vocals</SelectItem>
                    <SelectItem value="choir">Choir</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs text-gray-400">Tempo (BPM)</Label>
                <Input
                  type="number"
                  min={60}
                  max={200}
                  value={musicTempo}
                  onChange={(e) => setMusicTempo(parseInt(e.target.value) || 120)}
                  className="bg-slate-800 border-slate-700"
                  data-testid="music-tempo"
                />
              </div>
            </div>

            {musicVocalType !== 'instrumental' && (
              <div className="mb-4">
                <Label className="text-xs text-gray-400">Lyrics (Optional)</Label>
                <Textarea
                  value={musicLyrics}
                  onChange={(e) => setMusicLyrics(e.target.value)}
                  placeholder="[Verse]\nYour lyrics here...\n\n[Chorus]\nChorus lyrics..."
                  className="bg-slate-800 border-slate-700 min-h-[80px]"
                  data-testid="music-lyrics"
                />
              </div>
            )}

            <div className="flex items-center gap-4">
              <Button
                onClick={generateMusic}
                disabled={musicGenerating}
                className="bg-purple-600 hover:bg-purple-700"
                data-testid="generate-music-btn"
              >
                {musicGenerating ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Generating...</>
                ) : (
                  <><Music className="w-4 h-4 mr-2" /> Generate Music</>
                )}
              </Button>
              
              {generatedMusic && (
                <div className="flex items-center gap-2 text-sm text-green-400">
                  <Volume2 className="w-4 h-4" />
                  <span>Music ready: {generatedMusic.duration_seconds}s</span>
                </div>
              )}
            </div>

            {/* Capabilities */}
            <div className="mt-4 p-3 bg-slate-900/50 rounded-lg border border-slate-700/50">
              <h4 className="text-xs font-semibold text-gray-400 mb-2">Soundtrack Capabilities:</h4>
              <ul className="text-xs text-gray-500 space-y-1">
                <li>• <span className="text-purple-400">Full songs:</span> Up to 6 minutes with intros, verses, choruses, bridges</li>
                <li>• <span className="text-purple-400">Multilingual:</span> English, Chinese, Japanese, Korean, Spanish lyrics</li>
                <li>• <span className="text-purple-400">Studio quality:</span> 44.1kHz WAV output, royalty-free</li>
                <li>• <span className="text-purple-400">Pipeline:</span> Runs in parallel with the visual generation layers</li>
              </ul>
            </div>
          </CardContent>
        )}
      </Card>

      {/* OmniRender Dual-Style Fusion Engine */}
      <Card className="mb-6 border-gradient-to-r from-pink-500/30 via-purple-500/30 to-blue-500/30 bg-gradient-to-br from-pink-950/10 via-purple-950/10 to-blue-950/10" data-testid="omnirender-card">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Clapperboard className="h-5 w-5 text-pink-500" />
              <CardTitle className="text-transparent bg-clip-text bg-gradient-to-r from-pink-400 via-purple-400 to-blue-400">
                OmniRender Engine
              </CardTitle>
              <Badge className={`${omniRenderTier === 'owner_full' ? 'bg-yellow-500/20 text-yellow-300 border-yellow-500/30' : 'bg-blue-500/20 text-blue-300 border-blue-500/30'}`}>
                {omniRenderTier === 'owner_full' ? 'Owner Full' : 'Creator Lite'}
              </Badge>
            </div>
            <div className="flex items-center gap-2">
              <Switch
                checked={omniRenderEnabled}
                onCheckedChange={setOmniRenderEnabled}
                data-testid="omnirender-toggle"
              />
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowOmniRender(!showOmniRender)}
                className="text-purple-400 hover:text-purple-300"
              >
                {showOmniRender ? 'Hide' : 'Options'}
              </Button>
            </div>
          </div>
          <CardDescription className="text-gray-400">
            Dual-style fusion rendering: Anime (Ghibli, Ufotable, Trigger) + Live-Action (A24, Marvel, Legendary)
          </CardDescription>
        </CardHeader>
        
        {showOmniRender && (
          <CardContent>
            <div className="space-y-4">
              {/* Tier Selection */}
              <div className="grid grid-cols-2 gap-3">
                <button
                  onClick={() => setOmniRenderTier('creator_lite')}
                  className={`p-4 rounded-lg border transition-all text-left ${
                    omniRenderTier === 'creator_lite'
                      ? 'border-blue-500 bg-blue-500/20 text-white'
                      : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-blue-500/50'
                  }`}
                  data-testid="tier-creator"
                >
                  <div className="flex items-center gap-2 mb-1">
                    <Monitor className="w-4 h-4 text-blue-400" />
                    <span className="font-semibold">Creator Lite</span>
                  </div>
                  <p className="text-xs text-gray-500">4 anime + 4 live-action layers, optimized speed</p>
                </button>
                <button
                  onClick={() => setOmniRenderTier('owner_full')}
                  className={`p-4 rounded-lg border transition-all text-left ${
                    omniRenderTier === 'owner_full'
                      ? 'border-yellow-500 bg-yellow-500/20 text-white'
                      : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-yellow-500/50'
                  }`}
                  data-testid="tier-owner"
                >
                  <div className="flex items-center gap-2 mb-1">
                    <Tv className="w-4 h-4 text-yellow-400" />
                    <span className="font-semibold">Owner Full</span>
                  </div>
                  <p className="text-xs text-gray-500">6 anime + 7 live-action layers, full infrastructure</p>
                </button>
              </div>

              {/* Style Selection */}
              <div>
                <Label className="text-sm text-gray-400 mb-2 block">Render Style</Label>
                <div className="grid grid-cols-4 gap-2">
                  {[
                    { id: 'adaptive', label: 'Adaptive', icon: Sparkles },
                    { id: 'anime', label: 'Anime', icon: Palette },
                    { id: 'live_action', label: 'Live-Action', icon: Film },
                    { id: 'hybrid', label: 'Hybrid', icon: Layers }
                  ].map((s) => {
                    const Icon = s.icon;
                    return (
                      <button
                        key={s.id}
                        onClick={() => setOmniRenderStyle(s.id)}
                        className={`p-2 rounded-lg border text-center transition-all ${
                          omniRenderStyle === s.id
                            ? 'border-purple-500 bg-purple-500/20 text-white'
                            : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-purple-500/50'
                        }`}
                        data-testid={`style-${s.id}`}
                      >
                        <Icon className="w-4 h-4 mx-auto mb-1" />
                        <span className="text-xs">{s.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Inspirations */}
              <div className="grid grid-cols-2 gap-4">
                {(omniRenderStyle === 'anime' || omniRenderStyle === 'hybrid' || omniRenderStyle === 'adaptive') && (
                  <div>
                    <Label className="text-xs text-gray-400 mb-1 block">Anime Inspiration</Label>
                    <Select value={animeInspiration} onValueChange={setAnimeInspiration}>
                      <SelectTrigger className="bg-gray-800 border-gray-700" data-testid="anime-inspiration">
                        <SelectValue placeholder="Select studio style" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="ghibli">Ghibli (Hand-painted)</SelectItem>
                        <SelectItem value="ufotable">Ufotable (Cinematic FX)</SelectItem>
                        <SelectItem value="trigger">Trigger (Bold, Explosive)</SelectItem>
                        <SelectItem value="mappa">MAPPA (Selective Realism)</SelectItem>
                        <SelectItem value="bones">Bones (Motion Clarity)</SelectItem>
                        <SelectItem value="kyoto">Kyoto Animation (Emotional)</SelectItem>
                        <SelectItem value="wit">Wit Studio (Atmospheric)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                )}
                {(omniRenderStyle === 'live_action' || omniRenderStyle === 'hybrid' || omniRenderStyle === 'adaptive') && (
                  <div>
                    <Label className="text-xs text-gray-400 mb-1 block">Live-Action Inspiration</Label>
                    <Select value={liveActionInspiration} onValueChange={setLiveActionInspiration}>
                      <SelectTrigger className="bg-gray-800 border-gray-700" data-testid="liveaction-inspiration">
                        <SelectValue placeholder="Select studio style" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="a24">A24 (Intimate, Artistic)</SelectItem>
                        <SelectItem value="marvel">Marvel (Clean VFX)</SelectItem>
                        <SelectItem value="legendary">Legendary (Epic Scale)</SelectItem>
                        <SelectItem value="warner">Warner Bros. (Dark, Dramatic)</SelectItem>
                        <SelectItem value="lucasfilm">Lucasfilm (Virtual Production)</SelectItem>
                        <SelectItem value="paramount">Paramount (Classic Depth)</SelectItem>
                        <SelectItem value="blumhouse">Blumhouse (Horror-Ready)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                )}
              </div>

              {/* Samples */}
              <div>
                <Label className="text-xs text-gray-400 mb-1 block">
                  Render Samples: {omniRenderSamples}
                  <span className="text-gray-500 ml-2">
                    (Max: {omniRenderTier === 'owner_full' ? '4096' : '512'})
                  </span>
                </Label>
                <input
                  type="range"
                  min={32}
                  max={omniRenderTier === 'owner_full' ? 4096 : 512}
                  step={32}
                  value={omniRenderSamples}
                  onChange={(e) => setOmniRenderSamples(parseInt(e.target.value))}
                  className="w-full accent-purple-500"
                  data-testid="render-samples"
                />
              </div>

              {/* Submit Render */}
              <Button
                onClick={submitOmniRender}
                disabled={omniRendering || !omniRenderEnabled}
                className="w-full bg-gradient-to-r from-pink-600 via-purple-600 to-blue-600 hover:from-pink-700 hover:via-purple-700 hover:to-blue-700"
                data-testid="submit-render-btn"
              >
                {omniRendering ? (
                  <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Submitting...</>
                ) : (
                  <><Clapperboard className="w-4 h-4 mr-2" /> Submit to OmniRender</>
                )}
              </Button>

              {/* Job Status */}
              {omniRenderJob && (
                <div className="mt-3 p-3 bg-green-900/20 border border-green-500/30 rounded-lg">
                  <div className="flex items-center gap-2 text-green-400 mb-2">
                    <Play className="w-4 h-4" />
                    <span className="font-medium">Render Job Submitted</span>
                  </div>
                  <div className="text-sm text-gray-400 space-y-1">
                    <p>Job ID: <span className="text-white font-mono">{omniRenderJob.job_id}</span></p>
                    <p>Tier: <span className="text-white">{omniRenderJob.tier}</span></p>
                    <p>Est. Time: <span className="text-white">{Math.round(omniRenderJob.estimated_time_seconds)}s</span></p>
                  </div>
                </div>
              )}

              {/* Info — generic, no engine names */}
              <div className="p-3 bg-gray-900/50 rounded-lg border border-gray-700/50">
                <h4 className="text-xs font-semibold text-gray-400 mb-2">OmniRender Pipeline:</h4>
                <ul className="text-xs text-gray-500 space-y-1">
                  <li>• <span className="text-pink-400">Anime:</span> Painted Reality → Lighting → Detail → FX → Motion → Stylization</li>
                  <li>• <span className="text-blue-400">Live-Action:</span> Natural Lighting → Depth → VFX → Scale → Mood → Virtual Production</li>
                  <li>• <span className="text-purple-400">Infrastructure:</span> Distributed render farm with cloud-native scaling</li>
                </ul>
              </div>
            </div>
          </CardContent>
        )}
      </Card>

      {/* Model Selection */}
      <Card className="mb-6">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-5 w-5" />
            Select Generation Layer
          </CardTitle>
          <CardDescription>
            Choose a generation layer for your video. Each layer specializes in a distinct part of the cinematic pipeline.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {models.map((model) => {
              const modelKey = model.name.toLowerCase().replace(/\s+/g, '-');
              const isSelected = selectedModel === modelKey;
              const label = getLayerLabel(modelKey);
              
              // Check if layer is implemented
              const implementedModels = ['ltx-studio', 'wan-2.2', 'skyreels', 'framepack', 'lucy-edit', 'unianimate-dit'];
              const isImplemented = implementedModels.includes(modelKey);
              
              return (
                <button
                  key={modelKey}
                  onClick={() => setSelectedModel(modelKey)}
                  data-testid={`layer-${modelKey}`}
                  className={`p-4 border rounded-lg text-left transition-all ${
                    isSelected 
                      ? 'border-blue-500 bg-blue-50 shadow-md' 
                      : isImplemented
                      ? 'border-green-500/30 hover:border-green-500/50 bg-green-50/30'
                      : 'border-gray-200 hover:border-gray-300'
                  }`}
                >
                  <div className="flex justify-between items-start mb-2">
                    <h3 className="font-semibold text-lg">{label.name}</h3>
                    <div className="flex gap-1">
                      {isImplemented && (
                        <Badge className="bg-green-500 text-white text-xs">
                          Active
                        </Badge>
                      )}
                      <Badge variant={model.status === 'available' ? 'default' : 'secondary'}>
                        {model.status === 'available' ? 'Ready' : 'Coming Soon'}
                      </Badge>
                    </div>
                  </div>
                  {label.tag && (
                    <p className="text-xs uppercase tracking-wide text-gray-500 mb-2">{label.tag}</p>
                  )}
                  <p className="text-sm text-gray-600 mb-3">{model.description}</p>
                  <div className="space-y-1 text-xs text-gray-500">
                    <div className="flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {model.typical_generation_time}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Generation Form */}
      {selectedModel && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Settings className="h-5 w-5" />
              Configure {getLayerLabel(selectedModel).name}
            </CardTitle>
            <CardDescription>
              Configure parameters and start generation
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-6">
              {/* Common Fields */}
              {selectedModel !== 'mocha' && selectedModel !== 'ovi' && (
                <div>
                  <Label htmlFor="prompt">Prompt *</Label>
                  <Textarea
                    id="prompt"
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder={`Describe the video you want to generate${selectedModel === 'lucy-edit' ? ' (edit instructions)' : ''}...`}
                    rows={4}
                    className="resize-none"
                  />
                </div>
              )}

              {selectedModel !== 'mocha' && selectedModel !== 'ovi' && selectedModel !== 'lucy-edit' && (
                <div>
                  <Label htmlFor="negativePrompt">Negative Prompt (Optional)</Label>
                  <Textarea
                    id="negativePrompt"
                    value={negativePrompt}
                    onChange={(e) => setNegativePrompt(e.target.value)}
                    placeholder="What to avoid in the generation..."
                    rows={2}
                    className="resize-none"
                  />
                </div>
              )}

              {/* Model-Specific Fields */}
              {renderModelSpecificFields()}

              {/* Common Generation Parameters */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {selectedModel !== 'holocine' && selectedModel !== 'mocha' && (
                  <div>
                    <Label htmlFor="numFrames">Number of Frames</Label>
                    <Input
                      type="number"
                      id="numFrames"
                      value={numFrames}
                      onChange={(e) => setNumFrames(e.target.value)}
                      min="24"
                      max="600"
                    />
                  </div>
                )}

                {selectedModel !== 'holocine' && (
                  <div>
                    <Label htmlFor="fps">FPS</Label>
                    <Input
                      type="number"
                      id="fps"
                      value={fps}
                      onChange={(e) => setFps(e.target.value)}
                      min="8"
                      max="60"
                    />
                  </div>
                )}

                <div>
                  <Label htmlFor="guidanceScale">Guidance Scale</Label>
                  <Input
                    type="number"
                    step="0.5"
                    id="guidanceScale"
                    value={guidanceScale}
                    onChange={(e) => setGuidanceScale(e.target.value)}
                    min="1.0"
                    max="20.0"
                  />
                </div>

                <div>
                  <Label htmlFor="numSteps">Inference Steps</Label>
                  <Input
                    type="number"
                    id="numSteps"
                    value={numSteps}
                    onChange={(e) => setNumSteps(e.target.value)}
                    min="10"
                    max="100"
                  />
                </div>

                <div>
                  <Label htmlFor="seed">Seed (Optional)</Label>
                  <Input
                    type="number"
                    id="seed"
                    value={seed}
                    onChange={(e) => setSeed(e.target.value)}
                    placeholder="Random if empty"
                  />
                </div>
              </div>

              {/* Generate Button */}
              <Button
                onClick={handleGenerate}
                disabled={loading}
                className="w-full"
                size="lg"
              >
                {loading ? (
                  <>
                    <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                    Generating...
                  </>
                ) : (
                  <>
                    <Play className="mr-2 h-5 w-5" />
                    Generate Video
                  </>
                )}
              </Button>

              {/* Job Status */}
              {jobStatus && (
                <Card className="bg-blue-50 border-blue-200">
                  <CardContent className="pt-4">
                    <div className="space-y-2">
                      <div className="flex justify-between items-center">
                        <span className="font-semibold">Status:</span>
                        <Badge>{jobStatus.status}</Badge>
                      </div>
                      {jobStatus.job_id && (
                        <div className="flex justify-between items-center text-sm">
                          <span>Job ID:</span>
                          <code className="text-xs bg-white px-2 py-1 rounded">{jobStatus.job_id}</code>
                        </div>
                      )}
                      {jobStatus.message && (
                        <p className="text-sm text-gray-600 mt-2">{jobStatus.message}</p>
                      )}
                      {jobStatus.video_url && (
                        <a
                          href={jobStatus.video_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-blue-600 hover:underline text-sm"
                        >
                          Download Video
                        </a>
                      )}
                    </div>
                  </CardContent>
                </Card>
              )}

              {/* AMD GPU & Open-Source Notice */}
              <Card className="bg-gradient-to-br from-green-950/30 to-blue-950/30 border-green-500/30">
                <CardContent className="pt-4">
                  <div className="flex gap-3">
                    <div className="p-2 rounded-lg bg-green-500/20 border border-green-500/30 h-fit">
                      <Cpu className="h-5 w-5 text-green-400" />
                    </div>
                    <div className="text-sm text-green-100">
                      <p className="font-semibold mb-2 text-lg text-green-200">
                        🚀 Powered by Open-Source AMD GPU + ROCm Stack
                      </p>
                      <div className="space-y-2">
                        <p className="text-green-200">
                          <strong>Why AMD GPU?</strong> Full control, open-source drivers, no vendor lock-in.
                        </p>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 mt-2">
                          <div className="p-2 bg-green-900/30 rounded border border-green-500/20">
                            <p className="font-semibold text-green-300">✓ Supported AMD GPUs:</p>
                            <ul className="text-xs mt-1 space-y-0.5 text-green-200">
                              <li>• Radeon Pro W6800</li>
                              <li>• MI250, MI300X</li>
                              <li>• RX 7900 XTX, RX 7900 XT</li>
                              <li>• All ROCm-compatible GPUs</li>
                            </ul>
                          </div>
                          <div className="p-2 bg-blue-900/30 rounded border border-blue-500/20">
                            <p className="font-semibold text-blue-300">✓ Requirements:</p>
                            <ul className="text-xs mt-1 space-y-0.5 text-blue-200">
                              <li>• ROCm 6.2+ (open-source)</li>
                              <li>• PyTorch 2.5+ with ROCm</li>
                              <li>• 24-80GB VRAM (model dependent)</li>
                              <li>• Ubuntu 22.04+ recommended</li>
                            </ul>
                          </div>
                        </div>
                        <p className="text-green-300 mt-2 italic text-xs">
                          No NVIDIA closed-source ecosystem. You control drivers, software, and updates.
                        </p>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export default VideoGenPanel;
