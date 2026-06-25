import React from 'react';
import { Card } from '@/components/ui/card';
import { Film, Sparkles } from 'lucide-react';

export default function CreditsCard({ credits }) {
  return (
    <Card className="p-6 bg-slate-900/50 border-slate-700 mb-8" data-testid="export-credits-card">
      <h3 className="text-lg font-semibold text-white mb-4">Export Credits</h3>
      <div className="grid grid-cols-2 gap-6">
        <div className="flex items-center justify-between p-4 bg-slate-800 rounded-lg">
          <div>
            <p className="text-gray-400 text-sm">1080p Exports</p>
            <p className="text-2xl font-bold text-white" data-testid="credits-1080p">
              {credits['1080p_remaining']}
            </p>
          </div>
          <Film className="w-8 h-8 text-blue-400" />
        </div>
        <div className="flex items-center justify-between p-4 bg-slate-800 rounded-lg">
          <div>
            <p className="text-gray-400 text-sm">4K Exports</p>
            <p className="text-2xl font-bold text-white" data-testid="credits-4k">
              {credits['4k_remaining']}
            </p>
          </div>
          <Sparkles className="w-8 h-8 text-purple-400" />
        </div>
      </div>
    </Card>
  );
}
