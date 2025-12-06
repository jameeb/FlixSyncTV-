import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Textarea } from '@/components/ui/textarea';
import { toast } from 'sonner';
import { 
  TrendingUp, Zap, Heart, Eye, Lightbulb, CheckCircle2, 
  ArrowRight, Sparkles, Target
} from 'lucide-react';

/**
 * S.A.C.A.R.R Storytelling Framework Optimizer
 * 
 * 6-Stage Framework for Maximum Storytelling Impact:
 * 1. Stimulation - Immediate hook
 * 2. Anticipation - Suspense & motivation
 * 3. Captivation - Narrative traction
 * 4. Affection - Emotional bond
 * 5. Revelation - Twist/evolution
 * 6. Retention - Memorable conclusion
 */
const SACARROptimizer = ({ onOptimize, initialPrompt = '' }) => {
  const [prompt, setPrompt] = useState(initialPrompt);
  const [optimizedPrompt, setOptimizedPrompt] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [scores, setScores] = useState(null);

  const sacarrStages = [
    {
      id: 'stimulation',
      name: 'Stimulation',
      icon: Zap,
      color: 'text-yellow-400',
      bgColor: 'bg-yellow-500/20',
      description: 'Immediate hook that grabs attention',
      tips: 'Start with conflict, mystery, or striking visuals'
    },
    {
      id: 'anticipation',
      name: 'Anticipation',
      icon: Target,
      color: 'text-blue-400',
      bgColor: 'bg-blue-500/20',
      description: 'Build suspense and motivation',
      tips: 'Create questions, stakes, and forward momentum'
    },
    {
      id: 'captivation',
      name: 'Captivation',
      icon: Eye,
      color: 'text-purple-400',
      bgColor: 'bg-purple-500/20',
      description: 'Maintain narrative traction',
      tips: 'Develop characters, escalate tension, reveal layers'
    },
    {
      id: 'affection',
      name: 'Affection',
      icon: Heart,
      color: 'text-red-400',
      bgColor: 'bg-red-500/20',
      description: 'Create emotional bonds',
      tips: 'Show vulnerability, relatable struggles, empathy'
    },
    {
      id: 'revelation',
      name: 'Revelation',
      icon: Lightbulb,
      color: 'text-orange-400',
      bgColor: 'bg-orange-500/20',
      description: 'Deliver twists and evolution',
      tips: 'Surprise but satisfy, transform characters'
    },
    {
      id: 'retention',
      name: 'Retention',
      icon: CheckCircle2,
      color: 'text-green-400',
      bgColor: 'bg-green-500/20',
      description: 'Memorable, lasting impact',
      tips: 'Satisfying resolution, lingering emotions, call-back'
    }
  ];

  const optimizeForSAC ARR = () => {
    setAnalyzing(true);

    // Add S.A.C.A.R.R framework to prompt
    const optimized = `${prompt}

[STORYTELLING FRAMEWORK - S.A.C.A.R.R]
Please structure this content following the S.A.C.A.R.R framework:

1. STIMULATION - Start with an immediate hook (conflict, mystery, or striking visual)
2. ANTICIPATION - Build suspense and create forward momentum
3. CAPTIVATION - Maintain narrative traction with escalating tension
4. AFFECTION - Create emotional bonds through relatable moments
5. REVELATION - Deliver satisfying twists and character evolution
6. RETENTION - End with memorable impact and emotional resonance

Ensure each stage flows naturally while maximizing engagement.`;

    setOptimizedPrompt(optimized);

    // Mock scores (in production, this would call the AI moderation API)
    setTimeout(() => {
      setScores({
        stimulation: 8.5,
        anticipation: 7.8,
        captivation: 8.2,
        affection: 7.5,
        revelation: 8.8,
        retention: 8.0,
        average: 8.13
      });
      setAnalyzing(false);
      toast.success('Prompt optimized for S.A.C.A.R.R framework');
      
      if (onOptimize) {
        onOptimize(optimized);
      }
    }, 1500);
  };

  const getScoreColor = (score) => {
    if (score >= 8) return 'text-green-400';
    if (score >= 6) return 'text-yellow-400';
    return 'text-red-400';
  };

  return (
    <div className="space-y-4">
      {/* Framework Overview */}
      <Card className="bg-gradient-to-br from-purple-900/30 to-blue-900/30 border-purple-500/30">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-white">
            <Sparkles className="w-5 h-5 text-purple-400" />
            S.A.C.A.R.R Storytelling Framework
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-gray-300">
            Maximize engagement with the 6-stage storytelling framework used by top content creators:
          </p>
          
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
            {sacarrStages.map((stage) => {
              const Icon = stage.icon;
              return (
                <div
                  key={stage.id}
                  className={`${stage.bgColor} rounded-lg p-3 border border-gray-700 hover:border-gray-600 transition-colors`}
                >
                  <div className="flex items-center gap-2 mb-1">
                    <Icon className={`w-4 h-4 ${stage.color}`} />
                    <span className="text-xs font-semibold text-white">{stage.name}</span>
                  </div>
                  <p className="text-xs text-gray-400">{stage.description}</p>
                  {scores && (
                    <div className="mt-2">
                      <span className={`text-sm font-bold ${getScoreColor(scores[stage.id])}`}>
                        {scores[stage.id]}/10
                      </span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Prompt Input */}
      <Card className="bg-gray-800 border-gray-700">
        <CardHeader>
          <CardTitle className="text-white text-sm">Your Content Prompt</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Enter your story, script, or content idea..."
            className="bg-gray-700 text-white min-h-[100px]"
          />
          
          <Button
            onClick={optimizeForSACARR}
            disabled={!prompt || analyzing}
            className="w-full bg-purple-600 hover:bg-purple-700"
          >
            {analyzing ? (
              <>
                <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2" />
                Optimizing...
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4 mr-2" />
                Optimize for S.A.C.A.R.R
              </>
            )}
          </Button>
        </CardContent>
      </Card>

      {/* Optimized Output */}
      {optimizedPrompt && (
        <Card className="bg-gray-800 border-green-500/30">
          <CardHeader>
            <CardTitle className="text-white text-sm flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-green-400" />
              S.A.C.A.R.R Optimized Prompt
              {scores && (
                <Badge className="bg-green-600 ml-auto">
                  Avg Score: {scores.average.toFixed(1)}/10
                </Badge>
              )}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Textarea
              value={optimizedPrompt}
              readOnly
              className="bg-gray-700 text-white min-h-[200px]"
            />
            <Button
              onClick={() => {
                navigator.clipboard.writeText(optimizedPrompt);
                toast.success('Copied to clipboard');
              }}
              variant="outline"
              className="mt-3"
            >
              Copy Optimized Prompt
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Tips Section */}
      <Card className="bg-gray-800 border-gray-700">
        <CardHeader>
          <CardTitle className="text-white text-sm">S.A.C.A.R.R Tips</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            {sacarrStages.map((stage, index) => {
              const Icon = stage.icon;
              return (
                <div key={stage.id} className="flex items-start gap-3">
                  <div className={`${stage.bgColor} p-2 rounded-lg`}>
                    <Icon className={`w-4 h-4 ${stage.color}`} />
                  </div>
                  <div className="flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-white">
                        {index + 1}. {stage.name}
                      </span>
                      <ArrowRight className="w-3 h-3 text-gray-500" />
                    </div>
                    <p className="text-xs text-gray-400">{stage.tips}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default SACARROptimizer;
