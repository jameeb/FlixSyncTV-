/**
 * Shared mapping from raw backend AI engine identifiers to generic, user-facing
 * layer names. Per CreatorOne v4.0 spec, the UI never exposes which underlying
 * AI model is being used. Instead we show functional layer names.
 *
 * Use `humanizeModelName(rawName)` everywhere a backend model identifier might
 * surface to the UI (job progress, pipeline visualizations, status text, etc.).
 */

const RAW_LABELS = {
  // Video gen engines
  'ltx-studio': 'Cinematic Video Layer',
  'ltx_studio': 'Cinematic Video Layer',
  'ltxstudio': 'Cinematic Video Layer',
  'ltx studio': 'Cinematic Video Layer',
  'ltx': 'Cinematic Video Layer',
  'wan': 'Image-to-Video Layer',
  'wan-2.2': 'Image-to-Video Layer',
  'wan_2_2': 'Image-to-Video Layer',
  'wan 2.2': 'Image-to-Video Layer',
  'unianimate': 'Performance Animation',
  'unianimate-dit': 'Performance Animation',
  'unianimate dit': 'Performance Animation',
  'unianimate_dit': 'Performance Animation',
  'holocine': 'Multi-Shot Narrative',
  'skyreels': 'Facial Performance',
  'skyreel': 'Facial Performance',
  'sky reels': 'Facial Performance',
  'ovi': 'Audio-Driven Sync',
  'ovi video': 'Audio-Driven Sync',
  'ovi-video': 'Audio-Driven Sync',
  'stable-video-infinite': 'Infinite Length Generator',
  'stable video infinite': 'Infinite Length Generator',
  'svi': 'Infinite Length Generator',
  'mocha': 'Character Replacement',
  'mochapro': 'Character Replacement',
  'mocha pro': 'Character Replacement',
  'framepack': 'Frame Prediction',
  'frame pack': 'Frame Prediction',
  'lynx': 'Identity Preservation',
  'lucy-edit': 'Video Editor',
  'lucy edit': 'Video Editor',
  'lucyedit': 'Video Editor',
  'lucy': 'Video Editor',
  // Physical / 3D
  'blender': 'Physical Reality Engine',
  'gptblender': 'Physical Reality Engine',
  'gpt blender': 'Physical Reality Engine',
  'physical_realism': 'Physical Realism Layer',
  // Audio
  'heartmula': 'Soundtrack Composer',
  'heartlib': 'Soundtrack Composer',
  // Continuity / output
  'skyreel-continuity': 'Scene Continuity Layer',
  'longlive': 'Story Memory Layer',
  'open-sora': 'Motion Execution',
  'open_sora': 'Motion Execution',
  'opensora': 'Motion Execution',
  'fastvideo': 'Acceleration Layer',
  'numina': 'Script Reasoning',
  'awesome-claude-prompts': 'Intent Understanding',
  'awesome_claude_prompts': 'Intent Understanding',
  'magahuman': 'Human Synthesis',
  'devinic_magahuman': 'Human Synthesis',
  'multishot': 'Cinematic Planning',
  'multishot-generator': 'Cinematic Planning',
  'realismotion': 'Motion Path Layer',
  'ffgo': 'First Frame Layer',
  'syncmaster': 'Facial Output Layer',
  'emotionsync': 'Emotion Layer',
  'omnivoice': 'Voice Intelligence',
};

/**
 * Convert any raw backend AI engine identifier to a generic, user-facing label.
 * Falls back to a Title-Cased version of the raw input if not in the map.
 */
export const humanizeModelName = (raw) => {
  if (!raw && raw !== 0) return 'Generation Layer';
  const key = String(raw).trim().toLowerCase();
  if (RAW_LABELS[key]) return RAW_LABELS[key];

  // Try collapsing punctuation
  const normalized = key.replace(/[_-]+/g, ' ').replace(/\s+/g, ' ');
  if (RAW_LABELS[normalized]) return RAW_LABELS[normalized];

  // Title-case fallback (keeps unknown engines somewhat readable but generic)
  return normalized
    .split(' ')
    .map((w) => (w ? w[0].toUpperCase() + w.slice(1) : ''))
    .join(' ');
};

export default humanizeModelName;
