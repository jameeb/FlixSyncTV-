import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { toast } from 'sonner';
import {
  Upload, Eye, EyeOff, CheckCircle, XCircle, Clock, 
  Shield, FileText, Lock, Globe, AlertTriangle, TrendingUp
} from 'lucide-react';

const ContentPolicyDashboard = () => {
  const { api } = useAuth();
  const [content, setContent] = useState([]);
  const [selectedContent, setSelectedContent] = useState(null);
  const [showUploadDialog, setShowUploadDialog] = useState(false);
  const [showComplianceDialog, setShowComplianceDialog] = useState(false);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  // Upload form state
  const [uploadForm, setUploadForm] = useState({
    title: '',
    description: '',
    is_adult: false,
    visibility_mode: 'private',
    content_type: 'video'
  });

  useEffect(() => {
    loadDashboard();
  }, []);

  const loadDashboard = async () => {
    try {
      setLoading(true);
      
      // Load user's content
      const contentRes = await api.get('/content-policy/content/user/test_user?include_private=true');
      setContent(contentRes.data);
      
      // Load platform stats
      const statsRes = await api.get('/content-policy/stats/overview');
      setStats(statsRes.data);
      
    } catch (err) {
      console.error('Failed to load dashboard:', err);
      toast.error('Failed to load content');
    } finally {
      setLoading(false);
    }
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    
    try {
      const res = await api.post('/content-policy/upload/register', uploadForm);
      
      toast.success('Content registered successfully!');
      setShowUploadDialog(false);
      setUploadForm({
        title: '',
        description: '',
        is_adult: false,
        visibility_mode: 'private',
        content_type: 'video'
      });
      
      // Reload dashboard
      loadDashboard();
      
    } catch (err) {
      console.error('Upload failed:', err);
      toast.error('Failed to register content');
    }
  };

  const runComplianceCheck = async (contentId) => {
    try {
      toast.info('Running AI compliance check...');
      
      const res = await api.post(`/content-policy/compliance/check/${contentId}`);
      
      setSelectedContent(res.data);
      setShowComplianceDialog(true);
      
      // Reload to get updated status
      loadDashboard();
      
    } catch (err) {
      console.error('Compliance check failed:', err);
      toast.error('Failed to run compliance check');
    }
  };

  const requestPublicRelease = async (contentId) => {
    if (!confirm('Request to publish this content publicly? It will undergo full compliance review.')) {
      return;
    }
    
    try {
      toast.info('Requesting public release...');
      
      const res = await api.post('/content-policy/release/request', {
        content_id: contentId
      });
      
      if (res.data.status === 'approved') {
        toast.success('Content approved for public release!');
      } else if (res.data.status === 'rejected') {
        toast.error(`Public release rejected: ${res.data.reason}`);
        if (res.data.rejection_reasons) {
          res.data.rejection_reasons.forEach(reason => {
            toast.error(reason);
          });
        }
      } else {
        toast.warning(res.data.message);
      }
      
      // Reload dashboard
      loadDashboard();
      
    } catch (err) {
      console.error('Public release request failed:', err);
      toast.error('Failed to request public release');
    }
  };

  const getComplianceStatusBadge = (status) => {
    const badges = {
      approved: { color: 'bg-green-500', icon: CheckCircle, text: 'Approved' },
      rejected: { color: 'bg-red-500', icon: XCircle, text: 'Rejected' },
      pending: { color: 'bg-yellow-500', icon: Clock, text: 'Pending' },
      under_review: { color: 'bg-blue-500', icon: Shield, text: 'Under Review' }
    };
    
    const badge = badges[status] || badges.pending;
    const Icon = badge.icon;
    
    return (
      <Badge className={`${badge.color} text-white`}>
        <Icon className="w-3 h-3 mr-1" />
        {badge.text}
      </Badge>
    );
  };

  const getVisibilityBadge = (mode) => {
    if (mode === 'public') {
      return (
        <Badge className="bg-blue-500 text-white">
          <Globe className="w-3 h-3 mr-1" />
          Public
        </Badge>
      );
    }
    return (
      <Badge className="bg-gray-500 text-white">
        <Lock className="w-3 h-3 mr-1" />
        Private
      </Badge>
    );
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <div className="text-white text-xl">Loading dashboard...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-900 text-white p-8">
      {/* Header */}
      <div className="max-w-7xl mx-auto">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-4xl font-bold mb-2">Content Policy Dashboard</h1>
            <p className="text-gray-400">FS-AICCS-12.9 Compliance System</p>
          </div>
          <Button
            onClick={() => setShowUploadDialog(true)}
            className="bg-blue-600 hover:bg-blue-700"
          >
            <Upload className="w-4 h-4 mr-2" />
            Register Content
          </Button>
        </div>

        {/* Stats */}
        {stats && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
            <div className="bg-gray-800 p-6 rounded-lg">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-gray-400 text-sm">Total Content</p>
                  <p className="text-3xl font-bold">{stats.total_content}</p>
                </div>
                <FileText className="w-8 h-8 text-blue-500" />
              </div>
            </div>
            <div className="bg-gray-800 p-6 rounded-lg">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-gray-400 text-sm">Public Content</p>
                  <p className="text-3xl font-bold">{stats.public_content}</p>
                </div>
                <Globe className="w-8 h-8 text-green-500" />
              </div>
            </div>
            <div className="bg-gray-800 p-6 rounded-lg">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-gray-400 text-sm">Approved</p>
                  <p className="text-3xl font-bold">{stats.approved_content}</p>
                </div>
                <CheckCircle className="w-8 h-8 text-green-500" />
              </div>
            </div>
            <div className="bg-gray-800 p-6 rounded-lg">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-gray-400 text-sm">Pending</p>
                  <p className="text-3xl font-bold">{stats.pending_moderation}</p>
                </div>
                <Clock className="w-8 h-8 text-yellow-500" />
              </div>
            </div>
          </div>
        )}

        {/* Content List */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h2 className="text-2xl font-bold mb-4">My Content</h2>
          
          {content.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <FileText className="w-16 h-16 mx-auto mb-4 opacity-50" />
              <p>No content yet. Register your first content to get started.</p>
            </div>
          ) : (
            <div className="space-y-4">
              {content.map((item) => (
                <div
                  key={item.content_id}
                  className="bg-gray-700 p-4 rounded-lg hover:bg-gray-600 transition-colors"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <h3 className="text-xl font-semibold">{item.title}</h3>
                        {getVisibilityBadge(item.visibility_mode)}
                        {getComplianceStatusBadge(item.compliance_status)}
                        {item.is_adult && (
                          <Badge className="bg-red-500 text-white">18+</Badge>
                        )}
                      </div>
                      <p className="text-gray-400 text-sm mb-2">
                        {item.description || 'No description'}
                      </p>
                      <p className="text-gray-500 text-xs">
                        Created: {new Date(item.created_at).toLocaleDateString()}
                      </p>
                    </div>
                    
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => runComplianceCheck(item.content_id)}
                      >
                        <Shield className="w-4 h-4 mr-1" />
                        Check Compliance
                      </Button>
                      
                      {item.visibility_mode === 'private' && item.compliance_status === 'approved' && (
                        <Button
                          size="sm"
                          className="bg-green-600 hover:bg-green-700"
                          onClick={() => requestPublicRelease(item.content_id)}
                        >
                          <Globe className="w-4 h-4 mr-1" />
                          Request Public
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Upload Dialog */}
      <Dialog open={showUploadDialog} onOpenChange={setShowUploadDialog}>
        <DialogContent className="bg-gray-800 text-white max-w-2xl">
          <DialogHeader>
            <DialogTitle>Register Content</DialogTitle>
          </DialogHeader>
          
          <form onSubmit={handleUploadSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-2">Title *</label>
              <input
                type="text"
                value={uploadForm.title}
                onChange={(e) => setUploadForm({...uploadForm, title: e.target.value})}
                className="w-full bg-gray-700 text-white px-4 py-2 rounded-lg"
                required
              />
            </div>
            
            <div>
              <label className="block text-sm font-medium mb-2">Description</label>
              <textarea
                value={uploadForm.description}
                onChange={(e) => setUploadForm({...uploadForm, description: e.target.value})}
                className="w-full bg-gray-700 text-white px-4 py-2 rounded-lg h-24"
              />
            </div>
            
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium mb-2">Content Type</label>
                <select
                  value={uploadForm.content_type}
                  onChange={(e) => setUploadForm({...uploadForm, content_type: e.target.value})}
                  className="w-full bg-gray-700 text-white px-4 py-2 rounded-lg"
                >
                  <option value="video">Video</option>
                  <option value="audio">Audio</option>
                  <option value="image">Image</option>
                </select>
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Visibility</label>
                <select
                  value={uploadForm.visibility_mode}
                  onChange={(e) => setUploadForm({...uploadForm, visibility_mode: e.target.value})}
                  className="w-full bg-gray-700 text-white px-4 py-2 rounded-lg"
                >
                  <option value="private">Private</option>
                  <option value="public">Public (requires approval)</option>
                </select>
              </div>
            </div>
            
            <div className="flex items-center gap-2">
              <input
                type="checkbox"
                id="is_adult"
                checked={uploadForm.is_adult}
                onChange={(e) => setUploadForm({...uploadForm, is_adult: e.target.checked})}
                className="w-4 h-4"
              />
              <label htmlFor="is_adult" className="text-sm">
                This content is for adults only (18+)
              </label>
            </div>
            
            <div className="bg-blue-900/50 border border-blue-500 rounded-lg p-4">
              <p className="text-sm">
                <strong>Policy Note:</strong> Content starts in Private mode. 
                To go Public, it must pass AI compliance checks including S.A.C.A.R.R 
                structural analysis and prohibited content detection.
              </p>
            </div>
            
            <div className="flex gap-2 justify-end">
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowUploadDialog(false)}
              >
                Cancel
              </Button>
              <Button type="submit" className="bg-blue-600 hover:bg-blue-700">
                Register Content
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Compliance Results Dialog */}
      <Dialog open={showComplianceDialog} onOpenChange={setShowComplianceDialog}>
        <DialogContent className="bg-gray-800 text-white max-w-3xl">
          <DialogHeader>
            <DialogTitle>Compliance Check Results</DialogTitle>
          </DialogHeader>
          
          {selectedContent && (
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <span className="font-semibold">Status:</span>
                {getComplianceStatusBadge(selectedContent.compliance_status)}
              </div>
              
              {selectedContent.sacarr_scores && (
                <div className="bg-gray-700 p-4 rounded-lg">
                  <h3 className="font-bold mb-3 flex items-center gap-2">
                    <TrendingUp className="w-5 h-5 text-blue-400" />
                    S.A.C.A.R.R Structural Analysis
                  </h3>
                  <div className="grid grid-cols-2 gap-3">
                    {Object.entries(selectedContent.sacarr_scores).map(([key, value]) => {
                      if (key === 'is_compliant') return null;
                      return (
                        <div key={key} className="flex justify-between items-center">
                          <span className="capitalize text-sm">{key.replace('_', ' ')}:</span>
                          <div className="flex items-center gap-2">
                            <div className="w-32 bg-gray-600 h-2 rounded-full overflow-hidden">
                              <div
                                className={`h-full ${value >= 6 ? 'bg-green-500' : 'bg-red-500'}`}
                                style={{width: `${(value / 10) * 100}%`}}
                              />
                            </div>
                            <span className="text-sm font-bold">{value}/10</span>
                          </div>
                        </div>
                      );
                    })}
                    <div className="col-span-2 pt-2 border-t border-gray-600">
                      <div className="flex justify-between items-center">
                        <span className="font-semibold">Average Score:</span>
                        <span className={`text-lg font-bold ${
                          selectedContent.average_score >= 6 ? 'text-green-400' : 'text-red-400'
                        }`}>
                          {selectedContent.average_score?.toFixed(1)}/10
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              )}
              
              {selectedContent.prohibited_flags && (
                <div className="bg-gray-700 p-4 rounded-lg">
                  <h3 className="font-bold mb-3 flex items-center gap-2">
                    <AlertTriangle className="w-5 h-5 text-yellow-400" />
                    Prohibited Content Check
                  </h3>
                  <div className="grid grid-cols-2 gap-2">
                    {Object.entries(selectedContent.prohibited_flags).map(([key, value]) => {
                      if (key === 'has_violations') return null;
                      return (
                        <div key={key} className="flex items-center gap-2">
                          {value ? (
                            <XCircle className="w-4 h-4 text-red-500" />
                          ) : (
                            <CheckCircle className="w-4 h-4 text-green-500" />
                          )}
                          <span className="text-sm capitalize">{key.replace(/_/g, ' ')}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
              
              {selectedContent.rejection_reasons && selectedContent.rejection_reasons.length > 0 && (
                <div className="bg-red-900/50 border border-red-500 rounded-lg p-4">
                  <h3 className="font-bold mb-2 text-red-400">Rejection Reasons:</h3>
                  <ul className="list-disc list-inside space-y-1">
                    {selectedContent.rejection_reasons.map((reason, idx) => (
                      <li key={idx} className="text-sm">{reason}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default ContentPolicyDashboard;
