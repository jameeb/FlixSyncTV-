import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import {
  Clapperboard, Loader2, Play, Sparkles, Film, Palette, Monitor, Tv, Layers
} from 'lucide-react';

/**
 * OmniRenderCard — Dual-style fusion rendering UI.
 * All third-party engine names are intentionally hidden behind generic labels.
 */
export const OmniRenderCard = ({
  show, setShow,
  enabled, setEnabled,
  tier, setTier,
  style, setStyle,
  animeInspiration, setAnimeInspiration,
  liveActionInspiration, setLiveActionInspiration,
  samples, setSamples,
  job,
  submitting,
  onSubmit
}) => {
  return (
    <Card
      className="mb-6 border-gradient-to-r from-pink-500/30 via-purple-500/30 to-blue-500/30 bg-gradient-to-br from-pink-950/10 via-purple-950/10 to-blue-950/10"
      data-testid="omnirender-card"
    >
      <CardHeader>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Clapperboard className="h-5 w-5 text-pink-500" />
            <CardTitle className="text-transparent bg-clip-text bg-gradient-to-r from-pink-400 via-purple-400 to-blue-400">
              OmniRender Engine
            </CardTitle>
            <Badge className={tier === 'owner_full'
              ? 'bg-yellow-500/20 text-yellow-300 border-yellow-500/30'
              : 'bg-blue-500/20 text-blue-300 border-blue-500/30'}>
              {tier === 'owner_full' ? 'Owner Full' : 'Creator Lite'}
            </Badge>
          </div>
          <div className="flex items-center gap-2">
            <Switch checked={enabled} onCheckedChange={setEnabled} data-testid="omnirender-toggle" />
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShow(!show)}
              className="text-purple-400 hover:text-purple-300"
            >
              {show ? 'Hide' : 'Options'}
            </Button>
          </div>
        </div>
        <CardDescription className="text-gray-400">
          Dual-style fusion rendering: Anime (Ghibli, Ufotable, Trigger) + Live-Action (A24, Marvel, Legendary)
        </CardDescription>
      </CardHeader>

      {show && (
        <CardContent>
          <div className="space-y-4">
            {/* Tier */}
            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={() => setTier('creator_lite')}
                className={`p-4 rounded-lg border transition-all text-left ${
                  tier === 'creator_lite'
                    ? 'border-blue-500 bg-blue-500/20 text-white'
                    : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-blue-500/50'
                }`}
                data-testid="tier-creator"
              >
                <div className="flex items-center gap-2 mb-1">
                  <Monitor className="w-4 h-4 text-blue-400" />
                  <span className="font-semibold">Creator Lite</span>
                </div>
                <p className="text-xs text-gray-500">4 anime + 4 live-action layers, optimized speed</p>
              </button>
              <button
                onClick={() => setTier('owner_full')}
                className={`p-4 rounded-lg border transition-all text-left ${
                  tier === 'owner_full'
                    ? 'border-yellow-500 bg-yellow-500/20 text-white'
                    : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-yellow-500/50'
                }`}
                data-testid="tier-owner"
              >
                <div className="flex items-center gap-2 mb-1">
                  <Tv className="w-4 h-4 text-yellow-400" />
                  <span className="font-semibold">Owner Full</span>
                </div>
                <p className="text-xs text-gray-500">6 anime + 7 live-action layers, full infrastructure</p>
              </button>
            </div>

            {/* Style */}
            <div>
              <Label className="text-sm text-gray-400 mb-2 block">Render Style</Label>
              <div className="grid grid-cols-4 gap-2">
                {[
                  { id: 'adaptive', label: 'Adaptive', icon: Sparkles },
                  { id: 'anime', label: 'Anime', icon: Palette },
                  { id: 'live_action', label: 'Live-Action', icon: Film },
                  { id: 'hybrid', label: 'Hybrid', icon: Layers }
                ].map((s) => {
                  const Icon = s.icon;
                  return (
                    <button
                      key={s.id}
                      onClick={() => setStyle(s.id)}
                      className={`p-2 rounded-lg border text-center transition-all ${
                        style === s.id
                          ? 'border-purple-500 bg-purple-500/20 text-white'
                          : 'border-gray-700 bg-gray-800/50 text-gray-400 hover:border-purple-500/50'
                      }`}
                      data-testid={`style-${s.id}`}
                    >
                      <Icon className="w-4 h-4 mx-auto mb-1" />
                      <span className="text-xs">{s.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Inspirations */}
            <div className="grid grid-cols-2 gap-4">
              {(style === 'anime' || style === 'hybrid' || style === 'adaptive') && (
                <div>
                  <Label className="text-xs text-gray-400 mb-1 block">Anime Inspiration</Label>
                  <Select value={animeInspiration} onValueChange={setAnimeInspiration}>
                    <SelectTrigger className="bg-gray-800 border-gray-700" data-testid="anime-inspiration">
                      <SelectValue placeholder="Select studio style" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ghibli">Ghibli (Hand-painted)</SelectItem>
                      <SelectItem value="ufotable">Ufotable (Cinematic FX)</SelectItem>
                      <SelectItem value="trigger">Trigger (Bold, Explosive)</SelectItem>
                      <SelectItem value="mappa">MAPPA (Selective Realism)</SelectItem>
                      <SelectItem value="bones">Bones (Motion Clarity)</SelectItem>
                      <SelectItem value="kyoto">Kyoto Animation (Emotional)</SelectItem>
                      <SelectItem value="wit">Wit Studio (Atmospheric)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              )}
              {(style === 'live_action' || style === 'hybrid' || style === 'adaptive') && (
                <div>
                  <Label className="text-xs text-gray-400 mb-1 block">Live-Action Inspiration</Label>
                  <Select value={liveActionInspiration} onValueChange={setLiveActionInspiration}>
                    <SelectTrigger className="bg-gray-800 border-gray-700" data-testid="liveaction-inspiration">
                      <SelectValue placeholder="Select studio style" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="a24">A24 (Intimate, Artistic)</SelectItem>
                      <SelectItem value="marvel">Marvel (Clean VFX)</SelectItem>
                      <SelectItem value="legendary">Legendary (Epic Scale)</SelectItem>
                      <SelectItem value="warner">Warner Bros. (Dark, Dramatic)</SelectItem>
                      <SelectItem value="lucasfilm">Lucasfilm (Virtual Production)</SelectItem>
                      <SelectItem value="paramount">Paramount (Classic Depth)</SelectItem>
                      <SelectItem value="blumhouse">Blumhouse (Horror-Ready)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              )}
            </div>

            {/* Samples */}
            <div>
              <Label className="text-xs text-gray-400 mb-1 block">
                Render Samples: {samples}
                <span className="text-gray-500 ml-2">
                  (Max: {tier === 'owner_full' ? '4096' : '512'})
                </span>
              </Label>
              <input
                type="range"
                min={32}
                max={tier === 'owner_full' ? 4096 : 512}
                step={32}
                value={samples}
                onChange={(e) => setSamples(parseInt(e.target.value))}
                className="w-full accent-purple-500"
                data-testid="render-samples"
              />
            </div>

            {/* Submit */}
            <Button
              onClick={onSubmit}
              disabled={submitting || !enabled}
              className="w-full bg-gradient-to-r from-pink-600 via-purple-600 to-blue-600 hover:from-pink-700 hover:via-purple-700 hover:to-blue-700"
              data-testid="submit-render-btn"
            >
              {submitting ? (
                <><Loader2 className="w-4 h-4 mr-2 animate-spin" /> Submitting...</>
              ) : (
                <><Clapperboard className="w-4 h-4 mr-2" /> Submit to OmniRender</>
              )}
            </Button>

            {/* Job Status */}
            {job && (
              <div className="mt-3 p-3 bg-green-900/20 border border-green-500/30 rounded-lg">
                <div className="flex items-center gap-2 text-green-400 mb-2">
                  <Play className="w-4 h-4" />
                  <span className="font-medium">Render Job Submitted</span>
                </div>
                <div className="text-sm text-gray-400 space-y-1">
                  <p>Job ID: <span className="text-white font-mono">{job.job_id}</span></p>
                  <p>Tier: <span className="text-white">{job.tier}</span></p>
                  <p>Est. Time: <span className="text-white">{Math.round(job.estimated_time_seconds)}s</span></p>
                </div>
              </div>
            )}

            <div className="p-3 bg-gray-900/50 rounded-lg border border-gray-700/50">
              <h4 className="text-xs font-semibold text-gray-400 mb-2">OmniRender Pipeline:</h4>
              <ul className="text-xs text-gray-500 space-y-1">
                <li>• <span className="text-pink-400">Anime:</span> Painted Reality → Lighting → Detail → FX → Motion → Stylization</li>
                <li>• <span className="text-blue-400">Live-Action:</span> Natural Lighting → Depth → VFX → Scale → Mood → Virtual Production</li>
                <li>• <span className="text-purple-400">Infrastructure:</span> Distributed render farm with cloud-native scaling</li>
              </ul>
            </div>
          </div>
        </CardContent>
      )}
    </Card>
  );
};

export default OmniRenderCard;
