import React, { useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { Flag, AlertTriangle } from 'lucide-react';
import { toast } from 'sonner';

const ReportDialog = ({ open, onOpenChange, content, api }) => {
  const [reason, setReason] = useState('');
  const [details, setDetails] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      await api.post('/moderation/flag-content', {
        content_id: content.id,
        content_type: content.type || 'project',
        reason: reason,
        details: details
      });

      toast.success('Content reported successfully. Our team will review it.');
      onOpenChange(false);
      setReason('');
      setDetails('');
    } catch (err) {
      toast.error('Failed to report content: ' + (err.response?.data?.detail || err.message));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="bg-slate-900 border-slate-700">
        <DialogHeader>
          <DialogTitle className="text-xl font-bold text-white flex items-center gap-2">
            <Flag className="w-5 h-5 text-red-400" />
            Report Content
          </DialogTitle>
          <DialogDescription className="text-gray-400">
            Help us keep the platform safe by reporting violations
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="p-3 bg-slate-800 rounded">
            <p className="text-sm text-white font-semibold">{content?.title}</p>
            <p className="text-xs text-gray-400 mt-1">ID: {content?.id}</p>
          </div>

          <div>
            <Label className="text-gray-300">Reason for Report *</Label>
            <Select value={reason} onValueChange={setReason} required>
              <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                <SelectValue placeholder="Select a reason" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="copyright">Copyright Infringement</SelectItem>
                <SelectItem value="hate_speech">Hate Speech</SelectItem>
                <SelectItem value="violence">Excessive Violence/Gore</SelectItem>
                <SelectItem value="terrorism">Terrorist Content</SelectItem>
                <SelectItem value="illegal_content">Illegal Content</SelectItem>
                <SelectItem value="nsfw_unverified">NSFW Without Age Gate</SelectItem>
                <SelectItem value="lgbtq_promotion">LGBTQ Promotion</SelectItem>
                <SelectItem value="obscenity">Obscenity</SelectItem>
                <SelectItem value="other">Other Violation</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label className="text-gray-300">Additional Details (Optional)</Label>
            <Textarea
              value={details}
              onChange={(e) => setDetails(e.target.value)}
              placeholder="Provide any additional context..."
              className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
            />
          </div>

          <div className="p-3 bg-yellow-900/20 border border-yellow-800 rounded-lg">
            <p className="text-yellow-300 text-sm flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0" />
              <span>
                False reports may result in action against your account. 
                Please only report genuine violations.
              </span>
            </p>
          </div>

          <div className="flex gap-2">
            <Button
              type="submit"
              disabled={loading || !reason}
              className="flex-1 bg-gradient-to-r from-red-600 to-orange-600"
            >
              {loading ? 'Submitting...' : 'Submit Report'}
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
            >
              Cancel
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
};

export default ReportDialog;
