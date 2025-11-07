import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { 
  Shield, AlertTriangle, CheckCircle, XCircle, Eye,
  Home, Users, Flag, TrendingDown
} from 'lucide-react';
import { toast } from 'sonner';

const ModerationDashboard = () => {
  const { api, user } = useAuth();
  const navigate = useNavigate();
  
  const [flaggedContent, setFlaggedContent] = useState([]);
  const [selectedFlag, setSelectedFlag] = useState(null);
  const [action, setAction] = useState('approve');
  const [reviewNotes, setReviewNotes] = useState('');
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState({
    pending: 0,
    reviewed: 0,
    total: 0
  });

  useEffect(() => {
    // Check if user is admin
    if (user?.role !== 'admin') {
      toast.error('Access denied - Admin only');
      navigate('/');
      return;
    }
    loadFlaggedContent();
  }, []);

  const loadFlaggedContent = async (status = 'pending') => {
    setLoading(true);
    try {
      const res = await api.get(`/moderation/flagged-content?status=${status}`);
      setFlaggedContent(res.data.flags);
      
      // Load stats
      const allRes = await api.get('/moderation/flagged-content?status=all');
      const all = allRes.data.flags;
      setStats({
        pending: all.filter(f => f.status === 'pending').length,
        reviewed: all.filter(f => f.status === 'reviewed').length,
        total: all.length
      });
    } catch (err) {
      toast.error('Failed to load flagged content');
    } finally {
      setLoading(false);
    }
  };

  const handleReviewFlag = async (flagId) => {
    try {
      await api.post('/moderation/review-flag', {
        flag_id: flagId,
        action: action,
        notes: reviewNotes
      });
      
      toast.success('Review submitted successfully');
      setSelectedFlag(null);
      setReviewNotes('');
      loadFlaggedContent();
    } catch (err) {
      toast.error('Failed to submit review');
    }
  };

  const getActionColor = (action) => {
    const colors = {
      approve: 'text-green-400',
      remove: 'text-red-400',
      warn_user: 'text-yellow-400',
      strike_user: 'text-orange-400',
      ban_user: 'text-red-600'
    };
    return colors[action] || 'text-gray-400';
  };

  const getActionLabel = (action) => {
    const labels = {
      approve: 'Approved',
      remove: 'Content Removed',
      warn_user: 'User Warned',
      strike_user: 'Strike Issued',
      ban_user: 'User Banned'
    };
    return labels[action] || action;
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center">
        <div className="text-white text-xl">Loading...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <Shield className="w-7 h-7 text-red-400" />
            <span className="text-2xl font-bold text-white">Moderation Dashboard</span>
          </div>
          <div className="flex items-center gap-4">
            <Button variant="ghost" onClick={() => navigate('/')}>
              <Home className="w-4 h-4 mr-2" />
              Home
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-12">
        {/* Stats */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <Card className="bg-gradient-to-br from-yellow-900/30 to-yellow-800/20 border-yellow-700/50">
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-yellow-300 mb-1">Pending Review</p>
                  <p className="text-4xl font-bold text-white">{stats.pending}</p>
                </div>
                <AlertTriangle className="w-12 h-12 text-yellow-400 opacity-50" />
              </div>
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-green-900/30 to-green-800/20 border-green-700/50">
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-green-300 mb-1">Reviewed</p>
                  <p className="text-4xl font-bold text-white">{stats.reviewed}</p>
                </div>
                <CheckCircle className="w-12 h-12 text-green-400 opacity-50" />
              </div>
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-blue-900/30 to-blue-800/20 border-blue-700/50">
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-blue-300 mb-1">Total Flags</p>
                  <p className="text-4xl font-bold text-white">{stats.total}</p>
                </div>
                <Flag className="w-12 h-12 text-blue-400 opacity-50" />
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Tabs */}
        <Tabs defaultValue="pending" onValueChange={loadFlaggedContent} className="w-full">
          <TabsList className="bg-slate-900/50 border border-slate-800">
            <TabsTrigger value="pending" className="data-[state=active]:bg-yellow-600">
              Pending Review
            </TabsTrigger>
            <TabsTrigger value="reviewed" className="data-[state=active]:bg-green-600">
              Reviewed
            </TabsTrigger>
            <TabsTrigger value="all" className="data-[state=active]:bg-blue-600">
              All Flags
            </TabsTrigger>
          </TabsList>

          <TabsContent value="pending" className="mt-6">
            {flaggedContent.length === 0 ? (
              <Card className="bg-slate-900/50 border-slate-800">
                <CardContent className="text-center py-12">
                  <CheckCircle className="w-16 h-16 text-green-500 mx-auto mb-4" />
                  <p className="text-gray-400">No pending flags - All clear!</p>
                </CardContent>
              </Card>
            ) : (
              <div className="space-y-4">
                {flaggedContent.map((flag) => (
                  <Card key={flag.flag_id} className="bg-slate-900/50 border-slate-800">
                    <CardContent className="p-6">
                      <div className="flex items-start justify-between mb-4">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-2">
                            <Flag className="w-5 h-5 text-yellow-400" />
                            <span className="text-white font-semibold">
                              {flag.content_type} - {flag.content_id}
                            </span>
                          </div>
                          <p className="text-gray-400 mb-2">
                            <span className="text-red-400 font-semibold">Reason:</span> {flag.reason}
                          </p>
                          {flag.details && (
                            <p className="text-gray-500 text-sm mb-2">{flag.details}</p>
                          )}
                          <p className="text-xs text-gray-600">
                            Reported by: {flag.reporter_id} • {flag.flagged_at}
                          </p>
                        </div>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setSelectedFlag(flag)}
                        >
                          <Eye className="w-4 h-4 mr-1" />
                          Review
                        </Button>
                      </div>

                      {selectedFlag?.flag_id === flag.flag_id && (
                        <div className="mt-4 p-4 bg-slate-800 rounded-lg border border-slate-700">
                          <h4 className="text-white font-semibold mb-3">Take Action</h4>
                          
                          <div className="space-y-3">
                            <div>
                              <label className="text-gray-300 text-sm mb-2 block">Action</label>
                              <Select value={action} onValueChange={setAction}>
                                <SelectTrigger className="bg-slate-700 border-slate-600 text-white">
                                  <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                  <SelectItem value="approve">Approve (No Violation)</SelectItem>
                                  <SelectItem value="remove">Remove Content</SelectItem>
                                  <SelectItem value="warn_user">Warn User</SelectItem>
                                  <SelectItem value="strike_user">Strike User</SelectItem>
                                  <SelectItem value="ban_user">Ban User</SelectItem>
                                </SelectContent>
                              </Select>
                            </div>

                            <div>
                              <label className="text-gray-300 text-sm mb-2 block">Review Notes</label>
                              <Textarea
                                value={reviewNotes}
                                onChange={(e) => setReviewNotes(e.target.value)}
                                placeholder="Add notes about your decision..."
                                className="bg-slate-700 border-slate-600 text-white"
                              />
                            </div>

                            <div className="flex gap-2">
                              <Button
                                onClick={() => handleReviewFlag(flag.flag_id)}
                                className="bg-gradient-to-r from-blue-600 to-purple-600"
                              >
                                Submit Review
                              </Button>
                              <Button
                                variant="outline"
                                onClick={() => setSelectedFlag(null)}
                              >
                                Cancel
                              </Button>
                            </div>
                          </div>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="reviewed" className="mt-6">
            {flaggedContent.length === 0 ? (
              <Card className="bg-slate-900/50 border-slate-800">
                <CardContent className="text-center py-12">
                  <XCircle className="w-16 h-16 text-gray-500 mx-auto mb-4" />
                  <p className="text-gray-400">No reviewed flags yet</p>
                </CardContent>
              </Card>
            ) : (
              <div className="space-y-4">
                {flaggedContent.map((flag) => (
                  <Card key={flag.flag_id} className="bg-slate-900/50 border-slate-800">
                    <CardContent className="p-6">
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-2">
                            <CheckCircle className="w-5 h-5 text-green-400" />
                            <span className="text-white font-semibold">
                              {flag.content_type} - {flag.content_id}
                            </span>
                          </div>
                          <p className="text-gray-400 mb-2">
                            <span className="text-red-400 font-semibold">Reason:</span> {flag.reason}
                          </p>
                          <p className="text-gray-400 mb-2">
                            <span className="text-green-400 font-semibold">Action:</span>{' '}
                            <span className={getActionColor(flag.action_taken)}>
                              {getActionLabel(flag.action_taken)}
                            </span>
                          </p>
                          {flag.review_notes && (
                            <p className="text-gray-500 text-sm mb-2">
                              Notes: {flag.review_notes}
                            </p>
                          )}
                          <p className="text-xs text-gray-600">
                            Reviewed by: {flag.reviewed_by} • {flag.reviewed_at}
                          </p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="all" className="mt-6">
            <div className="space-y-4">
              {flaggedContent.map((flag) => (
                <Card key={flag.flag_id} className="bg-slate-900/50 border-slate-800">
                  <CardContent className="p-6">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          {flag.status === 'pending' ? (
                            <AlertTriangle className="w-5 h-5 text-yellow-400" />
                          ) : (
                            <CheckCircle className="w-5 h-5 text-green-400" />
                          )}
                          <span className="text-white font-semibold">
                            {flag.content_type} - {flag.content_id}
                          </span>
                          <span className={`px-2 py-1 rounded text-xs ${
                            flag.status === 'pending' 
                              ? 'bg-yellow-900/40 text-yellow-300' 
                              : 'bg-green-900/40 text-green-300'
                          }`}>
                            {flag.status}
                          </span>
                        </div>
                        <p className="text-gray-400 mb-2">
                          <span className="text-red-400 font-semibold">Reason:</span> {flag.reason}
                        </p>
                        {flag.status === 'reviewed' && flag.action_taken && (
                          <p className="text-gray-400 mb-2">
                            <span className="text-green-400 font-semibold">Action:</span>{' '}
                            <span className={getActionColor(flag.action_taken)}>
                              {getActionLabel(flag.action_taken)}
                            </span>
                          </p>
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
};

export default ModerationDashboard;
