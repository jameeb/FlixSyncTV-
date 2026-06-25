import React from 'react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Checkbox } from '@/components/ui/checkbox';
import { Download, Film } from 'lucide-react';

export default function FormatQualityTab({ exportConfig, setExportConfig, onSubmit }) {
  const update = (patch) => setExportConfig({ ...exportConfig, ...patch });

  return (
    <form onSubmit={onSubmit} className="space-y-6">
      <div className="space-y-4">
        <h3 className="text-lg font-semibold text-white flex items-center gap-2">
          <Film className="w-5 h-5 text-emerald-400" />
          Video Settings
        </h3>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label className="text-gray-300">Resolution</Label>
            <Select value={exportConfig.resolution} onValueChange={(v) => update({ resolution: v })}>
              <SelectTrigger className="bg-slate-800 border-slate-700 text-white" data-testid="resolution-select">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="1080p">
                  <div className="flex flex-col">
                    <span className="font-semibold">1080p Full HD</span>
                    <span className="text-xs text-gray-400">1920×1080 • Standard</span>
                  </div>
                </SelectItem>
                <SelectItem value="4K">
                  <div className="flex flex-col">
                    <span className="font-semibold">4K Ultra HD</span>
                    <span className="text-xs text-gray-400">3840×2160 • Premium</span>
                  </div>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label className="text-gray-300">Video Codec</Label>
            <Select value={exportConfig.video_codec} onValueChange={(v) => update({ video_codec: v })}>
              <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="h264">
                  <div className="flex flex-col">
                    <span className="font-semibold">H.264</span>
                    <span className="text-xs text-gray-400">Standard • Smaller file size</span>
                  </div>
                </SelectItem>
                <SelectItem value="prores_hq">
                  <div className="flex flex-col">
                    <span className="font-semibold">ProRes 422 HQ</span>
                    <span className="text-xs text-gray-400">Professional • Filmhub preferred</span>
                  </div>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <h3 className="text-lg font-semibold text-white">Audio Settings</h3>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label className="text-gray-300">Audio Format</Label>
            <Select value={exportConfig.audio_codec} onValueChange={(v) => update({ audio_codec: v })}>
              <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="aac_stereo">
                  <div className="flex flex-col">
                    <span className="font-semibold">AAC Stereo</span>
                    <span className="text-xs text-gray-400">2 channels • Standard</span>
                  </div>
                </SelectItem>
                <SelectItem value="aac_5.1">
                  <div className="flex flex-col">
                    <span className="font-semibold">AAC 5.1 Surround</span>
                    <span className="text-xs text-gray-400">6 channels • Cinema</span>
                  </div>
                </SelectItem>
                <SelectItem value="pcm_stereo">
                  <div className="flex flex-col">
                    <span className="font-semibold">PCM Stereo</span>
                    <span className="text-xs text-gray-400">Uncompressed • Highest quality</span>
                  </div>
                </SelectItem>
                <SelectItem value="pcm_5.1">
                  <div className="flex flex-col">
                    <span className="font-semibold">PCM 5.1 Surround</span>
                    <span className="text-xs text-gray-400">Uncompressed • Cinema quality</span>
                  </div>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label className="text-gray-300">Subtitle Format</Label>
            <Select value={exportConfig.subtitle_format} onValueChange={(v) => update({ subtitle_format: v })}>
              <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="srt">
                  <div className="flex flex-col">
                    <span className="font-semibold">SRT (SubRip)</span>
                    <span className="text-xs text-gray-400">Universal support</span>
                  </div>
                </SelectItem>
                <SelectItem value="vtt">
                  <div className="flex flex-col">
                    <span className="font-semibold">VTT (WebVTT)</span>
                    <span className="text-xs text-gray-400">Web standard</span>
                  </div>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        <div className="flex items-center space-x-2 p-3 bg-slate-800 rounded-lg border border-slate-700">
          <Checkbox
            id="subtitles"
            checked={exportConfig.include_subtitles}
            onCheckedChange={(checked) => update({ include_subtitles: checked })}
          />
          <label htmlFor="subtitles" className="text-white text-sm cursor-pointer">
            Auto-sync subtitles (Filmhub requirement)
          </label>
        </div>
      </div>

      <Button
        type="submit"
        className="w-full bg-gradient-to-r from-emerald-600 to-teal-600"
        data-testid="create-export-submit-btn"
      >
        <Download className="w-4 h-4 mr-2" />
        Continue to Metadata
      </Button>
    </form>
  );
}
