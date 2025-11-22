import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { 
  Play, Plus, X, ChevronRight, Loader2, Download, ArrowRight, 
  Sparkles, Film, AlertCircle, CheckCircle2, Clock
} from 'lucide-react';
import { toast } from 'sonner';

const PipelineStudio = () => {
  const { api } = useAuth();
  
  const [pipelineName, setPipelineName] = useState('');
  const [pipelineSteps, setPipelineSteps] = useState([]);
  const [availableModels, setAvailableModels] = useState([]);
  const [loading, setLoading] = useState(false);
  const [activePipeline, setActivePipeline] = useState(null);
  const [pipelineStatus, setPipelineStatus] = useState(null);
  const [templates, setTemplates] = useState([]);

  useEffect(() => {
    fetchAvailableModels();
    fetchTemplates();
  }, []);

  useEffect(() => {
    // Poll for pipeline status if active
    if (activePipeline && pipelineStatus?.status === 'processing') {
      const interval = setInterval(() => {
        checkPipelineStatus(activePipeline);
      }, 3000);
      return () => clearInterval(interval);
    }
  }, [activePipeline, pipelineStatus]);

  const fetchAvailableModels = async () => {
    try {
      const res = await api.get('/videogen/models');
      setAvailableModels(res.data.models || []);
    } catch (err) {
      console.error('Failed to fetch models:', err);
    }
  };

  const fetchTemplates = async () => {
    try {
      const res = await api.get('/pipeline/templates');
      setTemplates(res.data.templates || []);
    } catch (err) {
      console.error('Failed to fetch templates:', err);
    }
  };

  const addStep = (modelName = '') => {
    setPipelineSteps([...pipelineSteps, {
      id: Date.now(),
      model_name: modelName,
      parameters: {
        prompt: '',
        resolution: '720p',
        fps: 24,
        guidance_scale: 7.5,
        num_inference_steps: 50
      }
    }]);
  };

  const removeStep = (stepId) => {
    setPipelineSteps(pipelineSteps.filter(step => step.id !== stepId));
  };

  const updateStep = (stepId, field, value) => {
    setPipelineSteps(pipelineSteps.map(step => {
      if (step.id === stepId) {
        if (field === 'model_name') {
          return { ...step, model_name: value };
        } else {
          return {
            ...step,
            parameters: { ...step.parameters, [field]: value }
          };
        }
      }
      return step;
    }));
  };

  const loadTemplate = (template) => {
    setPipelineName(template.name);
    const steps = template.models.map((modelName, index) => ({
      id: Date.now() + index,
      model_name: modelName,
      parameters: {
        prompt: `Step ${index + 1}: ${modelName} generation`,
        resolution: '720p',
        fps: 24,
        guidance_scale: 7.5,
        num_inference_steps: 50
      }
    }));
    setPipelineSteps(steps);
    toast.success(`Loaded template: ${template.name}`);
  };

  const createAndStartPipeline = async () => {
    if (!pipelineName) {
      toast.error('Please enter a pipeline name');
      return;
    }

    if (pipelineSteps.length === 0) {
      toast.error('Please add at least one step');
      return;
    }

    // Validate all steps have models selected
    const invalidSteps = pipelineSteps.filter(step => !step.model_name);
    if (invalidSteps.length > 0) {
      toast.error('Please select a model for all steps');
      return;
    }

    setLoading(true);

    try {
      // Create pipeline
      const createRes = await api.post('/pipeline/create', {
        name: pipelineName,
        steps: pipelineSteps.map(step => ({
          model_name: step.model_name,
          parameters: step.parameters
        }))
      });

      const pipelineId = createRes.data.pipeline_id;
      toast.success('Pipeline created!');

      // Start pipeline
      const startRes = await api.post(`/pipeline/start/${pipelineId}`);
      setActivePipeline(pipelineId);
      toast.success('Pipeline started!');

      // Get initial status
      await checkPipelineStatus(pipelineId);

    } catch (err) {
      console.error('Pipeline creation failed:', err);
      toast.error(err.response?.data?.detail || 'Failed to create pipeline');
    } finally {
      setLoading(false);
    }
  };

  const checkPipelineStatus = async (pipelineId) => {
    try {
      const res = await api.get(`/pipeline/status/${pipelineId}`);
      setPipelineStatus(res.data);

      // Show completion toast
      if (res.data.status === 'completed' && pipelineStatus?.status !== 'completed') {
        toast.success('Pipeline completed successfully!');
      } else if (res.data.status === 'failed' && pipelineStatus?.status !== 'failed') {
        toast.error('Pipeline failed');
      }
    } catch (err) {
      console.error('Failed to check pipeline status:', err);
    }
  };

  return (
    <div className="container mx-auto py-8 px-4 max-w-7xl">
      <div className="mb-8">
        <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
          <Film className="h-10 w-10 text-blue-500" />
          <div>
            <div className="flex items-center gap-2">
              <span className="bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
                Pipeline Studio
              </span>
              <span className="text-2xl text-gray-400">|</span>
              <span className="text-2xl text-gray-300">Manual Model Chaining</span>
            </div>
          </div>
        </h1>
        <p className="text-gray-600 ml-14">
          <strong>Chain multiple AI models together</strong> to create complex video generation pipelines. 
          Output from each step becomes input for the next.
        </p>
      </div>

      {/* Templates */}
      <Card className="mb-6 border-purple-500/30 bg-gradient-to-br from-purple-950/20 to-blue-950/20">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-purple-400" />
            Quick Start Templates
          </CardTitle>
          <CardDescription>
            Load pre-configured pipelines for common use cases
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {templates.map((template) => (
              <button
                key={template.id}
                onClick={() => loadTemplate(template)}
                className="p-4 border rounded-lg text-left hover:border-purple-500 hover:bg-purple-50/10 transition-all"
              >
                <h3 className="font-semibold mb-2">{template.name}</h3>
                <p className="text-xs text-gray-400 mb-3">{template.description}</p>
                <div className="flex items-center gap-2 flex-wrap">
                  {template.models.map((model, idx) => (
                    <React.Fragment key={idx}>
                      <Badge variant="outline" className="text-xs">{model}</Badge>
                      {idx < template.models.length - 1 && (
                        <ChevronRight className="h-3 w-3 text-gray-500" />
                      )}
                    </React.Fragment>
                  ))}
                </div>
                <p className="text-xs text-gray-500 mt-2">
                  Est. {template.estimated_time_minutes} minutes
                </p>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Pipeline Builder */}
      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Build Your Pipeline</CardTitle>
          <CardDescription>
            Add steps and configure each model's parameters
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {/* Pipeline Name */}
            <div>
              <Label htmlFor="pipelineName">Pipeline Name *</Label>
              <Input
                id="pipelineName"
                value={pipelineName}
                onChange={(e) => setPipelineName(e.target.value)}
                placeholder="e.g., Cinematic Character Story"
                className="max-w-md"
              />
            </div>

            {/* Steps */}
            <div>
              <div className="flex justify-between items-center mb-4">
                <Label>Pipeline Steps ({pipelineSteps.length})</Label>
                <Button
                  onClick={() => addStep()}
                  size="sm"
                  variant="outline"
                >
                  <Plus className="h-4 w-4 mr-2" />
                  Add Step
                </Button>
              </div>

              {pipelineSteps.length === 0 ? (
                <div className="text-center py-8 border-2 border-dashed rounded-lg">
                  <p className="text-gray-500 mb-4">No steps added yet</p>
                  <Button onClick={() => addStep()} variant="outline">
                    <Plus className="h-4 w-4 mr-2" />
                    Add First Step
                  </Button>
                </div>
              ) : (
                <div className="space-y-4">
                  {pipelineSteps.map((step, index) => (
                    <Card key={step.id} className="border-blue-500/30">
                      <CardContent className="pt-4">
                        <div className="flex items-start gap-4">
                          <div className="flex-shrink-0 w-8 h-8 rounded-full bg-blue-500 text-white flex items-center justify-center font-bold">
                            {index + 1}
                          </div>
                          
                          <div className="flex-1 space-y-3">
                            {/* Model Selection */}
                            <div>
                              <Label>Model *</Label>
                              <select
                                value={step.model_name}
                                onChange={(e) => updateStep(step.id, 'model_name', e.target.value)}
                                className="w-full p-2 border rounded-md bg-background"
                              >
                                <option value="">Select a model...</option>
                                {availableModels.map((model) => (
                                  <option key={model.name} value={model.name}>
                                    {model.name} - {model.description}
                                  </option>
                                ))}
                              </select>
                            </div>

                            {/* Parameters */}
                            {step.model_name && (
                              <div className="grid grid-cols-2 gap-3">
                                <div className="col-span-2">
                                  <Label>Prompt *</Label>
                                  <Textarea
                                    value={step.parameters.prompt}
                                    onChange={(e) => updateStep(step.id, 'prompt', e.target.value)}
                                    placeholder="Enter prompt for this step..."
                                    rows={2}
                                  />
                                </div>
                                <div>
                                  <Label>Resolution</Label>
                                  <select
                                    value={step.parameters.resolution}
                                    onChange={(e) => updateStep(step.id, 'resolution', e.target.value)}
                                    className="w-full p-2 border rounded-md bg-background"
                                  >
                                    <option value="480p">480p</option>
                                    <option value="720p">720p</option>
                                    <option value="1080p">1080p</option>
                                    <option value="4K">4K</option>
                                  </select>
                                </div>
                                <div>
                                  <Label>Inference Steps</Label>
                                  <Input
                                    type="number"
                                    value={step.parameters.num_inference_steps}
                                    onChange={(e) => updateStep(step.id, 'num_inference_steps', parseInt(e.target.value))}
                                    min="10"
                                    max="100"
                                  />
                                </div>
                              </div>
                            )}
                          </div>

                          <Button
                            onClick={() => removeStep(step.id)}
                            variant="ghost"
                            size="sm"
                            className="text-red-500 hover:text-red-700"
                          >
                            <X className="h-4 w-4" />
                          </Button>
                        </div>

                        {/* Arrow to next step */}
                        {index < pipelineSteps.length - 1 && (
                          <div className="flex justify-center my-2">
                            <ArrowRight className="h-6 w-6 text-blue-500" />
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}
            </div>

            {/* Create & Start Button */}
            <Button
              onClick={createAndStartPipeline}
              disabled={loading || pipelineSteps.length === 0}
              size="lg"
              className="w-full bg-gradient-to-r from-blue-600 to-purple-600"
            >
              {loading ? (
                <>
                  <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                  Creating Pipeline...
                </>
              ) : (
                <>
                  <Play className="mr-2 h-5 w-5" />
                  Create & Start Pipeline
                </>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Pipeline Status */}
      {pipelineStatus && (
        <Card className={`border-2 ${
          pipelineStatus.status === 'completed' ? 'border-green-500' :
          pipelineStatus.status === 'failed' ? 'border-red-500' :
          pipelineStatus.status === 'processing' ? 'border-blue-500' :
          'border-gray-500'
        }`}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              {pipelineStatus.status === 'completed' && <CheckCircle2 className="h-5 w-5 text-green-500" />}
              {pipelineStatus.status === 'failed' && <AlertCircle className="h-5 w-5 text-red-500" />}
              {pipelineStatus.status === 'processing' && <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />}
              {pipelineStatus.name}
            </CardTitle>
            <CardDescription>
              Pipeline ID: {pipelineStatus.pipeline_id}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {/* Progress Bar */}
            <div className="mb-4">
              <div className="flex justify-between text-sm mb-2">
                <span>Progress: Step {pipelineStatus.current_step_index + 1} of {pipelineStatus.total_steps}</span>
                <span>{Math.round(pipelineStatus.progress_percentage)}%</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-3">
                <div
                  className="bg-blue-500 h-3 rounded-full transition-all duration-500"
                  style={{ width: `${pipelineStatus.progress_percentage}%` }}
                />
              </div>
            </div>

            {/* Steps Status */}
            <div className="space-y-2">
              {pipelineStatus.steps.map((step, index) => (
                <div
                  key={step.step_id}
                  className={`p-3 rounded-lg border ${
                    step.status === 'completed' ? 'border-green-500 bg-green-50/10' :
                    step.status === 'processing' ? 'border-blue-500 bg-blue-50/10' :
                    step.status === 'failed' ? 'border-red-500 bg-red-50/10' :
                    'border-gray-300 bg-gray-50/10'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                        step.status === 'completed' ? 'bg-green-500 text-white' :
                        step.status === 'processing' ? 'bg-blue-500 text-white' :
                        step.status === 'failed' ? 'bg-red-500 text-white' :
                        'bg-gray-300 text-gray-600'
                      }`}>
                        {index + 1}
                      </div>
                      <div>
                        <p className="font-semibold">{step.model_name}</p>
                        <p className="text-xs text-gray-500">{step.status}</p>
                      </div>
                    </div>
                    
                    <div className="flex items-center gap-2">
                      {step.status === 'processing' && (
                        <Loader2 className="h-4 w-4 animate-spin text-blue-500" />
                      )}
                      {step.status === 'completed' && (
                        <CheckCircle2 className="h-4 w-4 text-green-500" />
                      )}
                      {step.status === 'failed' && (
                        <AlertCircle className="h-4 w-4 text-red-500" />
                      )}
                    </div>
                  </div>
                  
                  {step.error_message && (
                    <p className="text-xs text-red-500 mt-2">{step.error_message}</p>
                  )}
                </div>
              ))}
            </div>

            {/* Final Output */}
            {pipelineStatus.status === 'completed' && pipelineStatus.final_output_path && (
              <div className="mt-4 p-4 bg-green-50/10 border border-green-500 rounded-lg">
                <p className="font-semibold text-green-700 mb-2">✅ Pipeline Completed!</p>
                <p className="text-sm text-gray-600">Output: {pipelineStatus.final_output_path}</p>
                <Button size="sm" className="mt-2">
                  <Download className="h-4 w-4 mr-2" />
                  Download Final Output
                </Button>
              </div>
            )}

            {/* Error Message */}
            {pipelineStatus.status === 'failed' && pipelineStatus.error_message && (
              <div className="mt-4 p-4 bg-red-50/10 border border-red-500 rounded-lg">
                <p className="font-semibold text-red-700 mb-2">❌ Pipeline Failed</p>
                <p className="text-sm text-gray-600">{pipelineStatus.error_message}</p>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export default PipelineStudio;
