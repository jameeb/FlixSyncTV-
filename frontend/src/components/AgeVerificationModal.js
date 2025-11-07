import React, { useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { AlertCircle, CheckCircle, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';

const AgeVerificationModal = ({ open, onOpenChange, onVerified, api }) => {
  const [dateOfBirth, setDateOfBirth] = useState('');
  const [loading, setLoading] = useState(false);
  const [verified, setVerified] = useState(false);

  const handleVerify = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const res = await api.post('/moderation/verify-age', {
        date_of_birth: dateOfBirth
      });

      if (res.data.verified) {
        setVerified(true);
        toast.success('Age verified! You can now access 18+ content');
        setTimeout(() => {
          onVerified();
          onOpenChange(false);
        }, 2000);
      } else {
        toast.error('Age verification failed. You must be 18+ to access this content.');
      }
    } catch (err) {
      toast.error('Verification failed: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="bg-slate-900 border-slate-700 max-w-md">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold text-white flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-yellow-400" />
            Age Verification Required
          </DialogTitle>
          <DialogDescription className="text-gray-400">
            This content is rated 18+ and requires age verification
          </DialogDescription>
        </DialogHeader>

        {!verified ? (
          <form onSubmit={handleVerify} className="space-y-4">
            <div className="p-4 bg-yellow-900/20 border border-yellow-800 rounded-lg">
              <p className="text-yellow-300 text-sm flex items-start gap-2">
                <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                <span>
                  You must be 18 years or older to access NSFW/Adult content on this platform.
                </span>
              </p>
            </div>

            <div>
              <Label htmlFor="dob" className="text-gray-300">
                Date of Birth
              </Label>
              <Input
                id="dob"
                type="date"
                value={dateOfBirth}
                onChange={(e) => setDateOfBirth(e.target.value)}
                className="bg-slate-800 border-slate-700 text-white"
                required
                max={new Date().toISOString().split('T')[0]}
              />
              <p className="text-xs text-gray-500 mt-1">
                Your date of birth is used only for age verification
              </p>
            </div>

            <div className="p-3 bg-slate-800 border border-slate-700 rounded-lg text-xs text-gray-400">
              <p className="font-semibold text-white mb-2">By verifying your age, you confirm:</p>
              <ul className="space-y-1 list-disc list-inside">
                <li>You are 18 years of age or older</li>
                <li>You understand adult content may be displayed</li>
                <li>You comply with local laws regarding adult content</li>
              </ul>
            </div>

            <Button
              type="submit"
              disabled={loading || !dateOfBirth}
              className="w-full bg-gradient-to-r from-yellow-600 to-orange-600"
            >
              {loading ? 'Verifying...' : 'Verify Age'}
            </Button>
          </form>
        ) : (
          <div className="text-center py-8">
            <CheckCircle className="w-16 h-16 text-green-500 mx-auto mb-4" />
            <h3 className="text-xl font-bold text-white mb-2">Verification Successful!</h3>
            <p className="text-gray-400">You can now access 18+ content</p>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
};

export default AgeVerificationModal;
