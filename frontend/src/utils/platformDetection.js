/**
 * Platform Detection Utility for FlixSyncTV
 * Detects device type, platform, and capabilities
 */

export const PLATFORMS = {
  WEB: 'web',
  ANDROID: 'android',
  IOS: 'ios',
  ROKU: 'roku',
  FIRE_TV: 'firetv',
  ANDROID_TV: 'androidtv',
  APPLE_TV: 'appletv',
  SMART_TV: 'smarttv',
  DESKTOP: 'desktop',
  MOBILE: 'mobile',
  TABLET: 'tablet'
};

export const detectPlatform = () => {
  const ua = navigator.userAgent.toLowerCase();
  
  // Check for TV platforms
  if (ua.includes('roku')) return PLATFORMS.ROKU;
  if (ua.includes('aftm') || ua.includes('aftt') || ua.includes('afts')) return PLATFORMS.FIRE_TV;
  if (ua.includes('android tv') || ua.includes('androidtv')) return PLATFORMS.ANDROID_TV;
  if (ua.includes('appletv')) return PLATFORMS.APPLE_TV;
  if (ua.includes('smart-tv') || ua.includes('smarttv') || ua.includes('webos') || ua.includes('tizen')) return PLATFORMS.SMART_TV;
  
  // Check for mobile platforms
  if (/android/.test(ua) && !/mobile/.test(ua)) return PLATFORMS.TABLET;
  if (/android/.test(ua)) return PLATFORMS.ANDROID;
  if (/ipad/.test(ua)) return PLATFORMS.TABLET;
  if (/iphone|ipod/.test(ua)) return PLATFORMS.IOS;
  
  // Check for desktop
  if (/windows|macintosh|linux/.test(ua) && !/mobile/.test(ua)) return PLATFORMS.DESKTOP;
  
  return PLATFORMS.WEB;
};

export const getDeviceType = () => {
  const platform = detectPlatform();
  
  if ([PLATFORMS.ROKU, PLATFORMS.FIRE_TV, PLATFORMS.ANDROID_TV, PLATFORMS.APPLE_TV, PLATFORMS.SMART_TV].includes(platform)) {
    return 'tv';
  }
  if ([PLATFORMS.ANDROID, PLATFORMS.IOS].includes(platform)) {
    return 'mobile';
  }
  if (platform === PLATFORMS.TABLET) {
    return 'tablet';
  }
  return 'desktop';
};

export const isTVPlatform = () => {
  return getDeviceType() === 'tv';
};

export const isMobile = () => {
  return getDeviceType() === 'mobile' || getDeviceType() === 'tablet';
};

export const isDesktop = () => {
  return getDeviceType() === 'desktop';
};

export const supportsTouch = () => {
  return 'ontouchstart' in window || navigator.maxTouchPoints > 0;
};

export const supportsDPad = () => {
  // TV platforms typically use D-pad navigation
  return isTVPlatform();
};

export const getScreenSize = () => {
  return {
    width: window.innerWidth,
    height: window.innerHeight,
    isLandscape: window.innerWidth > window.innerHeight
  };
};

export const isPWA = () => {
  return window.matchMedia('(display-mode: standalone)').matches ||
         window.navigator.standalone === true ||
         document.referrer.includes('android-app://');
};

export const canInstallPWA = () => {
  return 'BeforeInstallPromptEvent' in window || 
         ('serviceWorker' in navigator && !isPWA());
};

// Platform-specific features
export const platformFeatures = {
  [PLATFORMS.ROKU]: {
    supportsHLS: true,
    supports4K: true,
    supportsDolbyVision: false,
    maxBitrate: 25000000,
    preferredCodec: 'h264'
  },
  [PLATFORMS.FIRE_TV]: {
    supportsHLS: true,
    supports4K: true,
    supportsDolbyVision: true,
    maxBitrate: 40000000,
    preferredCodec: 'hevc'
  },
  [PLATFORMS.ANDROID_TV]: {
    supportsHLS: true,
    supports4K: true,
    supportsDolbyVision: true,
    maxBitrate: 40000000,
    preferredCodec: 'hevc'
  },
  [PLATFORMS.ANDROID]: {
    supportsHLS: true,
    supports4K: false,
    supportsDolbyVision: false,
    maxBitrate: 15000000,
    preferredCodec: 'h264'
  },
  [PLATFORMS.IOS]: {
    supportsHLS: true,
    supports4K: true,
    supportsDolbyVision: true,
    maxBitrate: 25000000,
    preferredCodec: 'hevc'
  },
  [PLATFORMS.WEB]: {
    supportsHLS: true,
    supports4K: true,
    supportsDolbyVision: false,
    maxBitrate: 20000000,
    preferredCodec: 'h264'
  }
};

export const getPlatformFeatures = () => {
  const platform = detectPlatform();
  return platformFeatures[platform] || platformFeatures[PLATFORMS.WEB];
};
