import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { useWorkflow } from '../contexts/WorkflowContext';
import { WorkflowBar } from '../components/WorkflowBar';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { 
  Eye, Play, ArrowLeft, Send, Film, Users, Video, 
  CheckCircle, Image, FileVideo, AlertCircle 
} from 'lucide-react';
import { toast } from 'sonner';

export default function WorkflowPreview() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const projectId = searchParams.get('project');
  
  const { 
    currentWorkflow, 
    loading, 
    loadWorkflow, 
    assets, 
    submitForReview 
  } = useWorkflow();
  
  const [policyAccepted, setPolicyAccepted] = useState(false);

  useEffect(() => {
    if (projectId) {
      loadWorkflow(projectId);
    }
  }, [projectId, loadWorkflow]);

  const handleSubmitForReview = async () => {
    if (!policyAccepted) {
      toast.error('Please accept the content policy to continue');
      return;
    }
    const result = await submitForReview();
    if (result) {
      navigate(`/creator/review?project=${projectId}`);
    }
  };

  if (!projectId) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center">
        <Card className="bg-slate-900/80 border-purple-500/20 max-w-md">
          <CardContent className="p-6 text-center">
            <AlertCircle className="w-12 h-12 text-yellow-500 mx-auto mb-4" />
            <h2 className="text-xl text-white mb-2">No Project Selected</h2>
            <p className="text-gray-400 mb-4">Please select a project to preview</p>
            <Button onClick={() => navigate('/creator')} variant="outline">
              <ArrowLeft className="w-4 h-4 mr-2" /> Back to Dashboard
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Workflow Progress Bar */}
      <WorkflowBar projectId={projectId} showNextButton={false} />

      <div className="max-w-6xl mx-auto px-4 py-8">
        {/* Header */}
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
              <Eye className="w-8 h-8 text-purple-400" />
              Preview Your Content
            </h1>
            <p className="text-gray-400 mt-1">
              {currentWorkflow?.title || 'Loading...'}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Preview Area */}
          <div className="lg:col-span-2 space-y-6">
            {/* Video Preview */}
            <Card className="bg-slate-900/80 border-purple-500/20">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  <Play className="w-5 h-5 text-purple-400" />
                  Content Preview
                </CardTitle>
              </CardHeader>
              <CardContent>
                {assets.videos?.length > 0 ? (
                  <div className="aspect-video bg-black rounded-lg overflow-hidden">
                    <video 
                      src={assets.videos[0]?.url} 
                      controls 
                      className="w-full h-full"
                      poster={assets.storyboards?.[0]?.url}
                    />
                  </div>
                ) : (
                  <div className="aspect-video bg-slate-800 rounded-lg flex items-center justify-center">
                    <div className="text-center text-gray-400">
                      <FileVideo className="w-12 h-12 mx-auto mb-2 opacity-50" />
                      <p>No video content yet</p>
                      <p className="text-sm">Generate videos in CreatorOne</p>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Storyboard Gallery */}
            <Card className="bg-slate-900/80 border-purple-500/20">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  <Film className="w-5 h-5 text-purple-400" />
                  Storyboard & Scenes
                </CardTitle>
              </CardHeader>
              <CardContent>
                {assets.storyboards?.length > 0 || assets.scenes?.length > 0 ? (
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    {[...assets.storyboards || [], ...assets.scenes || []].map((item, idx) => (
                      <div key={idx} className="aspect-video bg-slate-800 rounded-lg overflow-hidden">
                        {item.url ? (
                          <img src={item.url} alt={item.name} className="w-full h-full object-cover" />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center">
                            <Image className="w-8 h-8 text-gray-600" />
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center text-gray-400 py-8">
                    <Image className="w-12 h-12 mx-auto mb-2 opacity-50" />
                    <p>No storyboards yet</p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            {/* Characters */}
            <Card className="bg-slate-900/80 border-purple-500/20">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  <Users className="w-5 h-5 text-purple-400" />
                  Characters ({assets.characters?.length || 0})
                </CardTitle>
              </CardHeader>
              <CardContent>
                {assets.characters?.length > 0 ? (
                  <div className="grid grid-cols-2 gap-3">
                    {assets.characters.map((char, idx) => (
                      <div key={idx} className="text-center">
                        <div className="aspect-square bg-slate-800 rounded-lg overflow-hidden mb-2">
                          {char.url ? (
                            <img src={char.url} alt={char.name} className="w-full h-full object-cover" />
                          ) : (
                            <div className="w-full h-full flex items-center justify-center">
                              <Users className="w-8 h-8 text-gray-600" />
                            </div>
                          )}
                        </div>
                        <p className="text-sm text-gray-300 truncate">{char.name}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center text-gray-400 py-4">
                    <Users className="w-8 h-8 mx-auto mb-2 opacity-50" />
                    <p className="text-sm">No characters yet</p>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Asset Summary */}
            <Card className="bg-slate-900/80 border-purple-500/20">
              <CardHeader>
                <CardTitle className="text-white">Asset Summary</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex justify-between text-gray-300">
                  <span>Characters</span>
                  <span className="text-purple-400">{assets.characters?.length || 0}</span>
                </div>
                <div className="flex justify-between text-gray-300">
                  <span>Scenes</span>
                  <span className="text-purple-400">{assets.scenes?.length || 0}</span>
                </div>
                <div className="flex justify-between text-gray-300">
                  <span>Storyboards</span>
                  <span className="text-purple-400">{assets.storyboards?.length || 0}</span>
                </div>
                <div className="flex justify-between text-gray-300">
                  <span>Videos</span>
                  <span className="text-purple-400">{assets.videos?.length || 0}</span>
                </div>
              </CardContent>
            </Card>

            {/* Submit for Review */}
            <Card className="bg-slate-900/80 border-purple-500/20">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  <Send className="w-5 h-5 text-green-400" />
                  Ready to Publish?
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-gray-400 text-sm">
                  Submit your content for review. Our team will check it against our content policy before publishing.
                </p>
                
                <label className="flex items-start gap-3 cursor-pointer">
                  <input 
                    type="checkbox" 
                    checked={policyAccepted}
                    onChange={(e) => setPolicyAccepted(e.target.checked)}
                    className="mt-1 w-4 h-4 rounded border-gray-600 bg-slate-800 text-purple-600 focus:ring-purple-500"
                  />
                  <span className="text-sm text-gray-300">
                    I confirm that my content complies with the <a href="/policy" target="_blank" className="text-purple-400 hover:underline">Content Policy</a> and I have the rights to publish this content.
                  </span>
                </label>

                <Button 
                  onClick={handleSubmitForReview}
                  disabled={!policyAccepted || loading}
                  className="w-full bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500"
                >
                  {loading ? (
                    <span className="flex items-center gap-2">
                      <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      Submitting...
                    </span>
                  ) : (
                    <span className="flex items-center gap-2">
                      <CheckCircle className="w-4 h-4" />
                      Submit for Review
                    </span>
                  )}
                </Button>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}
