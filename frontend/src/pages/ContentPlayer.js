import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ArrowLeft, Play } from 'lucide-react';
import { toast } from 'sonner';

const ContentPlayer = () => {
  const { contentId } = useParams();
  const { api } = useAuth();
  const navigate = useNavigate();
  const [content, setContent] = useState(null);

  useEffect(() => {
    loadContent();
  }, [contentId]);

  const loadContent = async () => {
    try {
      // BLOCK Pluto TV channel IDs - they should never reach this route
      if (contentId && contentId.length === 24 && !contentId.includes('-')) {
        // Looks like a Pluto TV channel ID (MongoDB ObjectId format from Pluto)
        toast.error('Live TV channels cannot be played this way');
        navigate('/flixsync');
        return;
      }
      
      const res = await api.get(`/vod/content/${contentId}`);
      setContent(res.data);
      
      // Update watch progress
      await api.post(`/vod/progress/${contentId}`, null, { params: { progress_seconds: 0 } });
    } catch (err) {
      console.error('Content load error:', err);
      if (err.response?.data?.message?.includes('Channel')) {
        toast.error('This content cannot be played. Redirecting...');
        navigate('/flixsync');
      } else {
        toast.error('Failed to load content');
      }
    }
  };

  if (!content) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-white">
        Loading...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <Button 
            variant="ghost" 
            onClick={() => navigate('/flixsync')}
            className="text-white"
            data-testid="back-to-flixsync-btn"
          >
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back to Browse
          </Button>
        </div>
      </header>

      {/* Video Player */}
      <div className="max-w-7xl mx-auto px-6 py-8">
        <div className="aspect-video bg-gradient-to-br from-blue-900/40 to-purple-900/40 rounded-lg mb-6 flex items-center justify-center" data-testid="video-player">
          <div className="text-center">
            <Play className="w-24 h-24 text-white mx-auto mb-4" />
            <p className="text-white text-lg">Video Player (Mocked)</p>
            <p className="text-gray-400 text-sm">In production, this would use Streama/SRS streaming</p>
          </div>
        </div>

        {/* Content Info */}
        <div className="bg-slate-900/50 rounded-lg p-8 border border-slate-800">
          <h1 className="text-4xl font-bold text-white mb-4" data-testid="content-title">{content.title}</h1>
          <div className="flex items-center gap-4 text-gray-400 mb-6">
            <span>By {content.creator_email}</span>
            <button type="button" className="text-pink-400 hover:underline" data-testid="tip-this-creator" onClick={() => navigate(`/tip?title=${encodeURIComponent(content.title)}`)}>Tip this creator</button>
            <span>•</span>
            <span>{new Date(content.published_at).toLocaleDateString()}</span>
            <span>•</span>
            <span>{content.views || 0} views</span>
          </div>
          <p className="text-gray-300 text-lg leading-relaxed" data-testid="content-description">
            {content.description}
          </p>
        </div>
      </div>
    </div>
  );
};

export default ContentPlayer;