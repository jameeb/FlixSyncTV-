import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Wand2, Sparkles, CheckCircle2, Copy, Lightbulb } from 'lucide-react';
import { toast } from 'sonner';
import { SACARR_STAGES } from './constants';

function ResultCard({ result }) {
  if (!result) return null;
  const d = result.data || {};
  const content = d.script || d.breakdown || d.suggestions || d.character_profile || d.analysis;
  const copy = (text) => { navigator.clipboard.writeText(text); toast.success('Copied to clipboard!'); };

  if (!content) {
    if (d.error) {
      return (
        <Card className="bg-red-900/20 border-red-500/30">
          <CardContent className="pt-6"><p className="text-red-400">{d.error}</p></CardContent>
        </Card>
      );
    }
    return null;
  }

  return (
    <Card className="bg-slate-900/70 border-purple-500/30">
      <CardHeader className="pb-2">
        <CardTitle className="text-white flex items-center justify-between">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-5 h-5 text-green-400" />
            Generated Content
          </span>
          <Button variant="outline" size="sm" onClick={() => copy(content)}>
            <Copy className="w-4 h-4 mr-1" /> Copy
          </Button>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="bg-slate-800/80 rounded-lg p-4 max-h-[500px] overflow-y-auto">
          <pre className="text-gray-200 whitespace-pre-wrap font-mono text-sm">{content}</pre>
        </div>
      </CardContent>
    </Card>
  );
}

export default function OutputPanel({ loading, result }) {
  return (
    <div className="space-y-4">
      <Card className="bg-slate-900/70 border-slate-700">
        <CardHeader>
          <CardTitle className="text-white flex items-center gap-2">
            <Wand2 className="w-5 h-5 text-purple-400" />
            Generated Output
          </CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex flex-col items-center justify-center py-16">
              <div className="relative">
                <div className="w-16 h-16 border-4 border-purple-500/30 rounded-full animate-spin border-t-purple-500" />
                <Sparkles className="w-6 h-6 text-purple-400 absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2" />
              </div>
              <p className="text-gray-400 mt-4">AI is crafting your content...</p>
              <p className="text-xs text-gray-500 mt-2">Using S.A.C.A.R.R. framework</p>
            </div>
          ) : result ? (
            <ResultCard result={result} />
          ) : (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <div className="p-4 bg-purple-500/10 rounded-full mb-4">
                <Sparkles className="w-12 h-12 text-purple-400" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-2">Ready to Create</h3>
              <p className="text-gray-400 max-w-sm">
                Fill out the form on the left and generate AI-powered content using the S.A.C.A.R.R. storytelling framework.
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="bg-slate-900/50 border-slate-700">
        <CardHeader className="pb-2">
          <CardTitle className="text-white text-sm flex items-center gap-2">
            <Lightbulb className="w-4 h-4 text-yellow-400" />
            S.A.C.A.R.R. Tips
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {SACARR_STAGES.slice(0, 3).map((stage) => {
            const Icon = stage.icon;
            return (
              <div key={stage.id} className="flex items-start gap-2">
                <div className={`p-1 rounded ${stage.bgColor}`}><Icon className={`w-3 h-3 ${stage.color}`} /></div>
                <div className="flex-1">
                  <span className="text-xs font-semibold text-white">{stage.name}:</span>
                  <span className="text-xs text-gray-400 ml-1">{stage.tips}</span>
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>
    </div>
  );
}
