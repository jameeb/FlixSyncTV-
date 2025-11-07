import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Card } from '@/components/ui/card';
import { ArrowLeft, Radio, Copy, Eye, Play, Square } from 'lucide-react';
import { toast } from 'sonner';

const LiveStreaming = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [streams, setStreams] = useState([]);
  const [showNewStream, setShowNewStream] = useState(false);
  const [newStream, setNewStream] = useState({ title: '', description: '' });
  const [srsStatus, setSrsStatus] = useState(null);

  useEffect(() => {
    loadStreams();
    checkSRSStatus();
  }, []);

  const checkSRSStatus = async () => {
    try {
      const res = await api.get('/live/status');
      setSrsStatus(res.data);
    } catch (err) {
      console.error('Failed to check SRS status:', err);
    }
  };

  const loadStreams = async () => {
    try {
      const res = await api.get('/live/streams');
      setStreams(res.data);
    } catch (err) {
      toast.error('Failed to load streams');
    }
  };

  const handleCreateStream = async (e) => {
    e.preventDefault();
    try {
      const res = await api.post('/live/streams', newStream);
      toast.success('Live stream created!');
      setShowNewStream(false);
      setNewStream({ title: '', description: '' });
      loadStreams();
    } catch (err) {
      toast.error('Failed to create stream');
    }
  };

  const handleStartStream = async (streamId) => {
    try {
      await api.post(`/live/streams/${streamId}/start`);
      toast.success('Stream started!');
      loadStreams();
    } catch (err) {
      toast.error('Failed to start stream');
    }
  };

  const handleEndStream = async (streamId) => {
    try {
      await api.post(`/live/streams/${streamId}/end`);
      toast.success('Stream ended');
      loadStreams();
    } catch (err) {
      toast.error('Failed to end stream');
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    toast.success('Copied to clipboard');
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Button 
                variant="ghost" 
                onClick={() => navigate('/creator')}
                data-testid="back-to-dashboard-btn"
              >
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back
              </Button>
              <div>
                <h1 className="text-2xl font-bold text-white">Live Streaming</h1>
                <p className="text-sm text-gray-400">SRS-powered real-time streaming</p>
              </div>
            </div>
            <Button 
              onClick={() => setShowNewStream(true)}
              className="bg-gradient-to-r from-red-600 to-pink-600 hover:from-red-700 hover:to-pink-700"
              data-testid="new-stream-btn"
            >
              <Radio className="w-4 h-4 mr-2" />
              Create Stream
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* SRS Status */}
        {srsStatus && (
          <Card className="p-6 bg-slate-900/50 border-slate-700 mb-8">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-lg font-semibold text-white mb-2">SRS Server Status</h3>
                <p className="text-gray-400 text-sm">{srsStatus.message}</p>
              </div>
              <div className={`px-4 py-2 rounded-full font-semibold ${
                srsStatus.ready_for_production 
                  ? 'bg-green-900/40 text-green-300' 
                  : 'bg-yellow-900/40 text-yellow-300'
              }`}>
                {srsStatus.ready_for_production ? 'Production Ready' : 'Mocked'}
              </div>
            </div>
          </Card>
        )}

        {/* Streams List */}
        <div className="mb-8">
          <h2 className="text-2xl font-bold text-white mb-4">Your Streams</h2>
          
          {streams.length === 0 ? (
            <div className="text-center py-20" data-testid="empty-streams">
              <Radio className="w-20 h-20 text-gray-600 mx-auto mb-4" />
              <h3 className="text-2xl font-semibold text-gray-400 mb-2">No streams yet</h3>
              <p className="text-gray-500 mb-6">Create your first live stream to get started</p>
              <Button 
                onClick={() => setShowNewStream(true)}
                className="bg-gradient-to-r from-red-600 to-pink-600"
                data-testid="create-first-stream-btn"
              >
                <Radio className="w-4 h-4 mr-2" />
                Create Stream
              </Button>
            </div>
          ) : (
            <div className="space-y-4" data-testid="streams-list">
              {streams.map((stream) => (
                <Card key={stream.id} className="p-6 bg-slate-900/50 border-slate-700" data-testid={`stream-card-${stream.id}`}>
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-3 mb-2">
                        <h3 className="text-xl font-semibold text-white">{stream.title}</h3>
                        <span className={`px-3 py-1 rounded-full text-xs font-semibold ${
                          stream.status === 'live' 
                            ? 'bg-red-900/40 text-red-300 border border-red-700 animate-pulse' 
                            : stream.status === 'ended'
                            ? 'bg-gray-800 text-gray-400'
                            : 'bg-blue-900/40 text-blue-300'
                        }`}>
                          {stream.status === 'live' ? '🔴 LIVE' : stream.status.toUpperCase()}
                        </span>
                      </div>
                      <p className="text-gray-400 text-sm mb-3">{stream.description}</p>
                      
                      {stream.status === 'live' && (
                        <div className="flex items-center gap-2 text-sm text-gray-400">
                          <Eye className="w-4 h-4" />
                          <span>{stream.viewers_count} viewers</span>
                        </div>
                      )}
                    </div>
                    
                    <div className="flex gap-2">
                      {stream.status === 'created' && (
                        <Button 
                          onClick={() => handleStartStream(stream.id)}
                          size="sm"
                          className="bg-green-600 hover:bg-green-700"
                          data-testid={`start-stream-${stream.id}`}
                        >
                          <Play className="w-4 h-4 mr-1" />
                          Start
                        </Button>
                      )}
                      {stream.status === 'live' && (
                        <Button 
                          onClick={() => handleEndStream(stream.id)}
                          size="sm"
                          variant="destructive"
                          data-testid={`end-stream-${stream.id}`}
                        >
                          <Square className="w-4 h-4 mr-1" />
                          End
                        </Button>
                      )}
                    </div>
                  </div>

                  {/* Stream URLs */}
                  {stream.status !== 'ended' && (
                    <div className="space-y-3 mt-4 pt-4 border-t border-slate-700">
                      <div>
                        <div className="flex items-center justify-between mb-1">
                          <label className="text-xs text-gray-400 font-semibold">RTMP Ingest URL</label>
                          <Button 
                            size="sm" 
                            variant="ghost"
                            onClick={() => copyToClipboard(stream.rtmp_ingest_url)}
                            data-testid={`copy-rtmp-${stream.id}`}
                          >
                            <Copy className="w-3 h-3 mr-1" />
                            Copy
                          </Button>
                        </div>
                        <code className="block w-full px-3 py-2 bg-slate-800 border border-slate-700 rounded text-xs text-green-400 font-mono">
                          {stream.rtmp_ingest_url}
                        </code>
                      </div>
                      
                      <div>
                        <div className="flex items-center justify-between mb-1">
                          <label className="text-xs text-gray-400 font-semibold">HLS Playback URL</label>
                          <Button 
                            size="sm" 
                            variant="ghost"
                            onClick={() => copyToClipboard(stream.hls_playback_url)}
                            data-testid={`copy-hls-${stream.id}`}
                          >
                            <Copy className="w-3 h-3 mr-1" />
                            Copy
                          </Button>
                        </div>
                        <code className="block w-full px-3 py-2 bg-slate-800 border border-slate-700 rounded text-xs text-blue-400 font-mono">
                          {stream.hls_playback_url}
                        </code>
                      </div>

                      <div className="text-xs text-gray-500 mt-2">
                        <p>Use OBS Studio or any RTMP encoder to stream to the ingest URL above.</p>
                      </div>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}
        </div>
      </main>

      {/* New Stream Modal */}
      <Dialog open={showNewStream} onOpenChange={setShowNewStream}>
        <DialogContent className="bg-slate-900 border-slate-700" data-testid="new-stream-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">Create Live Stream</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreateStream} className="space-y-4">
            <div>
              <Label htmlFor="stream-title" className="text-gray-300">Stream Title</Label>
              <Input
                id="stream-title"
                placeholder="My Live Stream"
                value={newStream.title}
                onChange={(e) => setNewStream({...newStream, title: e.target.value})}
                className="bg-slate-800 border-slate-700 text-white"
                required
                data-testid="stream-title-input"
              />
            </div>
            <div>
              <Label htmlFor="stream-description" className="text-gray-300">Description</Label>
              <Textarea
                id="stream-description"
                placeholder="Describe your stream..."
                value={newStream.description}
                onChange={(e) => setNewStream({...newStream, description: e.target.value})}
                className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
                data-testid="stream-description-input"
              />
            </div>
            <Button type="submit" className="w-full" data-testid="create-stream-submit-btn">
              <Radio className="w-4 h-4 mr-2" />
              Create Stream
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default LiveStreaming;
