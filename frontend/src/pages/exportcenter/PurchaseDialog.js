import React from 'react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Card } from '@/components/ui/card';
import { Check } from 'lucide-react';

export default function PurchaseDialog({ open, onOpenChange, packs, onPurchase }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="bg-slate-900 border-slate-700 max-w-4xl" data-testid="purchase-modal">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold text-white">Export Packs</DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-4">
          {Object.entries(packs).map(([packId, pack]) => (
            <Card key={packId} className="p-6 bg-slate-800 border-slate-700" data-testid={`pack-${packId}`}>
              <div className="text-center mb-4">
                <h3 className="text-2xl font-bold text-white mb-2">{pack.count}× {pack.resolution}</h3>
                <div className="text-4xl font-bold text-emerald-400 mb-1">${pack.price}</div>
                <p className="text-sm text-gray-400">${(pack.price / pack.count).toFixed(2)} per export</p>
              </div>
              <ul className="space-y-2 mb-4 text-sm text-gray-300">
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-400" /><span>{pack.resolution} exports</span></li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-400" /><span>Filmhub-ready</span></li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-400" /><span>Auto metadata</span></li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-400" /><span>Subtitles included</span></li>
              </ul>
              <Button
                onClick={() => onPurchase(packId)}
                className="w-full"
                data-testid={`buy-pack-${packId}`}
              >
                Purchase Pack
              </Button>
            </Card>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}
