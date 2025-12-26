import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { useWorkflow } from '../contexts/WorkflowContext';
import { WorkflowBar } from '../components/WorkflowBar';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { 
  CheckCircle, XCircle, Clock, ArrowLeft, Shield, 
  AlertTriangle, Sparkles, Globe, RefreshCw 
} from 'lucide-react';
import axios from 'axios';
import { toast } from 'sonner';

const API = process.env.REACT_APP_BACKEND_URL;

export default function ContentReview() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const projectId = searchParams.get('project');
  
  const { currentWorkflow, loading, loadWorkflow } = useWorkflow();
  const [isAdmin, setIsAdmin] = useState(false);
  const [pendingReviews, setPendingReviews] = useState([]);

  useEffect(() => {
    if (projectId) {
      loadWorkflow(projectId);
    }
    // Check if user is admin/owner
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    setIsAdmin(user.role === 'creator' || user.email?.includes('admin') || user.email === 'knightgatetv@gmail.com');
  }, [projectId, loadWorkflow]);

  useEffect(() => {
    if (isAdmin) {
      fetchPendingReviews();
    }
  }, [isAdmin]);

  const fetchPendingReviews = async () => {
    try {
      const res = await axios.get(`${API}/api/workflow/pending-reviews`);
      setPendingReviews(res.data);
    } catch (err) {
      console.error('Error fetching pending reviews:', err);
    }
  };

  const handleAdminReview = async (workflowId, approved, notes = '') => {
    try {
      await axios.post(`${API}/api/workflow/${workflowId}/admin-review`, {
        approved,
        notes
      });
      toast.success(approved ? 'Content approved and published!' : 'Content rejected');
      fetchPendingReviews();
      if (currentWorkflow?.id === workflowId) {
        loadWorkflow(currentWorkflow.project_id);
      }
    } catch (err) {
      toast.error('Failed to process review');
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'ai_approved':
        return <Sparkles className="w-5 h-5 text-blue-400" />;
      case 'ai_flagged':
        return <AlertTriangle className="w-5 h-5 text-yellow-400" />;
      case 'admin_approved':
        return <CheckCircle className="w-5 h-5 text-green-400" />;
      case 'admin_rejected':
        return <XCircle className="w-5 h-5 text-red-400" />;
      default:
        return <Clock className="w-5 h-5 text-gray-400" />;
    }
  };

  const getStatusText = (status) => {
    switch (status) {
      case 'ai_approved': return 'AI Check Passed';
      case 'ai_flagged': return 'AI Flagged for Review';
      case 'admin_approved': return 'Approved';
      case 'admin_rejected': return 'Rejected';
      default: return 'Pending';
    }
  };

  // User's own content review status
  if (projectId && currentWorkflow) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
        <WorkflowBar projectId={projectId} showNextButton={false} />

        <div className="max-w-4xl mx-auto px-4 py-8">
          <div className="flex items-center gap-4 mb-8">
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator')}
              className="text-gray-400 hover:text-white"
            >
              <ArrowLeft className="w-4 h-4 mr-2" /> Back
            </Button>
            <div>
              <h1 className="text-3xl font-bold text-white flex items-center gap-3">
                <Shield className="w-8 h-8 text-purple-400" />
                Content Review Status
              </h1>
              <p className="text-gray-400 mt-1">{currentWorkflow.title}</p>
            </div>
          </div>

          <Card className="bg-slate-900/80 border-purple-500/20">
            <CardContent className="p-8">
              {currentWorkflow.current_stage === 'published' ? (
                <div className="text-center py-8">
                  <Globe className="w-16 h-16 text-green-400 mx-auto mb-4" />
                  <h2 className="text-2xl font-bold text-white mb-2">Content Published!</h2>
                  <p className="text-gray-400 mb-6">
                    Your content is now live and available to viewers.
                  </p>
                  <Button 
                    onClick={() => navigate('/flixsync')}
                    className="bg-gradient-to-r from-purple-600 to-pink-600"
                  >
                    View on FlixSyncTV
                  </Button>
                </div>
              ) : currentWorkflow.current_stage === 'review' ? (
                <div className="text-center py-8">
                  <div className="w-16 h-16 mx-auto mb-4 flex items-center justify-center">
                    {getStatusIcon(currentWorkflow.review_status)}
                  </div>
                  <h2 className="text-2xl font-bold text-white mb-2">
                    {getStatusText(currentWorkflow.review_status)}
                  </h2>
                  <p className="text-gray-400 mb-4">
                    {currentWorkflow.review_status === 'ai_approved' 
                      ? 'Your content passed AI review and is awaiting admin approval.'
                      : currentWorkflow.review_status === 'ai_flagged'
                      ? 'Your content was flagged by AI and is being reviewed by our team.'
                      : 'Your content is being reviewed. This usually takes 24-48 hours.'}
                  </p>
                  {currentWorkflow.review_notes && (
                    <div className="bg-slate-800 rounded-lg p-4 mt-4 text-left">
                      <p className="text-sm text-gray-400 mb-1">Review Notes:</p>
                      <p className="text-gray-300">{currentWorkflow.review_notes}</p>
                    </div>
                  )}
                  <Button 
                    variant="outline" 
                    onClick={() => loadWorkflow(projectId)}
                    className="mt-6"
                  >
                    <RefreshCw className="w-4 h-4 mr-2" /> Refresh Status
                  </Button>
                </div>
              ) : (
                <div className="text-center py-8">
                  <Clock className="w-16 h-16 text-gray-400 mx-auto mb-4" />
                  <h2 className="text-2xl font-bold text-white mb-2">Not in Review</h2>
                  <p className="text-gray-400">
                    Complete your content and submit from the Preview page.
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Stage History */}
          <Card className="bg-slate-900/80 border-purple-500/20 mt-6">
            <CardHeader>
              <CardTitle className="text-white">Workflow History</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {currentWorkflow.stage_history?.map((entry, idx) => (
                  <div key={idx} className="flex items-center gap-3 text-sm">
                    <div className="w-2 h-2 rounded-full bg-purple-500" />
                    <span className="text-purple-400 font-medium capitalize">
                      {entry.stage?.replace('_', ' ')}
                    </span>
                    <span className="text-gray-500">-</span>
                    <span className="text-gray-400">{entry.notes}</span>
                    <span className="text-gray-600 ml-auto text-xs">
                      {new Date(entry.entered_at).toLocaleDateString()}
                    </span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    );
  }

  // Admin review dashboard
  if (isAdmin) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
        <div className="max-w-6xl mx-auto px-4 py-8">
          <div className="flex items-center gap-4 mb-8">
            <Button 
              variant="ghost" 
              onClick={() => navigate('/creator')}
              className="text-gray-400 hover:text-white"
            >
              <ArrowLeft className="w-4 h-4 mr-2" /> Back
            </Button>
            <div>
              <h1 className="text-3xl font-bold text-white flex items-center gap-3">
                <Shield className="w-8 h-8 text-purple-400" />
                Content Review Dashboard
              </h1>
              <p className="text-gray-400 mt-1">Review and approve creator content</p>
            </div>
          </div>

          {pendingReviews.length === 0 ? (
            <Card className="bg-slate-900/80 border-purple-500/20">
              <CardContent className="p-8 text-center">
                <CheckCircle className="w-16 h-16 text-green-400 mx-auto mb-4" />
                <h2 className="text-xl text-white mb-2">All Caught Up!</h2>
                <p className="text-gray-400">No content pending review.</p>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-4">
              {pendingReviews.map((workflow) => (
                <Card key={workflow.id} className="bg-slate-900/80 border-purple-500/20">
                  <CardContent className="p-6">
                    <div className="flex items-start justify-between">
                      <div>
                        <h3 className="text-lg font-semibold text-white">{workflow.title}</h3>
                        <p className="text-gray-400 text-sm mt-1">
                          Type: {workflow.workflow_type} | Creator: {workflow.creator_id}
                        </p>
                        <div className="flex items-center gap-2 mt-2">
                          {getStatusIcon(workflow.review_status)}
                          <span className="text-sm text-gray-300">
                            {getStatusText(workflow.review_status)}
                          </span>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <Button
                          onClick={() => handleAdminReview(workflow.id, true, 'Content approved')}
                          className="bg-green-600 hover:bg-green-500"
                        >
                          <CheckCircle className="w-4 h-4 mr-2" /> Approve
                        </Button>
                        <Button
                          onClick={() => handleAdminReview(workflow.id, false, 'Content needs revision')}
                          variant="destructive"
                        >
                          <XCircle className="w-4 h-4 mr-2" /> Reject
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  // Default - no project selected
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center">
      <Card className="bg-slate-900/80 border-purple-500/20 max-w-md">
        <CardContent className="p-6 text-center">
          <Shield className="w-12 h-12 text-purple-400 mx-auto mb-4" />
          <h2 className="text-xl text-white mb-2">Content Review</h2>
          <p className="text-gray-400 mb-4">Select a project to view its review status</p>
          <Button onClick={() => navigate('/creator')} variant="outline">
            <ArrowLeft className="w-4 h-4 mr-2" /> Back to Dashboard
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
