import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import {
  Edit3, Layers, Type, Wand2, Maximize, Palette, Paintbrush,
  CheckCircle2, Loader2,
} from 'lucide-react';

const EDIT_MODES = [
  { id: 'appearance', label: 'Appearance', icon: Paintbrush, desc: 'Add/remove/modify' },
  { id: 'semantic', label: 'Semantic', icon: Layers, desc: 'Style/pose/scene' },
  { id: 'text', label: 'Text Edit', icon: Type, desc: 'On-image text' },
  { id: 'inpaint', label: 'Inpaint', icon: Wand2, desc: 'Fill regions' },
  { id: 'outpaint', label: 'Outpaint', icon: Maximize, desc: 'Extend boundaries' },
  { id: 'style_transfer', label: 'Style Transfer', icon: Palette, desc: 'Apply styles' },
];

const PLACEHOLDERS = {
  appearance: 'Add a red hat to the person',
  semantic: 'Change to sunset lighting with golden hour colors',
  text: "Replace 'SALE' text with 'NEW ARRIVAL'",
  inpaint: 'Remove the background clutter',
  outpaint: 'Extend the sky upward',
  style_transfer: 'Apply oil painting style from reference',
};

export default function QwenEditCard({
  show, setShow,
  editMode, setEditMode,
  editPrompt, setEditPrompt,
  imageUrl, setImageUrl,
  presets, editing, result, onSubmit,
}) {
  return (
    <Card className="mb-6 border-cyan-500/30 bg-gradient-to-br from-cyan-950/10 to-blue-950/10" data-testid="qwen-edit-card">
      <CardHeader>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Edit3 className="h-5 w-5 text-cyan-500" />
            <CardTitle className="text-cyan-100">Qwen-Image-Edit-2511</CardTitle>
            <Badge className="bg-cyan-500/20 text-cyan-300 border-cyan-500/30">20B MMDiT</Badge>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShow(!show)}
            className="text-cyan-400 hover:text-cyan-300"
            data-testid="toggle-qwen-edit"
          >
            {show ? 'Hide' : 'Show Editor'}
          </Button>
        </div>
        <CardDescription className="text-gray-400">
          Production-grade image editing: appearance changes, semantic transforms, text editing, style transfer
        </CardDescription>
      </CardHeader>

      {show && (
        <CardContent>
          <div className="space-y-4">
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {EDIT_MODES.map((mode) => {
                const Icon = mode.icon;
                const isActive = editMode === mode.id;
                return (
                  <button
                    key={mode.id}
                    onClick={() => setEditMode(mode.id)}
                    className={`p-3 rounded-lg border transition-all text-left ${
                      isActive
                        ? 'border-cyan-500 bg-cyan-500/20 text-white'
                        : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-cyan-500/50'
                    }`}
                    data-testid={`edit-mode-${mode.id}`}
                  >
                    <div className="flex items-center gap-2 mb-1">
                      <Icon className={`w-4 h-4 ${isActive ? 'text-cyan-400' : 'text-gray-500'}`} />
                      <span className="font-medium text-sm">{mode.label}</span>
                    </div>
                    <p className="text-xs text-gray-500">{mode.desc}</p>
                  </button>
                );
              })}
            </div>

            <div>
              <Label className="text-sm text-gray-400 mb-1 block">Source Image URL (optional)</Label>
              <Input
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
                placeholder="https://example.com/image.jpg or leave empty for text-to-image"
                className="bg-gray-800 border-gray-700 text-white"
                data-testid="qwen-image-url"
              />
            </div>

            <div>
              <Label className="text-sm text-gray-400 mb-1 block">Edit Instruction *</Label>
              <Textarea
                value={editPrompt}
                onChange={(e) => setEditPrompt(e.target.value)}
                placeholder={PLACEHOLDERS[editMode] || PLACEHOLDERS.appearance}
                className="bg-gray-800 border-gray-700 text-white min-h-[80px]"
                data-testid="qwen-edit-prompt"
              />
            </div>

            {Object.keys(presets).length > 0 && (
              <div>
                <Label className="text-sm text-gray-400 mb-2 block">Quick Presets</Label>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(presets).map(([key, preset]) => (
                    <Button
                      key={key}
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setEditMode(preset.edit_mode);
                        setEditPrompt(preset.description);
                      }}
                      className="text-xs border-gray-600 hover:border-cyan-500"
                      data-testid={`preset-${key}`}
                    >
                      {preset.name}
                    </Button>
                  ))}
                </div>
              </div>
            )}

            <Button
              onClick={onSubmit}
              disabled={editing || !editPrompt.trim()}
              className="w-full bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-700 hover:to-blue-700"
              data-testid="qwen-edit-btn"
            >
              {editing ? (
                <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Processing...</>
              ) : (
                <><Edit3 className="w-4 h-4 mr-2" /> Edit Image</>
              )}
            </Button>

            {result && (
              <div className="mt-4 p-4 bg-green-900/20 border border-green-500/30 rounded-lg">
                <div className="flex items-center gap-2 text-green-400 mb-2">
                  <CheckCircle2 className="w-4 h-4" />
                  <span className="font-medium">Edit Complete</span>
                </div>
                <div className="text-sm text-gray-400 space-y-1">
                  <p>Mode: <span className="text-white">{result.metadata?.edit_mode}</span></p>
                  <p>Size: <span className="text-white">{result.metadata?.size}</span></p>
                  <p>Time: <span className="text-white">{result.metadata?.generation_time_seconds?.toFixed(2)}s</span></p>
                </div>
              </div>
            )}

            <div className="mt-4 p-3 bg-gray-900/50 rounded-lg border border-gray-700/50">
              <h4 className="text-xs font-semibold text-gray-400 mb-2">Qwen-Image-Edit-2511 Features:</h4>
              <ul className="text-xs text-gray-500 space-y-1">
                <li>• <span className="text-cyan-400">Multi-image:</span> Up to 3 input images for complex edits</li>
                <li>• <span className="text-cyan-400">Character consistency:</span> Enhanced for multi-person scenes</li>
                <li>• <span className="text-cyan-400">LoRA support:</span> Custom style fine-tuning</li>
                <li>• <span className="text-cyan-400">Multilingual:</span> Prompts in any language</li>
              </ul>
            </div>
          </div>
        </CardContent>
      )}
    </Card>
  );
}
