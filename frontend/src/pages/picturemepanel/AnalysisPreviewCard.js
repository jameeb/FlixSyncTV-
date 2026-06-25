import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Sparkles, Image as ImageIcon, Lightbulb, Loader2 } from 'lucide-react';

export default function AnalysisPreviewCard({ analysis }) {
  return (
    <Card className="mb-6 border-pink-500/30 bg-pink-950/10" data-testid="pictureme-analysis-card">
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

          <div className="flex items-center gap-2 text-sm text-gray-400">
            <Loader2 className="h-4 w-4" />
            Estimated generation time: {Math.round(analysis.estimated_time_seconds / 60)} minutes
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
