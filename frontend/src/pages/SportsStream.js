import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { 
  Tv, Play, Grid3x3, Grid2x2, Maximize2, X, 
  Filter, TrendingUp, Clock, Film, Youtube, 
  MonitorPlay, Sparkles, Radio, Plus, Trash2,
  Shield, Eye, EyeOff, Activity, AlertCircle,
  CheckCircle2, ArrowLeft, ExternalLink
} from 'lucide-react';
import { toast } from 'sonner';
import Hls from 'hls.js';

// Helper function for source badges
const getSourceBadge = (source) => {
  const badges = {
    iptv: { color: 'bg-green-500', label: 'IPTV-org' },
    'IPTV-org Sports': { color: 'bg-green-500', label: 'IPTV' },
    'IPTV-org News': { color: 'bg-blue-500', label: 'IPTV News' },
    'IPTV-org Entertainment': { color: 'bg-purple-500', label: 'IPTV' }
  };
  return badges[source] || { color: 'bg-gray-500', label: 'IPTV' };
};

// StreamCard component - moved outside to fix React error
const StreamCard = ({ stream, source, onPlay }) => {
  const badge = getSourceBadge(source);
  
  return (
    <Card className="hover:border-blue-500 transition-all group">
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          {(stream.logo || stream.thumbnail) && (
            <img 
              src={stream.logo || stream.thumbnail} 
              alt={stream.name}
              className="w-16 h-16 rounded-lg object-cover"
              onError={(e) => e.target.style.display = 'none'}
            />
          )}
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-1">
              <h3 className="font-semibold group-hover:text-blue-500">{stream.name}</h3>
              <Badge variant="destructive" className="animate-pulse">
                <span className="w-2 h-2 bg-white rounded-full mr-1"></span>
                LIVE
              </Badge>
            </div>
            <p className="text-xs text-gray-500 mb-2">{stream.description}</p>
            <div className="flex items-center gap-2 flex-wrap">
              <Badge className={`${badge.color} text-white text-xs`}>
                {badge.label}
              </Badge>
              {stream.language && (
                <Badge className="bg-blue-500 text-white text-xs">
                  {stream.language}
                </Badge>
              )}
              {(stream.sport || stream.category) && (
                <Badge variant="outline" className="text-xs">
                  {stream.sport || stream.category}
                </Badge>
              )}
              {stream.country && (
                <Badge variant="outline" className="text-xs">
                  {stream.country}
                </Badge>
              )}
            </div>
          </div>
        </div>
        
        <div className="flex gap-2 mt-3">
          <Button 
            size="sm" 
            className="flex-1"
            onClick={() => onPlay(stream, false)}
          >
            <Play className="w-4 h-4 mr-2" />
            Watch Now
          </Button>
          <Button 
            size="sm" 
            variant="outline"
            onClick={() => {
              // Add to multi-screen functionality
              console.log('Add to multi-screen:', stream.name);
            }}
          >
            <Grid2x2 className="w-4 h-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
};

const SportsStream = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const hlsRef = useRef(null);
  
  // IPTV sports channels organized by language
  const [channelsByLanguage, setChannelsByLanguage] = useState({});
  const [availableLanguages, setAvailableLanguages] = useState([]);
  const [selectedLanguage, setSelectedLanguage] = useState('all');
  
  // Live Sports Engine streams
  const [liveStreams, setLiveStreams] = useState([]);
  const [legalSources, setLegalSources] = useState({});
  
  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [loading, setLoading] = useState(true);
  const [multiScreenMode, setMultiScreenMode] = useState(false);
  const [selectedStreams, setSelectedStreams] = useState([]);
  const [gridLayout, setGridLayout] = useState(2);
  
  // Live Sports controls
  const [viewMode, setViewMode] = useState('public'); // 'public' or 'private'
  const [showAddDialog, setShowAddDialog] = useState(false);
  const [showPlayer, setShowPlayer] = useState(false);
  const [currentStream, setCurrentStream] = useState(null);
  
  // Add stream form
  const [newStream, setNewStream] = useState({
    title: '',
    stream_url: '',
    sport: 'NFL',
    is_private: false,
    stream_type: 'embed',
    quality: '720p',
    teams: []
  });

  useEffect(() => {
    fetchData();
  }, [selectedCategory, viewMode]);

  // HLS.js player initialization
  useEffect(() => {
    console.log('🎬 Player effect triggered');
    console.log('🎬 showPlayer:', showPlayer);
    console.log('🎬 currentStream:', currentStream);
    console.log('🎬 videoRef.current:', videoRef.current);

    if (!showPlayer || !currentStream || !videoRef.current) {
      console.log('⚠️ Skipping player init - missing requirements');
      return;
    }

    const videoElement = videoRef.current;
    const streamUrl = currentStream.stream_url;

    console.log('🎬 Initializing player for:', currentStream.name || currentStream.title);
    console.log('🎬 Stream URL:', streamUrl);
    console.log('🎬 Current stream object:', JSON.stringify(currentStream, null, 2));

    // Check if it's an HLS stream
    if (streamUrl && streamUrl.includes('.m3u8')) {
      if (Hls.isSupported()) {
        console.log('✅ HLS.js is supported, initializing...');
        
        // Clean up previous instance
        if (hlsRef.current) {
          hlsRef.current.destroy();
        }

        const hls = new Hls({
          enableWorker: true,
          lowLatencyMode: true,
          backBufferLength: 90
        });

        hlsRef.current = hls;

        hls.loadSource(streamUrl);
        hls.attachMedia(videoElement);

        hls.on(Hls.Events.MANIFEST_PARSED, () => {
          console.log('✅ HLS manifest parsed, attempting autoplay...');
          videoElement.play().catch(err => {
            console.log('⚠️ Autoplay blocked:', err);
            toast.info('Click play button to start the stream');
          });
        });

        hls.on(Hls.Events.ERROR, (event, data) => {
          console.error('❌ HLS error:', data);
          if (data.fatal) {
            switch (data.type) {
              case Hls.ErrorTypes.NETWORK_ERROR:
                console.log('🔄 Network error, trying to recover...');
                hls.startLoad();
                break;
              case Hls.ErrorTypes.MEDIA_ERROR:
                console.log('🔄 Media error, trying to recover...');
                hls.recoverMediaError();
                break;
              default:
                console.error('💥 Fatal error, cannot recover');
                toast.error('Stream failed to load');
                hls.destroy();
                break;
            }
          }
        });
      } else if (videoElement.canPlayType('application/vnd.apple.mpegurl')) {
        console.log('✅ Native HLS support detected (Safari)');
        videoElement.src = streamUrl;
        videoElement.play().catch(err => {
          console.log('⚠️ Autoplay blocked:', err);
        });
      } else {
        console.error('❌ HLS not supported in this browser');
        toast.error('HLS playback not supported in your browser');
      }
    }

    // Cleanup on unmount
    return () => {
      if (hlsRef.current) {
        console.log('🧹 Cleaning up HLS instance');
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
    };
  }, [showPlayer, currentStream]);

  const fetchData = async () => {
    setLoading(true);
    try {
      // Fetch IPTV sports channels organized by language
      console.log('📡 Fetching IPTV sports channels by language...');
      const iptvRes = await api.get('/iptv/sports/by-language');
      console.log(`✅ Loaded ${iptvRes.data.total_channels} sports channels in ${iptvRes.data.total_languages} languages`);
      
      // Store channels organized by language
      setChannelsByLanguage(iptvRes.data.channels_by_language || {});
      setAvailableLanguages(iptvRes.data.languages || []);

      // Fetch categories (sports types)
      const categoriesRes = await api.get('/sportsstream/categories');
      setCategories(categoriesRes.data.categories || []);

      // Fetch Live Sports Engine streams
      const liveParams = {
        include_private: viewMode === 'private',
        ...(selectedCategory !== 'all' && { sport: selectedCategory })
      };
      const liveRes = await api.get('/livesports/streams', { params: liveParams });
      setLiveStreams(liveRes.data || []);
      
      // Fetch legal sources
      const sourcesRes = await api.get('/livesports/legal-sources');
      setLegalSources(sourcesRes.data.sources || {});
      
    } catch (err) {
      console.error('Failed to fetch data:', err);
      toast.error('Failed to load streams');
    } finally {
      setLoading(false);
    }
  };

  const addToMultiScreen = (stream) => {
    if (selectedStreams.length >= 4) {
      toast.error('Maximum 4 streams allowed');
      return;
    }
    
    if (selectedStreams.find(s => s.id === stream.id)) {
      toast.error('Stream already added');
      return;
    }

    setSelectedStreams([...selectedStreams, stream]);
    setMultiScreenMode(true);
    toast.success(`Added to multi-screen viewer`);
  };

  const removeFromMultiScreen = (streamId) => {
    setSelectedStreams(selectedStreams.filter(s => s.id !== streamId));
    if (selectedStreams.length <= 1) {
      setMultiScreenMode(false);
    }
  };

  // Live Sports Engine functions
  const handleAddLiveStream = async (e) => {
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
      fetchData();
    } catch (err) {
      console.error('Failed to add stream:', err);
      toast.error(err.response?.data?.detail || 'Failed to add stream');
    }
  };

  const handleDeleteLiveStream = async (streamId) => {
    if (!confirm('Are you sure you want to delete this stream?')) return;

    try {
      await api.delete(`/livesports/streams/${streamId}`);
      toast.success('Stream deleted');
      fetchData();
    } catch (err) {
      console.error('Failed to delete stream:', err);
      toast.error('Failed to delete stream');
    }
  };

  const handlePlayStream = (stream, isLiveEngine = false) => {
    // Prevent external navigation - open in embedded player
    console.log('🎯 handlePlayStream called with stream:', stream);
    console.log('🎯 Stream URL:', stream.stream_url);
    console.log('🎯 Is M3U8?', stream.stream_url?.includes('.m3u8'));
    
    setCurrentStream({ ...stream, isLiveEngine });
    setShowPlayer(true);
    
    toast.info(`Opening player for: ${stream.name || stream.title}`);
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

  const getGridClass = () => {
    if (selectedStreams.length === 1) return 'grid-cols-1';
    if (selectedStreams.length === 2 || gridLayout === 2) return 'grid-cols-1 md:grid-cols-2';
    return 'grid-cols-1 md:grid-cols-2';
  };

  const getSourceBadge = (source) => {
    const badges = {
      iptv: { color: 'bg-green-500', label: 'IPTV-org' },
      'IPTV-org Sports': { color: 'bg-green-500', label: 'IPTV' },
      'IPTV-org News': { color: 'bg-blue-500', label: 'IPTV News' },
      'IPTV-org Entertainment': { color: 'bg-purple-500', label: 'IPTV' }
    };
    return badges[source] || { color: 'bg-gray-500', label: 'IPTV' };
  };

  const StreamCard = ({ stream, source }) => {
    const badge = getSourceBadge(source);
    
    return (
      <Card className="hover:border-blue-500 transition-all group">
        <CardContent className="p-4">
          <div className="flex items-start gap-3">
            {(stream.logo || stream.thumbnail) && (
              <img 
                src={stream.logo || stream.thumbnail} 
                alt={stream.name}
                className="w-16 h-16 rounded-lg object-cover"
                onError={(e) => e.target.style.display = 'none'}
              />
            )}
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-1">
                <h3 className="font-semibold group-hover:text-blue-500">{stream.name}</h3>
                <Badge variant="destructive" className="animate-pulse">
                  <span className="w-2 h-2 bg-white rounded-full mr-1"></span>
                  LIVE
                </Badge>
              </div>
              <p className="text-xs text-gray-500 mb-2">{stream.description}</p>
              <div className="flex items-center gap-2 flex-wrap">
                <Badge className={`${badge.color} text-white text-xs`}>
                  {badge.label}
                </Badge>
                {stream.language && (
                  <Badge className="bg-blue-500 text-white text-xs">
                    {stream.language}
                  </Badge>
                )}
                {(stream.sport || stream.category) && (
                  <Badge variant="outline" className="text-xs">
                    {stream.sport || stream.category}
                  </Badge>
                )}
                {stream.country && (
                  <Badge variant="outline" className="text-xs">
                    {stream.country}
                  </Badge>
                )}
              </div>
            </div>
          </div>
          
          <div className="flex gap-2 mt-3">
            <Button 
              size="sm" 
              className="flex-1"
              onClick={() => handlePlayStream(stream, false)}
            >
              <Play className="w-4 h-4 mr-2" />
              Watch Now
            </Button>
            <Button 
              size="sm" 
              variant="outline"
              onClick={() => addToMultiScreen({
                ...stream,
                embed_url: stream.stream_url,
                channel_url: stream.stream_url
              })}
            >
              <Grid2x2 className="w-4 h-4" />
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  };

  return (
    <div className="container mx-auto py-8 px-4 max-w-7xl">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-4xl font-bold mb-2 flex items-center gap-3">
          <div className="relative">
            <Tv className="h-10 w-10 text-blue-500" />
            <Sparkles className="h-5 w-5 text-yellow-400 absolute -top-1 -right-1 animate-pulse" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="bg-gradient-to-r from-blue-600 via-green-600 to-blue-600 bg-clip-text text-transparent">
                SportsStream
              </span>
              <span className="text-2xl text-gray-400">|</span>
              <span className="text-2xl text-gray-300">Legal Sports & Entertainment</span>
            </div>
          </div>
        </h1>
        <div className="ml-14 space-y-2">
          <p className="text-gray-600">
            <strong>100% Legal Streaming</strong> - Free sports channels, official highlights, and public domain content. 
            Watch up to 4 streams simultaneously!
          </p>
          {!loading && Object.keys(channelsByLanguage).length > 0 && (
            <div className="flex items-center gap-3 flex-wrap">
              <Badge className="bg-green-600 text-white">
                <CheckCircle2 className="w-3 h-3 mr-1" />
                {Object.values(channelsByLanguage).flat().length} Sports Channels
              </Badge>
              <Badge className="bg-blue-600 text-white">
                <Activity className="w-3 h-3 mr-1" />
                {availableLanguages.length} Languages Available
              </Badge>
              <Badge className="bg-purple-600 text-white">
                <Shield className="w-3 h-3 mr-1" />
                IPTV-org Verified
              </Badge>
            </div>
          )}
        </div>
      </div>

      {/* Live Sports Controls */}
      <div className="mb-6 flex items-center justify-between flex-wrap gap-4">
        <div className="flex items-center gap-4">
          <Label>View Mode:</Label>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant={viewMode === 'public' ? 'default' : 'outline'}
              onClick={() => { setViewMode('public'); fetchData(); }}
              className={viewMode === 'public' ? 'bg-green-600 hover:bg-green-700' : ''}
            >
              <Shield className="w-4 h-4 mr-2" />
              Public (Legal Only)
            </Button>
            <Button
              size="sm"
              variant={viewMode === 'private' ? 'default' : 'outline'}
              onClick={() => { setViewMode('private'); fetchData(); }}
              className={viewMode === 'private' ? 'bg-blue-600 hover:bg-blue-700' : ''}
            >
              <Eye className="w-4 h-4 mr-2" />
              Private (My Streams)
            </Button>
          </div>
        </div>
        <Button
          onClick={() => setShowAddDialog(true)}
          className="bg-gradient-to-r from-red-600 to-orange-600 hover:from-red-700 hover:to-orange-700"
        >
          <Plus className="w-4 h-4 mr-2" />
          Add Live Stream
        </Button>
      </div>

      {/* Multi-Screen Viewer */}
      {multiScreenMode && selectedStreams.length > 0 && (
        <Card className="mb-6 border-2 border-blue-500 bg-gradient-to-br from-blue-950/10 to-green-950/10">
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <MonitorPlay className="h-5 w-5 text-blue-500" />
                Multi-Screen Viewer ({selectedStreams.length}/4)
              </CardTitle>
              <div className="flex gap-2">
                <Button 
                  size="sm" 
                  variant="outline"
                  onClick={() => setGridLayout(gridLayout === 2 ? 4 : 2)}
                >
                  {gridLayout === 2 ? <Grid2x2 className="w-4 h-4" /> : <Grid3x3 className="w-4 h-4" />}
                </Button>
                <Button 
                  size="sm" 
                  variant="outline"
                  onClick={() => {
                    setMultiScreenMode(false);
                    setSelectedStreams([]);
                  }}
                >
                  <X className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <div className={`grid ${getGridClass()} gap-4`}>
              {selectedStreams.map((stream) => (
                <div key={stream.id} className="relative aspect-video bg-black rounded-lg overflow-hidden">
                  <div className="absolute top-2 right-2 z-10 flex gap-2">
                    <Badge className="bg-blue-500 text-white">{stream.name}</Badge>
                    <Button 
                      size="sm" 
                      variant="destructive"
                      onClick={() => removeFromMultiScreen(stream.id)}
                      className="h-6 w-6 p-0"
                    >
                      <X className="w-3 h-3" />
                    </Button>
                  </div>
                  <iframe
                    src={stream.embed_url || stream.channel_url}
                    className="w-full h-full"
                    frameBorder="0"
                    allow="autoplay; fullscreen"
                    allowFullScreen
                  />
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Language Filter Tabs */}
      <Card className="mb-6 border-2 border-blue-500/30">
        <CardContent className="pt-6">
          <div className="flex items-center gap-2 mb-4">
            <Filter className="h-4 w-4 text-blue-500" />
            <span className="font-semibold">Filter by Language:</span>
            <Badge className="bg-blue-500 text-white">{availableLanguages.length} Languages</Badge>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant={selectedLanguage === 'all' ? 'default' : 'outline'}
              onClick={() => setSelectedLanguage('all')}
              className={selectedLanguage === 'all' ? 'bg-blue-600 hover:bg-blue-700' : ''}
            >
              All Languages
            </Button>
            {availableLanguages.map((language) => (
              <Button
                key={language}
                size="sm"
                variant={selectedLanguage === language ? 'default' : 'outline'}
                onClick={() => setSelectedLanguage(language)}
                className={selectedLanguage === language ? 'bg-blue-600 hover:bg-blue-700' : ''}
              >
                {language}
                <Badge variant="secondary" className="ml-2">
                  {channelsByLanguage[language]?.length || 0}
                </Badge>
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Category Filters */}
      <Card className="mb-6">
        <CardContent className="pt-6">
          <div className="flex items-center gap-2 mb-4">
            <Filter className="h-4 w-4 text-gray-500" />
            <span className="font-semibold text-sm">Filter by Sport Type:</span>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant={selectedCategory === 'all' ? 'default' : 'outline'}
              onClick={() => setSelectedCategory('all')}
            >
              All Sports
            </Button>
            {categories.map((category) => (
              <Button
                key={category}
                size="sm"
                variant={selectedCategory === category ? 'default' : 'outline'}
                onClick={() => setSelectedCategory(category)}
              >
                {category}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      {loading ? (
        <div className="text-center py-12">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500 mx-auto"></div>
          <p className="text-gray-500 mt-4">Loading streams...</p>
        </div>
      ) : (
        <>
          {/* Live Sports Engine Streams */}
          {liveStreams && liveStreams.length > 0 && (
            <div className="mb-8">
              <div className="flex items-center gap-2 mb-4">
                <Radio className="h-5 w-5 text-red-500 animate-pulse" />
                <h2 className="text-2xl font-bold">Live Sports Engine</h2>
                <Badge className="bg-red-500 text-white">AI-Powered</Badge>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {liveStreams.map((stream) => (
                  <Card key={stream.stream_id} className="hover:border-red-500 transition-all group">
                    <CardContent className="p-4">
                      <div className="flex items-start justify-between mb-2">
                        <h3 className="font-semibold flex-1">{stream.title}</h3>
                        {stream.is_private ? (
                          <Badge className="bg-blue-500 text-white text-xs">
                            <EyeOff className="w-3 h-3 mr-1" />
                            Private
                          </Badge>
                        ) : (
                          <Badge className="bg-green-500 text-white text-xs">
                            <Shield className="w-3 h-3 mr-1" />
                            Public
                          </Badge>
                        )}
                      </div>
                      <div className="flex items-center gap-2 mb-2 flex-wrap">
                        <Badge variant="outline" className="text-xs">{stream.sport}</Badge>
                        <Badge variant="outline" className="text-xs">{stream.quality}</Badge>
                        {stream.buffer_health >= 0.8 && (
                          <div className="flex items-center gap-1 text-xs text-green-600">
                            <CheckCircle2 className="w-3 h-3" />
                            Excellent
                          </div>
                        )}
                      </div>
                      {stream.tags && stream.tags.length > 0 && (
                        <div className="flex flex-wrap gap-1 mb-2">
                          {stream.tags.slice(0, 3).map((tag) => (
                            <span key={tag} className="text-xs px-2 py-0.5 bg-gray-200 rounded">
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                      <div className="flex gap-2 mt-3">
                        <Button 
                          size="sm" 
                          className="flex-1 bg-red-600 hover:bg-red-700"
                          onClick={() => handlePlayStream(stream, true)}
                        >
                          <Play className="w-4 h-4 mr-2" />
                          Watch Live
                        </Button>
                        {stream.is_private && (
                          <Button
                            size="sm"
                            variant="destructive"
                            onClick={() => handleDeleteLiveStream(stream.stream_id)}
                          >
                            <Trash2 className="w-4 h-4" />
                          </Button>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>
          )}

          {/* IPTV Channels Organized by Language */}
          {Object.keys(channelsByLanguage).length > 0 && (
            selectedLanguage === 'all' ? (
              // Show all languages as separate sections
              Object.entries(channelsByLanguage).map(([language, channels]) => {
                // Apply category filter if selected
                const filteredChannels = selectedCategory === 'all' 
                  ? channels 
                  : channels.filter(ch => ch.category?.toLowerCase().includes(selectedCategory.toLowerCase()));
                
                if (filteredChannels.length === 0) return null;
                
                return (
                  <div key={language} className="mb-8">
                    <div className="flex items-center gap-2 mb-4">
                      <Tv className="h-5 w-5 text-green-500" />
                      <h2 className="text-2xl font-bold">{language} Sports Channels</h2>
                      <Badge className="bg-green-500 text-white">
                        {filteredChannels.length} Channels
                      </Badge>
                      <Badge variant="outline">IPTV-org</Badge>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                      {filteredChannels.map((stream) => (
                        <StreamCard key={stream.id} stream={stream} source="iptv" />
                      ))}
                    </div>
                  </div>
                );
              })
            ) : (
              // Show only selected language
              channelsByLanguage[selectedLanguage] && (
                <div className="mb-8">
                  <div className="flex items-center gap-2 mb-4">
                    <Tv className="h-5 w-5 text-green-500" />
                    <h2 className="text-2xl font-bold">{selectedLanguage} Sports Channels</h2>
                    <Badge className="bg-green-500 text-white">
                      {channelsByLanguage[selectedLanguage].length} Channels
                    </Badge>
                    <Badge variant="outline">IPTV-org</Badge>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                    {channelsByLanguage[selectedLanguage].map((stream) => (
                      <StreamCard key={stream.id} stream={stream} source="iptv" />
                    ))}
                  </div>
                </div>
              )
            )
          )}

          {/* YouTube Channels - REMOVED (iframe embedding not allowed) */}

          {/* Twitch Streams - REMOVED (iframe embedding not allowed) */}

          {/* Public Domain & Archive.org - REMOVED */}

          {/* Info Banner */}
          <Card className="border-green-500/30 bg-green-950/10">
            <CardContent className="pt-6">
              <div className="flex items-start gap-3">
                <div className="p-2 bg-green-500/20 rounded-lg">
                  <Sparkles className="h-5 w-5 text-green-500" />
                </div>
                <div>
                  <h3 className="font-semibold mb-1 text-green-700">100% Legal Content</h3>
                  <p className="text-sm text-gray-600">
                    All streams and content on SportsStream are legally available. We only feature:
                  </p>
                  <ul className="text-sm text-gray-600 mt-2 space-y-1">
                    <li>• Free, legal sports channels (Pluto TV)</li>
                  </ul>
                </div>
              </div>
            </CardContent>
          </Card>
        </>
      )}

      {/* Add Live Stream Dialog */}
      <Dialog open={showAddDialog} onOpenChange={setShowAddDialog}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold flex items-center gap-2">
              <Radio className="h-6 w-6 text-red-500" />
              Add Live Sports Stream
            </DialogTitle>
          </DialogHeader>
          
          <form onSubmit={handleAddLiveStream} className="space-y-4 mt-4">
            {/* Quick Add Legal Sources */}
            {Object.keys(legalSources).length > 0 && (
              <div>
                <Label className="text-sm font-semibold mb-2 block">Quick Add - Legal Sources</Label>
                <div className="grid grid-cols-1 gap-2 max-h-40 overflow-y-auto">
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
            )}

            <div className="border-t pt-4">
              <Label className="text-sm font-semibold mb-3 block">Or Add Custom Stream</Label>
              
              <div className="space-y-3">
                <div>
                  <Label htmlFor="title" className="text-xs">Stream Title *</Label>
                  <Input
                    id="title"
                    placeholder="NFL Sunday Night Football"
                    value={newStream.title}
                    onChange={(e) => setNewStream({ ...newStream, title: e.target.value })}
                    className="mt-1"
                    required
                  />
                </div>

                <div>
                  <Label htmlFor="stream_url" className="text-xs">Stream URL *</Label>
                  <Input
                    id="stream_url"
                    placeholder="https://example.com/stream.m3u8"
                    value={newStream.stream_url}
                    onChange={(e) => setNewStream({ ...newStream, stream_url: e.target.value })}
                    className="mt-1"
                    required
                  />
                </div>

                <div>
                  <Label htmlFor="sport" className="text-xs">Sport *</Label>
                  <select
                    id="sport"
                    value={newStream.sport}
                    onChange={(e) => setNewStream({ ...newStream, sport: e.target.value })}
                    className="w-full mt-1 px-3 py-2 border border-gray-300 rounded-md text-sm"
                  >
                    <option value="NFL">NFL</option>
                    <option value="NBA">NBA</option>
                    <option value="UFC">UFC</option>
                    <option value="MLB">MLB</option>
                    <option value="NCAA">NCAA</option>
                    <option value="Soccer">Soccer</option>
                    <option value="NHL">NHL</option>
                  </select>
                </div>

                <div>
                  <Label className="text-xs mb-2 block">Privacy</Label>
                  <div className="flex gap-3">
                    <label className="flex items-center gap-2 text-sm">
                      <input
                        type="radio"
                        checked={!newStream.is_private}
                        onChange={() => setNewStream({ ...newStream, is_private: false })}
                      />
                      <Shield className="w-4 h-4 text-green-500" />
                      <span>Public (Legal)</span>
                    </label>
                    <label className="flex items-center gap-2 text-sm">
                      <input
                        type="radio"
                        checked={newStream.is_private}
                        onChange={() => setNewStream({ ...newStream, is_private: true })}
                      />
                      <Eye className="w-4 h-4 text-blue-500" />
                      <span>Private</span>
                    </label>
                  </div>
                  {newStream.is_private && (
                    <p className="text-xs text-yellow-600 mt-2">
                      ⚠️ Private streams are only visible to you. You are responsible for content legality.
                    </p>
                  )}
                </div>
              </div>
            </div>

            <div className="flex gap-3 pt-2">
              <Button type="submit" className="flex-1 bg-gradient-to-r from-red-600 to-orange-600">
                <Plus className="w-4 h-4 mr-2" />
                Add Stream
              </Button>
              <Button type="button" variant="outline" onClick={() => setShowAddDialog(false)}>
                Cancel
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Player Dialog */}
      <Dialog open={showPlayer} onOpenChange={setShowPlayer}>
        <DialogContent className="max-w-4xl">
          <DialogHeader>
            <div className="flex items-center gap-3 mb-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowPlayer(false)}
                className="hover:bg-gray-100"
              >
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back to Streams
              </Button>
            </div>
            <DialogTitle className="flex items-center justify-between">
              <span>{currentStream?.title || currentStream?.name}</span>
              {currentStream?.isLiveEngine && (
                <Badge className="bg-red-500">Live Engine</Badge>
              )}
            </DialogTitle>
          </DialogHeader>
          
          {currentStream && (
            <div className="mt-4">
              {/* Player Container */}
              <div className="bg-black rounded-lg overflow-hidden aspect-video">
                {currentStream.stream_url || currentStream.embed_url || currentStream.channel_url ? (
                  <div className="w-full h-full">
                    {/* Check if it's an M3U8/HLS stream */}
                    {currentStream.stream_url?.includes('.m3u8') ? (
                      /* HLS Stream with HLS.js */
                      <video
                        ref={videoRef}
                        className="w-full h-full bg-black"
                        controls
                        playsInline
                      >
                        Your browser does not support the video tag.
                      </video>
                    ) : currentStream.embed_url || currentStream.channel_url ? (
                      /* Iframe Embed */
                      <iframe
                        className="w-full h-full"
                        src={currentStream.embed_url || currentStream.channel_url}
                        frameBorder="0"
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                        allowFullScreen
                        title={currentStream.title || currentStream.name}
                      />
                    ) : (
                      /* Direct video URL */
                      <video 
                        className="w-full h-full"
                        controls
                        autoPlay
                        playsInline
                        src={currentStream.stream_url}
                      >
                        Your browser does not support the video tag.
                      </video>
                    )}
                  </div>
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-white p-8">
                    <div className="text-center">
                      <Play className="w-16 h-16 mx-auto mb-4 opacity-50" />
                      <p className="text-lg mb-2">No stream URL available</p>
                      <p className="text-xs text-gray-400">Debug info:</p>
                      <pre className="text-xs text-left mt-2 p-2 bg-gray-900 rounded">
                        {JSON.stringify(currentStream, null, 2)}
                      </pre>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default SportsStream;
