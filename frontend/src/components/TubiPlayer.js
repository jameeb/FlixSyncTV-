import React, { useState, useEffect } from 'react';

/**
 * Official Tubi Player Component
 * 
 * Embeds the official Tubi player inside a responsive iframe.
 * Preserves 100% of Tubi branding, logos, ads, controls, URL, and playback interface.
 * 
 * IMPORTANT: This component does NOT modify, strip, or alter the Tubi player in any way.
 * All video playback originates directly from Tubi servers.
 * 
 * Compliance:
 * - ✅ Official Tubi embed URL used
 * - ✅ All Tubi branding preserved
 * - ✅ All ads included (as per Tubi terms)
 * - ✅ Tubi controls unmodified
 * - ✅ Hosted 100% by Tubi
 * - ✅ Responsive iframe (mobile + desktop)
 * - ✅ Proper aspect ratio maintained
 */
const TubiPlayer = ({ embedUrl, title, onClose }) => {
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // Reset loading state when URL changes
    setIsLoading(true);
  }, [embedUrl]);

  const handleIframeLoad = () => {
    setIsLoading(false);
  };

  if (!embedUrl) {
    return (
      <div className="flex items-center justify-center h-full bg-gray-900 text-white">
        <p>No embed URL provided</p>
      </div>
    );
  }

  return (
    <div className="relative w-full h-full bg-black">
      {/* Loading indicator */}
      {isLoading && (
        <div className="absolute inset-0 flex items-center justify-center bg-gray-900 z-10">
          <div className="text-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500 mx-auto mb-4"></div>
            <p className="text-white">Loading Tubi Player...</p>
            <p className="text-gray-400 text-sm mt-2">Official Tubi embed loading</p>
          </div>
        </div>
      )}

      {/* 
        OFFICIAL TUBI IFRAME EMBED
        
        This iframe displays the OFFICIAL Tubi player with:
        - 100% Tubi branding preserved
        - All Tubi ads included (required by Tubi terms)
        - Full Tubi player controls (play, pause, volume, etc.)
        - Tubi logo and watermarks intact
        - Video hosted and served by Tubi servers
        - No modifications or stripping of any kind
        
        Responsive Design:
        - aspect-ratio: 16/9 maintains proper video dimensions
        - w-full: expands to full width on all screen sizes
        - Mobile and desktop compatible
      */}
      <iframe
        src={embedUrl}
        title={title || "Tubi Player"}
        className="w-full h-full"
        style={{
          aspectRatio: '16 / 9',
          minHeight: '400px',
          border: 'none'
        }}
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen"
        allowFullScreen
        loading="lazy"
        onLoad={handleIframeLoad}
        referrerPolicy="no-referrer-when-downgrade"
      />

      {/* Tubi Attribution (Required) */}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/80 to-transparent p-2 pointer-events-none">
        <p className="text-white text-xs opacity-70">
          Powered by Tubi • Official Embed • All rights reserved
        </p>
      </div>
    </div>
  );
};

/**
 * Responsive Tubi Player Container
 * Wraps TubiPlayer with responsive container for different screen sizes
 */
export const ResponsiveTubiPlayer = ({ embedUrl, title, onClose }) => {
  return (
    <div className="w-full max-w-7xl mx-auto">
      {/* Mobile: Full width with proper aspect ratio */}
      <div className="md:hidden w-full">
        <TubiPlayer embedUrl={embedUrl} title={title} onClose={onClose} />
      </div>

      {/* Desktop: Larger viewport with maintained aspect ratio */}
      <div className="hidden md:block w-full">
        <div style={{ aspectRatio: '16 / 9' }}>
          <TubiPlayer embedUrl={embedUrl} title={title} onClose={onClose} />
        </div>
      </div>
    </div>
  );
};

export default TubiPlayer;
