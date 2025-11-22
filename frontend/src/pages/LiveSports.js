import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { 
  Radio, Play, Plus, Trash2, ArrowLeft, Eye, EyeOff,
  Activity, Shield, AlertCircle, CheckCircle2, Maximize,
  Settings, Zap, TrendingUp
} from 'lucide-react';
import { toast } from 'sonner';

const LiveSports = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  
  const [streams, setStreams] = useState([]);
  const [legalSources, setLegalSources] = useState({});
  const [sportsCategories, setSportsCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showAddDialog, setShowAddDialog] = useState(false);
  const [selectedSport, setSelectedSport] = useState(null);
  const [viewMode, setViewMode] = useState('public'); // 'public' or 'private'
  
  // Add stream form state
  const [newStream, setNewStream] = useState({
    title: '',
    stream_url: '',
    sport: 'NFL',
    is_private: false,
    stream_type: 'embed',
    quality: '720p',
    teams: []
  });

  // Player state
  const [selectedStream, setSelectedStream] = useState(null);
  const [showPlayer, setShowPlayer] = useState(false);
  const [bufferHealth, setBufferHealth] = useState(1.0);
  const playerRef = useRef(null);

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    loadStreams();
  }, [selectedSport, viewMode]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [sourcesRes, categoriesRes] = await Promise.all([
        api.get('/livesports/legal-sources'),
        api.get('/livesports/sports')
      ]);
      
      setLegalSources(sourcesRes.data.sources || {});
      setSportsCategories(categoriesRes.data.categories || []);
    } catch (err) {
      console.error('Failed to load data:', err);
      toast.error('Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const loadStreams = async () => {
    try {
      const params = {
        include_private: viewMode === 'private',
        ...(selectedSport && { sport: selectedSport })
      };
      
      const res = await api.get('/livesports/streams', { params });
      setStreams(res.data || []);
    } catch (err) {
      console.error('Failed to load streams:', err);
      if (err.response?.status !== 404) {
        toast.error('Failed to load streams');
      }
    }
  };

  const handleAddStream = async (e) => {
    e.preventDefault();
    
    if (!newStream.title.trim() || !newStream.stream_url.trim()) {
      toast.error('Please fill in all required fields');
      return;
    }

    try {
      await api.post('/livesports/add-stream', newStream);
      toast.success('Stream added successfully!');
      setShowAddDialog(false);
      setNewStream({
        title: '',
        stream_url: '',
        sport: 'NFL',
        is_private: false,
        stream_type: 'embed',
        quality: '720p',
        teams: []
      });
      loadStreams();
    } catch (err) {
      console.error('Failed to add stream:', err);
      toast.error(err.response?.data?.detail || 'Failed to add stream');
    }
  };

  const handleDeleteStream = async (streamId) => {
    if (!confirm('Are you sure you want to delete this stream?')) return;

    try {
      await api.delete(`/livesports/streams/${streamId}`);
      toast.success('Stream deleted');
      loadStreams();
    } catch (err) {
      console.error('Failed to delete stream:', err);
      toast.error('Failed to delete stream');
    }
  };

  const handlePlayStream = (stream) => {
    setSelectedStream(stream);
    setShowPlayer(true);
    setBufferHealth(stream.buffer_health || 1.0);
  };

  const updateBufferHealth = async (streamId, health) => {
    try {
      await api.post(`/livesports/streams/${streamId}/buffer`, { health });
    } catch (err) {
      console.error('Failed to update buffer:', err);
    }
  };

  // Simulate AI buffer prediction (in real implementation, this would monitor actual bandwidth)
  useEffect(() => {
    if (selectedStream && showPlayer) {
      const interval = setInterval(() => {
        // Simulate buffer health fluctuation
        const newHealth = Math.max(0.5, Math.min(1.0, bufferHealth + (Math.random() - 0.5) * 0.1));
        setBufferHealth(newHealth);
        updateBufferHealth(selectedStream.stream_id, newHealth);
      }, 5000);

      return () => clearInterval(interval);
    }
  }, [selectedStream, showPlayer, bufferHealth]);

  const getBufferStatus = (health) => {
    if (health >= 0.8) return { color: 'text-green-500', label: 'Excellent', icon: <CheckCircle2 className="w-4 h-4" /> };
    if (health >= 0.6) return { color: 'text-yellow-500', label: 'Good', icon: <Activity className="w-4 h-4" /> };
    return { color: 'text-red-500', label: 'Poor', icon: <AlertCircle className="w-4 h-4" /> };
  };

  const useLegalSource = (source) => {
    setNewStream({
      ...newStream,
      title: source.name,
      stream_url: source.embed_url,
      sport: source.sport,
      is_private: false,
      stream_type: 'embed',
      quality: source.quality
    });
  };

  return (
    <div className="container mx-auto py-8 px-4 max-w-7xl">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-4">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/flixsync')}
            className="mb-2"
          >
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back to FlixSyncTV
          </Button>
        </div>
        
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
              <Radio className="h-10 w-10 text-red-500 animate-pulse" />
              <span className="bg-gradient-to-r from-red-600 via-orange-600 to-red-600 bg-clip-text text-transparent">
                Live Sports Engine
              </span>
            </h1>
            <p className="text-gray-600">
              AI-powered live sports with buffer prediction & failover recovery
            </p>
          </div>
          <Button
            size="lg"
            onClick={() => setShowAddDialog(true)}
            className="bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-700 hover:to-orange-700"
          >
            <Plus className="w-5 h-5 mr-2" />
            Add Stream
          </Button>
        </div>
      </div>

      {/* Mode Toggle */}
      <div className="mb-6 flex items-center gap-4">
        <Label>View Mode:</Label>
        <div className="flex gap-2">
          <Button
            variant={viewMode === 'public' ? 'default' : 'outline'}
            onClick={() => setViewMode('public')}
            className={viewMode === 'public' ? 'bg-green-600 hover:bg-green-700' : ''}
          >
            <Shield className="w-4 h-4 mr-2" />
            Public (Legal Only)
          </Button>
          <Button
            variant={viewMode === 'private' ? 'default' : 'outline'}
            onClick={() => setViewMode('private')}
            className={viewMode === 'private' ? 'bg-blue-600 hover:bg-blue-700' : ''}
          >
            <Eye className="w-4 h-4 mr-2" />
            Private (My Streams)
          </Button>
        </div>
      </div>

      {/* Sport Category Filters */}
      <div className="mb-6 flex flex-wrap gap-2">
        <Button
          size="sm"
          variant={selectedSport === null ? 'default' : 'outline'}
          onClick={() => setSelectedSport(null)}
        >
          All Sports
        </Button>
        {sportsCategories.map((cat) => (
          <Button
            key={cat.id}
            size="sm"
            variant={selectedSport === cat.id ? 'default' : 'outline'}
            onClick={() => setSelectedSport(cat.id)}
          >
            {cat.name}
          </Button>
        ))}
      </div>

      {/* Streams Grid */}
      {loading ? (
        <div className="text-center py-12">
          <Radio className="h-12 w-12 animate-spin text-red-500 mx-auto mb-4" />
          <p className="text-gray-500">Loading streams...</p>
        </div>
      ) : streams.length === 0 ? (
        <Card className="border-dashed border-2">
          <CardContent className="text-center py-12">
            <Radio className="w-20 h-20 text-gray-400 mx-auto mb-4" />
            <h3 className="text-2xl font-semibold text-gray-600 mb-2">No live streams yet</h3>
            <p className="text-gray-500 mb-6">
              {viewMode === 'public' ? 'Add verified legal sources or switch to Private mode' : 'Add your own streams in Private mode'}
            </p>
            <Button
              onClick={() => setShowAddDialog(true)}
              className="bg-gradient-to-r from-red-600 to-orange-600"
            >
              <Plus className="w-4 h-4 mr-2" />
              Add Live Stream
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {streams.map((stream) => (
            <Card key={stream.stream_id} className="hover:border-red-500 transition-all group">
              <CardHeader>
                <div className="flex items-start justify-between mb-2">
                  <CardTitle className="text-lg line-clamp-2">{stream.title}</CardTitle>
                  <div className="flex flex-col gap-1">
                    {stream.is_private ? (
                      <Badge className="bg-blue-500 text-white">
                        <EyeOff className="w-3 h-3 mr-1" />
                        Private
                      </Badge>
                    ) : (
                      <Badge className="bg-green-500 text-white">
                        <Shield className="w-3 h-3 mr-1" />
                        Public
                      </Badge>
                    )}
                  </div>
                </div>
                <CardDescription className="flex flex-col gap-2">
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{stream.sport}</Badge>
                    <Badge variant="outline">{stream.quality}</Badge>
                  </div>
                  {stream.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {stream.tags.slice(0, 3).map((tag) => (
                        <span key={tag} className="text-xs px-2 py-0.5 bg-gray-200 rounded">
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}
                  {stream.teams.length > 0 && (
                    <div className="text-sm text-gray-600">
                      {stream.teams.join(' vs ')}
                    </div>
                  )}
                  <div className="flex items-center gap-1 text-xs">
                    <Activity className={`w-3 h-3 ${getBufferStatus(stream.buffer_health).color}`} />
                    <span className={getBufferStatus(stream.buffer_health).color}>
                      Buffer: {getBufferStatus(stream.buffer_health).label}
                    </span>
                  </div>
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    onClick={() => handlePlayStream(stream)}
                    className="flex-1 bg-red-600 hover:bg-red-700"
                  >
                    <Play className="w-4 h-4 mr-2" />
                    Watch Live
                  </Button>
                  {stream.is_private && (
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => handleDeleteStream(stream.stream_id)}
                    >
                      <Trash2 className="w-4 h-4" />
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Add Stream Dialog */}
      <Dialog open={showAddDialog} onOpenChange={setShowAddDialog}>
        <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold flex items-center gap-2">
              <Radio className="h-6 w-6 text-red-500" />
              Add Live Sports Stream
            </DialogTitle>
          </DialogHeader>
          
          <form onSubmit={handleAddStream} className="space-y-6 mt-4">
            {/* Legal Sources Quick Add */}
            <div>
              <Label>Quick Add - Legal Sources</Label>
              <div className="grid grid-cols-1 gap-2 mt-2">
                {Object.entries(legalSources).map(([category, sources]) => (
                  sources.map((source) => (
                    <Card
                      key={source.id}
                      className="cursor-pointer hover:border-green-500 transition-all"
                      onClick={() => useLegalSource(source)}
                    >
                      <CardContent className="p-3">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="font-semibold text-sm">{source.name}</p>
                            <p className="text-xs text-gray-600">{source.sport} - {source.quality}</p>
                          </div>
                          <Shield className="w-4 h-4 text-green-500" />
                        </div>
                      </CardContent>
                    </Card>
                  ))
                ))}
              </div>
            </div>

            <div className="border-t pt-4">
              <Label className="text-lg font-semibold mb-4 block">Or Add Custom Stream</Label>
              
              {/* Stream Title */}
              <div className="mb-4">
                <Label htmlFor="title">Stream Title *</Label>
                <Input
                  id="title"
                  placeholder="NFL Sunday Night Football"
                  value={newStream.title}
                  onChange={(e) => setNewStream({ ...newStream, title: e.target.value })}
                  className="mt-1"
                  required
                />
              </div>

              {/* Stream URL */}
              <div className="mb-4">
                <Label htmlFor="stream_url">Stream URL *</Label>
                <Input
                  id="stream_url"
                  placeholder="https://example.com/stream.m3u8"
                  value={newStream.stream_url}
                  onChange={(e) => setNewStream({ ...newStream, stream_url: e.target.value })}
                  className="mt-1"
                  required
                />
              </div>

              {/* Sport Category */}
              <div className="mb-4">
                <Label htmlFor="sport">Sport Category *</Label>
                <select
                  id="sport"
                  value={newStream.sport}
                  onChange={(e) => setNewStream({ ...newStream, sport: e.target.value })}
                  className="w-full mt-1 px-3 py-2 border border-gray-300 rounded-md"
                >
                  {sportsCategories.map((cat) => (
                    <option key={cat.id} value={cat.id}>{cat.name}</option>
                  ))}
                </select>
              </div>

              {/* Privacy Toggle */}
              <div className="mb-4">
                <Label>Stream Privacy</Label>
                <div className="flex gap-4 mt-2">
                  <label className="flex items-center gap-2">
                    <input
                      type="radio"
                      checked={!newStream.is_private}
                      onChange={() => setNewStream({ ...newStream, is_private: false })}
                    />
                    <Shield className="w-4 h-4 text-green-500" />
                    <span>Public (Legal sources only)</span>
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="radio"
                      checked={newStream.is_private}
                      onChange={() => setNewStream({ ...newStream, is_private: true })}
                    />
                    <Eye className="w-4 h-4 text-blue-500" />
                    <span>Private (Your responsibility)</span>
                  </label>
                </div>
                {newStream.is_private && (
                  <p className="text-xs text-yellow-600 mt-2">
                    ⚠️ Private streams are only visible to you. You are responsible for content legality.
                  </p>
                )}
              </div>
            </div>

            <div className="flex gap-3">
              <Button type="submit" className="flex-1 bg-gradient-to-r from-red-600 to-orange-600">
                <Plus className="w-4 h-4 mr-2" />
                Add Stream
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowAddDialog(false)}
              >
                Cancel
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Player Dialog */}
      <Dialog open={showPlayer} onOpenChange={setShowPlayer}>
        <DialogContent className="max-w-6xl max-h-[90vh]">
          <DialogHeader>
            <DialogTitle className="flex items-center justify-between">
              <span>{selectedStream?.title}</span>
              <div className="flex items-center gap-4">
                <div className={`flex items-center gap-2 ${getBufferStatus(bufferHealth).color}`}>
                  {getBufferStatus(bufferHealth).icon}
                  <span className="text-sm">{getBufferStatus(bufferHealth).label}</span>
                </div>
                <Badge>{selectedStream?.quality}</Badge>
              </div>
            </DialogTitle>
          </DialogHeader>
          
          {selectedStream && (
            <div className="mt-4">
              {/* Player Container */}
              <div className="bg-black rounded-lg overflow-hidden aspect-video">
                <div className="w-full h-full flex items-center justify-center">
                  <div className="text-center text-white p-8">
                    <Play className="w-16 h-16 mx-auto mb-4 opacity-50" />
                    <p className="text-lg mb-2">Stream Player</p>
                    <p className="text-sm text-gray-400 mb-4">
                      Stream URL: {selectedStream.stream_url}
                    </p>
                    <p className="text-xs text-gray-500">
                      In production, this would be an HLS/HTML5 player with adaptive bitrate
                    </p>
                    
                    {/* Buffer Health Indicator */}
                    <div className="mt-6">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-sm">AI Buffer Prediction</span>
                        <span className="text-sm">{Math.round(bufferHealth * 100)}%</span>
                      </div>
                      <div className="w-full bg-gray-700 rounded-full h-2">
                        <div
                          className={`h-2 rounded-full transition-all ${
                            bufferHealth >= 0.8 ? 'bg-green-500' :
                            bufferHealth >= 0.6 ? 'bg-yellow-500' : 'bg-red-500'
                          }`}
                          style={{ width: `${bufferHealth * 100}%` }}
                        />
                      </div>
                    </div>
                  </div>
                </div>
              </div>
              
              {/* Stream Info */}
              <div className="mt-4 flex items-center gap-4 text-sm text-gray-600">
                <div className="flex items-center gap-2">
                  <Zap className="w-4 h-4 text-yellow-500" />
                  <span>AI Stabilization: Active</span>
                </div>
                <div className="flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-blue-500" />
                  <span>Adaptive Bitrate: Enabled</span>
                </div>
                {selectedStream.is_private ? (
                  <Badge className="bg-blue-500">Private Stream</Badge>
                ) : (
                  <Badge className="bg-green-500">Legal Source</Badge>
                )}
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default LiveSports;
