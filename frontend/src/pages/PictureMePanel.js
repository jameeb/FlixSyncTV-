import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { 
  Image as ImageIcon, Loader2, Sparkles, Palette, Info, Cpu
} from 'lucide-react';
import { toast } from 'sonner';

const PictureMePanel = () => {
  const { api } = useAuth();
  
  const [models, setModels] = useState([]);
  const [loading, setLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState('nano-banana');
  const [result, setResult] = useState(null);
  
  // Common states
  const [prompt, setPrompt] = useState('');
  const [negativePrompt, setNegativePrompt] = useState('low quality, blurry, distorted');
  const [width, setWidth] = useState(1024);
  const [height, setHeight] = useState(1024);
  const [guidanceScale, setGuidanceScale] = useState(7.5);
  const [numSteps, setNumSteps] = useState(20);
  const [seed, setSeed] = useState('');

  useEffect(() => {
    fetchModels();
  }, []);

  const fetchModels = async () => {
    try {
      const res = await api.get('/pictureme/models');
      setModels(res.data.models || []);
    } catch (err) {
      console.error('Failed to fetch models:', err);
      toast.error('Failed to load PictureMe models');
    }
  };

  const handleGenerate = async () => {
    if (!prompt) {
      toast.error('Please enter a prompt');
      return;
    }

    setLoading(true);
    setResult(null);

    try {
      const res = await api.post('/pictureme/nano-banana', {
        prompt,
        negative_prompt: negativePrompt,
        width: parseInt(width),
        height: parseInt(height),
        guidance_scale: parseFloat(guidanceScale),
        num_inference_steps: parseInt(numSteps),
        seed: seed ? parseInt(seed) : null
      });
      
      setResult(res.data);
      if (res.data.status === 'completed') {
        toast.success('Image generated successfully!');
      } else {
        toast.error(res.data.message || 'Generation failed');
      }
    } catch (err) {
      console.error('Generation failed:', err);
      toast.error(err.response?.data?.detail || 'Failed to generate image');
    } finally {
      setLoading(false);
    }
  };

  // Check if model is implemented
  const implementedModels = ['nano-banana'];
  const isImplemented = (modelKey) => implementedModels.includes(modelKey);

  return (
    <div className="container mx-auto py-8 px-4">
      <div className="mb-8">
        <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
          <Palette className="h-10 w-10 text-purple-500" />
          <div>
            <div className="flex items-center gap-2">
              <span className="bg-gradient-to-r from-purple-600 to-pink-600 bg-clip-text text-transparent">
                PictureMe
              </span>
              <span className="text-2xl text-gray-400">|</span>
              <span className="text-2xl text-gray-300">Cinematic Image & Graphics Generation</span>
            </div>
          </div>
        </h1>
        <p className="text-gray-600 ml-14">
          <strong>Your complete image and graphics generation hub.</strong> 7 professional open-source AI models - 
          text-to-image, image editing, super-resolution, 3D generation, and more. 
          Powered by AMD GPU/ROCm for 100% local processing.
        </p>
      </div>

      {/* About PictureMe */}
      <Card className="mb-6 border-purple-500/30 bg-gradient-to-br from-purple-950/20 to-pink-950/20">
        <CardContent className="pt-6">
          <div className="flex items-start gap-4">
            <div className="p-3 rounded-lg bg-purple-500/10 border border-purple-500/30">
              <ImageIcon className="h-6 w-6 text-purple-400" />
            </div>
            <div>
              <h3 className="text-xl font-semibold mb-2 text-purple-100">What is PictureMe?</h3>
              <p className="text-gray-300 leading-relaxed mb-3">
                PictureMe is your <strong className="text-purple-200">unified hub for ALL image and graphics generation</strong> in CreatorHub. 
                Combining 7 powerful open-source AI models - from lightning-fast text-to-image with Nano-Banana, 
                to advanced editing with OmniPaint, super-resolution with SRPO, and 3D generation with Hunyuan 3D. 
                All processing happens locally on your AMD GPU.
              </p>
              <div className="flex flex-wrap gap-2">
                <span className="px-3 py-1 rounded-full text-xs bg-purple-500/20 text-purple-300 border border-purple-500/30">
                  ✨ Text-to-Image
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-pink-500/20 text-pink-300 border border-pink-500/30">
                  🎨 Image Editing
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-blue-500/20 text-blue-300 border border-blue-500/30">
                  🔍 Super-Resolution
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-green-500/20 text-green-300 border border-green-500/30">
                  🎭 Inpainting/Outpainting
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-orange-500/20 text-orange-300 border border-orange-500/30">
                  🧊 3D Generation
                </span>
                <span className="px-3 py-1 rounded-full text-xs bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">
                  🔒 100% Local
                </span>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Model Selection */}
      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Select Image Generation Model</CardTitle>
          <CardDescription>
            Choose from 7 open-source models. Currently Nano-Banana fully implemented.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {models.map((model) => {
              const modelKey = model.name.toLowerCase().replace(/\s+/g, '-').split('(')[0].trim().replace(/\s+/g, '-');
              const isSelected = selectedModel === modelKey;
              const implemented = isImplemented(modelKey);
              
              return (
                <button
                  key={modelKey}
                  onClick={() => setSelectedModel(modelKey)}
                  className={`p-4 border rounded-lg text-left transition-all ${
                    isSelected 
                      ? 'border-purple-500 bg-purple-50 shadow-md' 
                      : implemented
                      ? 'border-green-500/30 hover:border-green-500/50 bg-green-50/30'
                      : 'border-gray-200 hover:border-gray-300'
                  }`}
                >
                  <div className="flex justify-between items-start mb-2">
                    <h3 className="font-semibold text-sm">{model.name}</h3>
                    <div className="flex gap-1">
                      {implemented && (
                        <Badge className="bg-green-500 text-white text-xs">
                          Ready
                        </Badge>
                      )}
                    </div>
                  </div>
                  <p className="text-xs text-gray-600 mb-2">{model.description}</p>
                  <div className="text-xs text-gray-500">
                    <div>{model.typical_generation_time}</div>
                  </div>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Generation Form */}
      {selectedModel === 'nano-banana' && (
        <Card>
          <CardHeader>
            <CardTitle>Generate with Nano-Banana (Qwen)</CardTitle>
            <CardDescription>Fast and lightweight image generation</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              <div>
                <Label htmlFor="prompt">Prompt *</Label>
                <Textarea
                  id="prompt"
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="A beautiful sunset over mountains with vibrant colors..."
                  rows={3}
                />
              </div>

              <div>
                <Label htmlFor="negativePrompt">Negative Prompt</Label>
                <Textarea
                  id="negativePrompt"
                  value={negativePrompt}
                  onChange={(e) => setNegativePrompt(e.target.value)}
                  rows={2}
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="width">Width</Label>
                  <Input
                    type="number"
                    id="width"
                    value={width}
                    onChange={(e) => setWidth(e.target.value)}
                    min="512"
                    max="2048"
                    step="64"
                  />
                </div>
                <div>
                  <Label htmlFor="height">Height</Label>
                  <Input
                    type="number"
                    id="height"
                    value={height}
                    onChange={(e) => setHeight(e.target.value)}
                    min="512"
                    max="2048"
                    step="64"
                  />
                </div>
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
                    <Sparkles className="mr-2 h-5 w-5" />
                    Generate Image
                  </>
                )}
              </Button>

              {/* Result */}
              {result && (
                <Card className={result.status === 'completed' ? 'bg-green-50 border-green-200' : 'bg-red-50 border-red-200'}>
                  <CardContent className="pt-4">
                    <p className="font-semibold mb-2">{result.message}</p>
                    {result.image_url && (
                      <div>
                        <img src={result.image_url} alt="Generated" className="max-w-full rounded-lg" />
                        <p className="text-sm mt-2">Generation time: {result.generation_time_seconds}s</p>
                      </div>
                    )}
                  </CardContent>
                </Card>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {/* AMD GPU Notice */}
      <Card className="mt-6 bg-gradient-to-br from-green-950/30 to-purple-950/30 border-green-500/30">
        <CardContent className="pt-4">
          <div className="flex gap-3">
            <div className="p-2 rounded-lg bg-green-500/20 border border-green-500/30 h-fit">
              <Cpu className="h-5 w-5 text-green-400" />
            </div>
            <div className="text-sm text-green-100">
              <p className="font-semibold text-green-200 mb-2">
                🚀 Powered by Open-Source AMD GPU + ROCm Stack
              </p>
              <p className="text-green-200 text-xs">
                PictureMe runs entirely on AMD GPUs (W6800, MI250, MI300X, RX 7900 XTX) with the open-source ROCm stack. 
                No NVIDIA lock-in, full control over your hardware and software.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default PictureMePanel;
