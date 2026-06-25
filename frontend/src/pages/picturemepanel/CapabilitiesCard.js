import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import {
  Sparkles, Image as ImageIcon, Layers, Palette, Maximize, Box,
} from 'lucide-react';

const ICONS = {
  'Base Image Generation': ImageIcon,
  'Scene & Style Synthesis': Layers,
  'Detailed Painting': Palette,
  'Image Editing & Compositing': Layers,
  'Image Enhancement': Sparkles,
  'Super-Resolution': Maximize,
  '3D Depth Rendering': Box,
};

export default function CapabilitiesCard({ capabilities }) {
  return (
    <Card data-testid="pictureme-capabilities-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-pink-500" />
          PictureMe Capabilities
        </CardTitle>
        <CardDescription>What the AI can automatically detect and generate</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {capabilities.map((capability, index) => {
            const Icon = ICONS[capability.capability] || Sparkles;
            return (
              <div key={index} className="p-4 border rounded-lg hover:border-pink-500/50 transition-all">
                <div className="flex items-start gap-3 mb-2">
                  <Icon className="h-5 w-5 text-pink-400 flex-shrink-0 mt-1" />
                  <div>
                    <h3 className="font-semibold">{capability.capability}</h3>
                    <p className="text-xs text-gray-500 mt-1">{capability.description}</p>
                  </div>
                </div>
                <div className="mt-3">
                  <p className="text-xs text-gray-400 mb-1">Trigger words:</p>
                  <div className="flex flex-wrap gap-1">
                    {capability.keywords.slice(0, 4).map((keyword, idx) => (
                      <Badge key={idx} variant="secondary" className="text-xs">{keyword}</Badge>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}
