// Shared constants for the Studio Workspace control panels.

export const CAMERA_BODIES = [
  { id: 'digital-cinema', label: 'Digital Cinema Camera' },
  { id: 'studio', label: 'Studio Camera' },
  { id: 'imax', label: 'IMAX Style' },
  { id: 'virtual', label: 'Virtual Camera' },
];

export const LENS_GROUPS = [
  {
    group: 'Wide',
    range: '18–24mm',
    use: 'Scale · Action · Environment',
    options: [{ mm: 18 }, { mm: 21 }, { mm: 24 }],
  },
  {
    group: 'Standard',
    range: '35–50mm',
    use: 'Dialogue · Realism',
    options: [{ mm: 35 }, { mm: 40 }, { mm: 50 }],
  },
  {
    group: 'Telephoto',
    range: '85–200mm',
    use: 'Emotion · Power · Compression',
    options: [{ mm: 85 }, { mm: 135 }, { mm: 200 }],
  },
];

export const STYLE_ANCHORS = [
  { id: 'arri', label: 'ARRI Cinematic' },
  { id: 'panavision', label: 'Panavision' },
  { id: 'documentary', label: 'Documentary' },
  { id: 'anime', label: 'Anime Cinematic' },
  { id: 'epic-fantasy', label: 'Epic Fantasy' },
];

export const MOTION_PRESETS = [
  'Orbit', 'Tracking', 'Dolly In', 'Dolly Out',
  'Tilt Up', 'Tilt Down', 'Crane', 'Handheld',
  'Drone', 'Push In',
];

export const AUDIO_LAYERS = [
  { id: 'dialogue', label: 'Dialogue' },
  { id: 'music', label: 'Music' },
  { id: 'ambience', label: 'Ambience' },
  { id: 'effects', label: 'Effects' },
];

export const PACKSHOT_ZONES = [
  { id: 'left', label: 'Left Third' },
  { id: 'center', label: 'Center' },
  { id: 'right', label: 'Right Third' },
];

export const FX_PRESETS = [
  { id: 'film-grain', label: 'Film Grain' },
  { id: 'lens-flare', label: 'Lens Flare' },
  { id: 'teal-orange', label: 'Teal / Orange Grade' },
  { id: 'volumetric-fog', label: 'Volumetric Fog' },
  { id: 'bloom', label: 'Bloom' },
  { id: 'chromatic', label: 'Chromatic Aberration' },
];

export const RESOLUTIONS = [
  { id: '1080p', label: '1080p (1920×1080)', cost: 1 },
  { id: '1440p', label: '1440p (2560×1440)', cost: 2 },
  { id: '4k', label: '4K (3840×2160)', cost: 4 },
  { id: '5k-21x9', label: '5K 21:9 (5120×2160)', cost: 6 },
];

export const DEFAULT_SHOT = () => ({
  shot_id: crypto.randomUUID(),
  shot_label: 'New Shot',
  duration_seconds: 8,
  camera_body: 'digital-cinema',
  lens_mm: 35,
  movement: 'Tracking',
  character_id: null,
  emotion: 'neutral',
  resolution: '1080p',
  style: 'arri',
});
