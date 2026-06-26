import React, { useState } from 'react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Checkbox } from '@/components/ui/checkbox';
import { Switch } from '@/components/ui/switch';
import { Camera, Compass, Music, Zap, Download } from 'lucide-react';
import {
  CAMERA_BODIES, LENS_GROUPS, STYLE_ANCHORS,
  MOTION_PRESETS, AUDIO_LAYERS, PACKSHOT_ZONES, FX_PRESETS, RESOLUTIONS,
} from './constants';

export default function ControlTabs({
  shot, onPatchShot,
  audio, onPatchAudio,
  activeFx, onToggleFx,
  packshotZones, onTogglePackshot,
  onExport,
}) {
  const [active, setActive] = useState('camera');

  if (!shot) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur p-6 text-center text-gray-500 text-xs" data-testid="control-tabs-empty">
        Select a shot in the timeline to edit its camera · motion · audio · effects · output.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 backdrop-blur" data-testid="control-tabs">
      <Tabs value={active} onValueChange={setActive}>
        <TabsList className="grid grid-cols-5 bg-slate-950 border-b border-slate-800 rounded-t-xl rounded-b-none w-full h-auto p-0">
          <TabTrigger value="camera" icon={Camera} label="Camera" />
          <TabTrigger value="motion" icon={Compass} label="Motion" />
          <TabTrigger value="audio" icon={Music} label="Audio" />
          <TabTrigger value="effects" icon={Zap} label="Effects" />
          <TabTrigger value="output" icon={Download} label="Output" />
        </TabsList>

        <TabsContent value="camera" className="p-4 m-0">
          <CameraPanel shot={shot} onPatchShot={onPatchShot} />
        </TabsContent>
        <TabsContent value="motion" className="p-4 m-0">
          <MotionPanel shot={shot} onPatchShot={onPatchShot} />
        </TabsContent>
        <TabsContent value="audio" className="p-4 m-0">
          <AudioPanel
            audio={audio}
            onPatchAudio={onPatchAudio}
            packshotZones={packshotZones}
            onTogglePackshot={onTogglePackshot}
          />
        </TabsContent>
        <TabsContent value="effects" className="p-4 m-0">
          <EffectsPanel activeFx={activeFx} onToggleFx={onToggleFx} />
        </TabsContent>
        <TabsContent value="output" className="p-4 m-0">
          <OutputPanel shot={shot} onPatchShot={onPatchShot} onExport={onExport} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function TabTrigger({ value, icon: Icon, label }) {
  return (
    <TabsTrigger
      value={value}
      className="data-[state=active]:bg-slate-900 data-[state=active]:text-cyan-300 data-[state=active]:border-b-2 data-[state=active]:border-cyan-400 text-gray-400 rounded-none h-10 text-xs gap-1.5 uppercase tracking-wider"
      data-testid={`control-tab-${value}`}
    >
      <Icon className="w-3.5 h-3.5" />
      {label}
    </TabsTrigger>
  );
}

function Label({ children }) {
  return <div className="text-[10px] uppercase tracking-wider text-gray-400 mb-1">{children}</div>;
}

// ── Camera tab ──
function CameraPanel({ shot, onPatchShot }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      <div>
        <Label>Camera Body</Label>
        <Select value={shot.camera_body} onValueChange={(v) => onPatchShot({ camera_body: v })}>
          <SelectTrigger className="bg-slate-950 border-slate-800 text-white text-xs h-8" data-testid="camera-body-select">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {CAMERA_BODIES.map((b) => (
              <SelectItem key={b.id} value={b.id} className="text-xs">{b.label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div>
        <Label>Lens</Label>
        <Select value={String(shot.lens_mm)} onValueChange={(v) => onPatchShot({ lens_mm: parseInt(v, 10) })}>
          <SelectTrigger className="bg-slate-950 border-slate-800 text-white text-xs h-8" data-testid="camera-lens-select">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {LENS_GROUPS.map((g) => (
              <React.Fragment key={g.group}>
                <div className="px-2 py-1 text-[10px] uppercase tracking-wider text-gray-400">
                  {g.group} ({g.range}) — {g.use}
                </div>
                {g.options.map((o) => (
                  <SelectItem key={o.mm} value={String(o.mm)} className="text-xs">{o.mm}mm</SelectItem>
                ))}
              </React.Fragment>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div>
        <Label>Style Anchor</Label>
        <Select value={shot.style} onValueChange={(v) => onPatchShot({ style: v })}>
          <SelectTrigger className="bg-slate-950 border-slate-800 text-white text-xs h-8" data-testid="camera-style-select">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {STYLE_ANCHORS.map((s) => (
              <SelectItem key={s.id} value={s.id} className="text-xs">{s.label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
    </div>
  );
}

// ── Motion tab ──
function MotionPanel({ shot, onPatchShot }) {
  return (
    <div>
      <Label>Movement Grid</Label>
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
        {MOTION_PRESETS.map((m) => {
          const active = shot.movement === m;
          return (
            <button
              key={m}
              onClick={() => onPatchShot({ movement: m })}
              className={`text-xs py-2 rounded border transition-colors ${
                active
                  ? 'border-cyan-400 bg-cyan-500/15 text-cyan-200'
                  : 'border-slate-800 bg-slate-950 text-gray-400 hover:border-cyan-400/50'
              }`}
              data-testid={`motion-${m.toLowerCase().replace(/ /g, '-')}`}
            >
              {m}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ── Audio tab ──
function AudioPanel({ audio, onPatchAudio, packshotZones, onTogglePackshot }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      <div>
        <div className="flex items-center justify-between mb-3">
          <Label>Native Sound</Label>
          <Switch
            checked={audio.native_sound}
            onCheckedChange={(v) => onPatchAudio({ native_sound: v })}
            data-testid="audio-native-sound-toggle"
          />
        </div>
        <div className="space-y-2">
          {AUDIO_LAYERS.map((l) => (
            <div key={l.id} className="flex items-center gap-2">
              <Checkbox
                id={`audio-${l.id}`}
                checked={!!audio[l.id]}
                onCheckedChange={(v) => onPatchAudio({ [l.id]: !!v })}
                data-testid={`audio-${l.id}-checkbox`}
              />
              <label htmlFor={`audio-${l.id}`} className="text-xs text-white cursor-pointer">{l.label}</label>
            </div>
          ))}
        </div>
      </div>

      <div>
        <Label>Packshot / Frame Zones</Label>
        <p className="text-[10px] text-gray-500 mb-2">Reserve frame area for logos · product · titles.</p>
        <div className="grid grid-cols-3 gap-1.5">
          {PACKSHOT_ZONES.map((z) => {
            const on = packshotZones.has(z.id);
            return (
              <button
                key={z.id}
                onClick={() => onTogglePackshot(z.id)}
                className={`text-[11px] py-2 rounded border ${
                  on
                    ? 'border-emerald-400 bg-emerald-500/15 text-emerald-200'
                    : 'border-slate-800 bg-slate-950 text-gray-400 hover:border-emerald-400/50'
                }`}
                data-testid={`packshot-${z.id}`}
              >
                {z.label}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// ── Effects tab ──
function EffectsPanel({ activeFx, onToggleFx }) {
  return (
    <div>
      <Label>FX Stack</Label>
      <div className="flex flex-wrap gap-2">
        {FX_PRESETS.map((fx) => {
          const on = activeFx.has(fx.id);
          return (
            <button
              key={fx.id}
              onClick={() => onToggleFx(fx.id)}
              className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                on
                  ? 'border-rose-400 bg-rose-500/20 text-rose-200'
                  : 'border-slate-800 bg-slate-950 text-gray-400 hover:border-rose-400/50'
              }`}
              data-testid={`fx-${fx.id}`}
            >
              {fx.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ── Output tab ──
function OutputPanel({ shot, onPatchShot, onExport }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
      <div>
        <Label>Resolution</Label>
        <Select value={shot.resolution} onValueChange={(v) => onPatchShot({ resolution: v })}>
          <SelectTrigger className="bg-slate-950 border-slate-800 text-white text-xs h-8" data-testid="output-resolution-select">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {RESOLUTIONS.map((r) => (
              <SelectItem key={r.id} value={r.id} className="text-xs">{r.label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div>
        <Label>Duration (s)</Label>
        <Select
          value={String(shot.duration_seconds)}
          onValueChange={(v) => onPatchShot({ duration_seconds: parseInt(v, 10) })}
        >
          <SelectTrigger className="bg-slate-950 border-slate-800 text-white text-xs h-8" data-testid="output-duration-select">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {[3, 5, 8, 10, 15, 20, 30].map((d) => (
              <SelectItem key={d} value={String(d)} className="text-xs">{d}s</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <button
        onClick={onExport}
        className="bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 rounded-md text-xs text-white py-2 px-3 h-8 flex items-center justify-center gap-1.5"
        data-testid="output-export-btn"
      >
        <Download className="w-3.5 h-3.5" />
        Export Scene Pack
      </button>
    </div>
  );
}
