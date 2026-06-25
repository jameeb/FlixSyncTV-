import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Badge } from '@/components/ui/badge';
import {
  Clapperboard, Film, MessageSquare, Users, Brain, Sparkles, ArrowLeft,
} from 'lucide-react';
import { toast } from 'sonner';

import { SACARR_STAGES } from './aitools/constants';
import ScriptTab from './aitools/ScriptTab';
import SceneTab from './aitools/SceneTab';
import DialogueTab from './aitools/DialogueTab';
import CharacterTab from './aitools/CharacterTab';
import PlotTab from './aitools/PlotTab';
import OutputPanel from './aitools/OutputPanel';

const AIToolsPanel = () => {
  const { api } = useAuth();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [activeTab, setActiveTab] = useState('script');

  // ── Script ──
  const [scriptConcept, setScriptConcept] = useState('');
  const [scriptGenre, setScriptGenre] = useState('drama');
  const [scriptFormat, setScriptFormat] = useState('short');
  const [scriptScenes, setScriptScenes] = useState(5);
  const [scriptCharacters, setScriptCharacters] = useState('');
  const [scriptTone, setScriptTone] = useState('dramatic');

  // ── Scene ──
  const [breakdownScript, setBreakdownScript] = useState('');
  const [breakdownDetail, setBreakdownDetail] = useState('detailed');

  // ── Dialogue ──
  const [dialogueContext, setDialogueContext] = useState('');
  const [dialogueCharacters, setDialogueCharacters] = useState('');
  const [dialogueEmotion, setDialogueEmotion] = useState('neutral');
  const [dialogueSubtext, setDialogueSubtext] = useState('');

  // ── Character ──
  const [charName, setCharName] = useState('');
  const [charRole, setCharRole] = useState('protagonist');
  const [charBackstory, setCharBackstory] = useState('');
  const [charTraits, setCharTraits] = useState('');
  const [charArc, setCharArc] = useState('transformation');

  // ── Plot ──
  const [plotSummary, setPlotSummary] = useState('');
  const [plotGenre, setPlotGenre] = useState('drama');

  // ── Submit helpers ──
  const doRequest = async (url, payload, successMsg, errPrefix, resultType) => {
    setLoading(true);
    setResult(null);
    try {
      const res = await api.post(url, payload);
      setResult({ type: resultType, data: res.data });
      if (res.data?.success) toast.success(successMsg);
      else toast.error(res.data?.error || 'Generation failed');
    } catch (err) {
      toast.error(`${errPrefix}: ${err.response?.data?.detail || err.message}`);
      setResult({ type: 'error', data: { error: err.message } });
    } finally {
      setLoading(false);
    }
  };

  const handleScriptGeneration = (e) => {
    e.preventDefault();
    const charsArr = scriptCharacters.split(',').map((c) => c.trim()).filter(Boolean);
    doRequest('/sacarr/generate-script', {
      concept: scriptConcept,
      genre: scriptGenre,
      format: scriptFormat,
      num_scenes: parseInt(scriptScenes, 10),
      characters: charsArr.length > 0 ? charsArr : null,
      tone: scriptTone,
      include_sacarr: true,
    }, 'Script generated successfully!', 'Failed to generate script', 'script');
  };

  const handleSceneBreakdown = (e) => {
    e.preventDefault();
    doRequest('/sacarr/scene-breakdown', {
      script_text: breakdownScript,
      detail_level: breakdownDetail,
    }, 'Scene breakdown complete!', 'Failed to breakdown scenes', 'breakdown');
  };

  const handleDialogueSuggestion = (e) => {
    e.preventDefault();
    const charsArr = dialogueCharacters.split(',').map((c) => c.trim()).filter(Boolean);
    doRequest('/sacarr/dialogue-suggestions', {
      scene_context: dialogueContext,
      characters: charsArr,
      emotion: dialogueEmotion,
      subtext: dialogueSubtext || null,
      num_suggestions: 3,
    }, 'Dialogue suggestions generated!', 'Failed to generate dialogue', 'dialogue');
  };

  const handleCharacterDevelopment = (e) => {
    e.preventDefault();
    const traitsArr = charTraits.split(',').map((t) => t.trim()).filter(Boolean);
    doRequest('/sacarr/character-development', {
      character_name: charName,
      role: charRole,
      backstory_prompt: charBackstory || null,
      traits: traitsArr.length > 0 ? traitsArr : null,
      arc_type: charArc,
    }, 'Character profile generated!', 'Failed to develop character', 'character');
  };

  const handlePlotAnalysis = (e) => {
    e.preventDefault();
    doRequest('/sacarr/plot-analysis', {
      plot_summary: plotSummary,
      genre: plotGenre,
      analyze_sacarr: true,
    }, 'Plot analysis complete!', 'Failed to analyze plot', 'plot');
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      <header className="border-b border-purple-900/50 bg-slate-900/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="sm" onClick={() => navigate('/creator')}>
              <ArrowLeft className="w-4 h-4 mr-2" /> Back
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
          <Badge className="bg-purple-600/50 text-purple-200 border-purple-500">
            <Sparkles className="w-3 h-3 mr-1" /> S.A.C.A.R.R.
          </Badge>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* S.A.C.A.R.R. Framework overview */}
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
                      <div className="p-1.5 rounded-md bg-black/20">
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

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Input Panel */}
          <div>
            <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
              <TabsList className="bg-slate-900/80 border border-purple-500/30 mb-4 grid grid-cols-5 gap-1 p-1">
                <TabsTrigger value="script" className="data-[state=active]:bg-purple-600 text-xs">
                  <Clapperboard className="w-3 h-3 mr-1" /> Script
                </TabsTrigger>
                <TabsTrigger value="scene" className="data-[state=active]:bg-purple-600 text-xs">
                  <Film className="w-3 h-3 mr-1" /> Scene
                </TabsTrigger>
                <TabsTrigger value="dialogue" className="data-[state=active]:bg-purple-600 text-xs">
                  <MessageSquare className="w-3 h-3 mr-1" /> Dialogue
                </TabsTrigger>
                <TabsTrigger value="character" className="data-[state=active]:bg-purple-600 text-xs">
                  <Users className="w-3 h-3 mr-1" /> Character
                </TabsTrigger>
                <TabsTrigger value="plot" className="data-[state=active]:bg-purple-600 text-xs">
                  <Brain className="w-3 h-3 mr-1" /> Plot
                </TabsTrigger>
              </TabsList>

              <TabsContent value="script">
                <ScriptTab
                  loading={loading}
                  onSubmit={handleScriptGeneration}
                  state={{ concept: scriptConcept, genre: scriptGenre, format: scriptFormat, scenes: scriptScenes, tone: scriptTone, characters: scriptCharacters }}
                  set={{ concept: setScriptConcept, genre: setScriptGenre, format: setScriptFormat, scenes: setScriptScenes, tone: setScriptTone, characters: setScriptCharacters }}
                />
              </TabsContent>
              <TabsContent value="scene">
                <SceneTab
                  loading={loading}
                  onSubmit={handleSceneBreakdown}
                  state={{ script: breakdownScript, detail: breakdownDetail }}
                  set={{ script: setBreakdownScript, detail: setBreakdownDetail }}
                />
              </TabsContent>
              <TabsContent value="dialogue">
                <DialogueTab
                  loading={loading}
                  onSubmit={handleDialogueSuggestion}
                  state={{ context: dialogueContext, characters: dialogueCharacters, emotion: dialogueEmotion, subtext: dialogueSubtext }}
                  set={{ context: setDialogueContext, characters: setDialogueCharacters, emotion: setDialogueEmotion, subtext: setDialogueSubtext }}
                />
              </TabsContent>
              <TabsContent value="character">
                <CharacterTab
                  loading={loading}
                  onSubmit={handleCharacterDevelopment}
                  state={{ name: charName, role: charRole, arc: charArc, traits: charTraits, backstory: charBackstory }}
                  set={{ name: setCharName, role: setCharRole, arc: setCharArc, traits: setCharTraits, backstory: setCharBackstory }}
                />
              </TabsContent>
              <TabsContent value="plot">
                <PlotTab
                  loading={loading}
                  onSubmit={handlePlotAnalysis}
                  state={{ summary: plotSummary, genre: plotGenre }}
                  set={{ summary: setPlotSummary, genre: setPlotGenre }}
                />
              </TabsContent>
            </Tabs>
          </div>

          {/* Output Panel */}
          <OutputPanel loading={loading} result={result} />
        </div>
      </main>
    </div>
  );
};

export default AIToolsPanel;
