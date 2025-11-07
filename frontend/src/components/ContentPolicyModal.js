import React, { useState, useEffect } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { ScrollArea } from '@/components/ui/scroll-area';
import { AlertTriangle, ShieldCheck, CheckCircle } from 'lucide-react';
import { toast } from 'sonner';

const ContentPolicyModal = ({ open, onOpenChange, onAccept, api }) => {
  const [policy, setPolicy] = useState(null);
  const [accepted, setAccepted] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (open) {
      loadPolicy();
    }
  }, [open]);

  const loadPolicy = async () => {
    try {
      const res = await api.get('/moderation/content-policy');
      setPolicy(res.data);
    } catch (err) {
      toast.error('Failed to load content policy');
    } finally {
      setLoading(false);
    }
  };

  const handleAccept = () => {
    if (accepted) {
      onAccept();
      onOpenChange(false);
    }
  };

  if (loading || !policy) {
    return null;
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="bg-slate-900 border-slate-700 max-w-3xl max-h-[90vh]">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold text-white flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-blue-400" />
            Content Policy & Guidelines
          </DialogTitle>
        </DialogHeader>

        <ScrollArea className="h-[500px] pr-4">
          <div className="space-y-6 text-gray-300">
            {/* Version */}
            <div className="text-sm text-gray-500">
              Version {policy.version} - Last updated: {policy.last_updated}
            </div>

            {/* Ownership */}
            <div>
              <h3 className="text-lg font-semibold text-white mb-2 flex items-center gap-2">
                <CheckCircle className="w-5 h-5 text-green-400" />
                Content Ownership
              </h3>
              <p className="text-gray-400">{policy.guidelines.ownership}</p>
            </div>

            {/* Prohibited Content */}
            <div>
              <h3 className="text-lg font-semibold text-white mb-2 flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-red-400" />
                Prohibited Content
              </h3>
              <ul className="list-disc list-inside space-y-1 text-gray-400">
                {policy.guidelines.prohibited_content.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>

            {/* Restricted Content */}
            <div>
              <h3 className="text-lg font-semibold text-white mb-2 flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-yellow-400" />
                Restricted Content (18+ Verification Required)
              </h3>
              <ul className="list-disc list-inside space-y-1 text-gray-400">
                {policy.guidelines.restricted_content.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>

            {/* Allowed Content */}
            <div>
              <h3 className="text-lg font-semibold text-white mb-2 flex items-center gap-2">
                <CheckCircle className="w-5 h-5 text-green-400" />
                Allowed Content
              </h3>
              <ul className="list-disc list-inside space-y-1 text-gray-400">
                {policy.guidelines.allowed_content.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>

            {/* Content Ratings */}
            <div>
              <h3 className="text-lg font-semibold text-white mb-3">Content Ratings</h3>
              <div className="grid grid-cols-2 gap-3">
                {Object.entries(policy.ratings).map(([rating, description]) => (
                  <div key={rating} className="p-3 bg-slate-800 rounded-lg">
                    <span className="font-semibold text-white">{rating}</span>
                    <p className="text-xs text-gray-400 mt-1">{description}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Strike System */}
            <div>
              <h3 className="text-lg font-semibold text-white mb-2">Strike System</h3>
              <div className="space-y-2">
                {Object.entries(policy.strikes_system).map(([level, description]) => (
                  <div key={level} className="flex items-start gap-2">
                    <span className="text-yellow-400 font-semibold capitalize">{level}:</span>
                    <span className="text-gray-400">{description}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Monetization */}
            <div>
              <h3 className="text-lg font-semibold text-white mb-2">Monetization Requirements</h3>
              <ul className="list-disc list-inside space-y-1 text-gray-400">
                {policy.monetization_requirements.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </ScrollArea>

        {/* Acceptance */}
        <div className="border-t border-slate-700 pt-4">
          <div className="flex items-center space-x-2 mb-4">
            <Checkbox
              id="accept-policy"
              checked={accepted}
              onCheckedChange={setAccepted}
            />
            <label
              htmlFor="accept-policy"
              className="text-sm text-white cursor-pointer"
            >
              I have read and agree to the Content Policy and Guidelines
            </label>
          </div>

          <Button
            onClick={handleAccept}
            disabled={!accepted}
            className="w-full bg-gradient-to-r from-blue-600 to-purple-600"
          >
            Accept and Continue
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default ContentPolicyModal;
