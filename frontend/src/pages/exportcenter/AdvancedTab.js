import React from 'react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Checkbox } from '@/components/ui/checkbox';
import { Sparkles, Zap, Download } from 'lucide-react';
import { creditsForSeconds, formatCredits } from '@/lib/credits';

export default function AdvancedTab({ exportConfig, setExportConfig, stylePresets, onSubmit, onBack }) {
  const update = (patch) => setExportConfig({ ...exportConfig, ...patch });
  const animeStyles = Object.entries(stylePresets).filter(([, s]) => s.category === 'anime');
  const realisticStyles = Object.entries(stylePresets).filter(([, s]) => s.category === 'realistic');

  return (
    <div className="space-y-6">
      <h3 className="text-lg font-semibold text-white flex items-center gap-2">
        <Sparkles className="w-5 h-5 text-emerald-400" />
        Advanced Options
      </h3>

      <div>
        <Label className="text-gray-300">Style Preset (Optional)</Label>
        <Select
          value={exportConfig.style_preset || 'none'}
          onValueChange={(v) => update({ style_preset: v === 'none' ? '' : v })}
        >
          <SelectTrigger className="bg-slate-800 border-slate-700 text-white" data-testid="style-preset-select">
            <SelectValue placeholder="None - Use original style" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="none">None</SelectItem>
            <div className="px-2 py-1.5 text-xs font-semibold text-gray-400">Anime Styles</div>
            {animeStyles.map(([key, style]) => (
              <SelectItem key={key} value={key}>{style.name}</SelectItem>
            ))}
            <div className="px-2 py-1.5 text-xs font-semibold text-gray-400 mt-2">Realistic Styles</div>
            {realisticStyles.map(([key, style]) => (
              <SelectItem key={key} value={key}>{style.name}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="flex items-center space-x-2 p-4 bg-gradient-to-r from-purple-900/20 to-blue-900/20 border border-purple-800 rounded-lg">
        <Checkbox
          id="mocha"
          checked={exportConfig.apply_mocha_transfer}
          onCheckedChange={(checked) => update({ apply_mocha_transfer: checked })}
          data-testid="mocha-transfer-checkbox"
        />
        <div className="flex-1">
          <label htmlFor="mocha" className="text-white font-semibold cursor-pointer flex items-center gap-2">
            <Zap className="w-4 h-4 text-purple-400" />
            Apply Mocha Transfer
          </label>
          <p className="text-xs text-gray-400 mt-1">
            Auto-retarget character motion and facial performance using Mocha Pro technology
          </p>
        </div>
      </div>

      <div className="p-4 bg-slate-800 rounded-lg space-y-3">
        <h4 className="text-white font-semibold">Export Summary</h4>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <span className="text-gray-400">Format:</span>
            <span className="text-white ml-2 font-medium">
              {exportConfig.resolution} • {exportConfig.video_codec.toUpperCase()}
            </span>
          </div>
          <div>
            <span className="text-gray-400">Audio:</span>
            <span className="text-white ml-2 font-medium">{exportConfig.audio_codec}</span>
          </div>
          <div>
            <span className="text-gray-400">Subtitles:</span>
            <span className="text-white ml-2 font-medium">
              {exportConfig.subtitle_format.toUpperCase()} {exportConfig.include_subtitles ? '✓' : '✗'}
            </span>
          </div>
          <div>
            <span className="text-gray-400">Credits Required:</span>
            <span className="text-emerald-400 ml-2 font-medium" data-testid="credits-required">
              {exportConfig.estimated_duration_seconds
                ? `${formatCredits(creditsForSeconds(exportConfig.estimated_duration_seconds))} ${exportConfig.resolution}`
                : `1 per minute of final video (${exportConfig.resolution})`}
            </span>
          </div>
        </div>
      </div>

      <div className="flex justify-between gap-3">
        {onBack && (
          <Button
            type="button"
            variant="outline"
            onClick={onBack}
            data-testid="back-to-metadata-btn"
          >
            ← Back to Metadata
          </Button>
        )}
        <Button
          onClick={onSubmit}
          className="flex-1 bg-gradient-to-r from-emerald-600 to-teal-600"
          data-testid="create-export-final-btn"
        >
          <Download className="w-4 h-4 mr-2" />
          Create Export Job
        </Button>
      </div>
    </div>
  );
}
