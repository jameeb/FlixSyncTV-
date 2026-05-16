/**
 * Maps legacy third-party AI model brand names to the equivalent CreatorOne
 * v4.0 layer name. v4.0 canonical engine names (FramePack, MagaHuman, Lynx,
 * OVI, SyncMaster, etc.) are intentionally NOT in this map — they pass
 * through unchanged because they are CreatorOne's own architecture
 * components and are the names the user expects to see.
 *
 * Only legacy/raw brand strings that should NEVER reach the UI are listed
 * here (LTX Studio, WAN 2.2, HoloCine, SkyReels, Lucy Edit, etc.).
 */

const LEGACY_BRAND_LABELS = {
  'ltx-studio': 'Cinematic Video Layer',
  'ltx_studio': 'Cinematic Video Layer',
  'ltx studio': 'Cinematic Video Layer',
  'ltxstudio': 'Cinematic Video Layer',
  'ltx': 'Cinematic Video Layer',

  'wan': 'Image-to-Video Layer',
  'wan-2.2': 'Image-to-Video Layer',
  'wan_2_2': 'Image-to-Video Layer',
  'wan 2.2': 'Image-to-Video Layer',

  'unianimate-dit': 'UniAnimate',
  'unianimate dit': 'UniAnimate',
  'unianimate_dit': 'UniAnimate',

  'holocine': 'Multi-Shot Narrative',
  'skyreels': 'SkyReel',
  'sky reels': 'SkyReel',

  'ovi video': 'OVI',
  'ovi-video': 'OVI',

  'stable-video-infinite': 'Infinite Length Generator',
  'stable video infinite': 'Infinite Length Generator',
  'svi': 'Infinite Length Generator',

  'mocha pro': 'Mocha',
  'mochapro': 'Mocha',

  'lucy-edit': 'Video Editor',
  'lucy edit': 'Video Editor',
  'lucyedit': 'Video Editor',
  'lucy': 'Video Editor',
};

/**
 * Convert any raw engine identifier to the user-facing v4.0 layer name.
 *
 * Behavior:
 * 1. If it's a known legacy third-party brand → returns the v4.0 layer name.
 * 2. Otherwise (already a v4.0 canonical name like "FramePack",
 *    "MagaHuman", "Lynx (Anchor)", "SyncMaster") → passes the input through
 *    UNCHANGED so original casing/parenthesis tags are preserved.
 */
export const humanizeModelName = (raw) => {
  if (!raw && raw !== 0) return 'Generation Layer';
  const original = String(raw).trim();
  const key = original.toLowerCase();
  if (LEGACY_BRAND_LABELS[key]) return LEGACY_BRAND_LABELS[key];

  const normalized = key.replace(/[_-]+/g, ' ').replace(/\s+/g, ' ');
  if (LEGACY_BRAND_LABELS[normalized]) return LEGACY_BRAND_LABELS[normalized];

  // v4.0 canonical name (or any unknown engine) — preserve original casing
  return original;
};

export default humanizeModelName;
