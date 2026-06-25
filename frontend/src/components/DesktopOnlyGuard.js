/**
 * Desktop Only Guard Component
 * Blocks mobile access for Creator One Cinema Studios
 */

import React from 'react';
import { isMobile, isDesktop, detectPlatform, PLATFORMS } from '@/utils/platformDetection';
import { Monitor, Smartphone, AlertTriangle } from 'lucide-react';

const DesktopOnlyGuard = ({ children }) => {
  const platform = detectPlatform();
  const mobile = isMobile();
  
  if (mobile || platform === PLATFORMS.TABLET) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center p-6">
        <div className="max-w-md text-center">
          <div className="mb-6 flex justify-center">
            <div className="relative">
              <Monitor className="w-24 h-24 text-purple-400" />
              <div className="absolute -bottom-2 -right-2 bg-red-500 rounded-full p-2">
                <Smartphone className="w-6 h-6 text-white" />
              </div>
            </div>
          </div>
          
          <h1 className="text-2xl font-bold text-white mb-4">
            Desktop Only
          </h1>
          
          <div className="bg-yellow-500/10 border border-yellow-500/30 rounded-lg p-4 mb-6">
            <div className="flex items-center gap-2 text-yellow-400 mb-2">
              <AlertTriangle className="w-5 h-5" />
              <span className="font-semibold">Creator One Cinema Studios requires a desktop</span>
            </div>
            <p className="text-gray-300 text-sm">
              For the best content creation experience, please access Creator One Cinema Studios from a desktop or laptop computer.
            </p>
          </div>
          
          <div className="space-y-3">
            <p className="text-gray-400 text-sm">
              Creator One Cinema Studios is optimized for larger screens with:
            </p>
            <ul className="text-left text-gray-300 text-sm space-y-2 bg-slate-800/50 rounded-lg p-4">
              <li className="flex items-center gap-2">
                <span className="text-purple-400">•</span>
                Advanced video editing tools
              </li>
              <li className="flex items-center gap-2">
                <span className="text-purple-400">•</span>
                Multi-track timeline
              </li>
              <li className="flex items-center gap-2">
                <span className="text-purple-400">•</span>
                AI-powered S.A.C.A.R.R. script tools
              </li>
              <li className="flex items-center gap-2">
                <span className="text-purple-400">•</span>
                Detailed analytics dashboard
              </li>
            </ul>
          </div>
          
          <div className="mt-8 pt-6 border-t border-slate-700">
            <p className="text-gray-500 text-xs">
              Want to watch content? Download the FlixSyncTV app!
            </p>
            <div className="flex justify-center gap-4 mt-4">
              <a href="#" className="text-purple-400 hover:text-purple-300 text-sm underline">
                App Store
              </a>
              <a href="#" className="text-purple-400 hover:text-purple-300 text-sm underline">
                Google Play
              </a>
            </div>
          </div>
        </div>
      </div>
    );
  }
  
  return children;
};

export default DesktopOnlyGuard;
