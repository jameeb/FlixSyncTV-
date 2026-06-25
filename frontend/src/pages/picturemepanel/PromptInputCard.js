import React from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';
import { Zap, Eye, Play, Loader2 } from 'lucide-react';

export default function PromptInputCard({ prompt, setPrompt, onAnalyze, onGenerate, analyzing, loading }) {
  return (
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
          data-testid="pictureme-prompt-textarea"
        />

        <div className="flex gap-3 flex-wrap">
          <Button
            onClick={onAnalyze}
            disabled={analyzing || loading || !prompt}
            variant="outline"
            size="lg"
            data-testid="pictureme-analyze-btn"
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
            onClick={onGenerate}
            disabled={loading || analyzing || !prompt}
            size="lg"
            className="bg-gradient-to-r from-pink-600 to-purple-600 hover:from-pink-700 hover:to-purple-700"
            data-testid="pictureme-generate-btn"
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
  );
}
