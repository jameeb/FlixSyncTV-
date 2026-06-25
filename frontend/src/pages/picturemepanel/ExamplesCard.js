import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Lightbulb } from 'lucide-react';

export default function ExamplesCard({ examples, onLoadExample }) {
  return (
    <Card className="mb-6" data-testid="pictureme-examples-card">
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
              onClick={() => onLoadExample(example)}
              className="p-4 border rounded-lg text-left hover:border-pink-500 hover:bg-pink-50/10 transition-all group"
              data-testid={`pictureme-example-${index}`}
            >
              <h3 className="font-semibold mb-2 group-hover:text-pink-400">{example.title}</h3>
              <p className="text-xs text-gray-400 mb-3 line-clamp-2">{example.prompt}</p>
              <div className="flex flex-wrap gap-1 mb-2">
                {example.capabilities.slice(0, 3).map((cap, idx) => (
                  <Badge key={idx} variant="outline" className="text-xs">{cap}</Badge>
                ))}
                {example.capabilities.length > 3 && (
                  <Badge variant="outline" className="text-xs">+{example.capabilities.length - 3}</Badge>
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
  );
}
