import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Badge } from '@/components/ui/badge';
import { Film, Search, LogOut, User, Sparkles, Play, Plus, Check, Flag, Tv, Radio, ArrowLeft } from 'lucide-react';
import { toast } from 'sonner';
import ReportDialog from '@/components/ReportDialog';

const FlixSyncTV = () => {
  const { user, logout, api } = useAuth();
  const navigate = useNavigate();
  
  // Add API request interceptor for debugging
  useEffect(() => {
    const requestInterceptor = api.interceptors.request.use(
      (config) => {
        console.log(`📡 API REQUEST: ${config.method.toUpperCase()} ${config.url}`);
        return config;
      },
      (error) => {
        console.error('❌ API REQUEST ERROR:', error);
        return Promise.reject(error);
      }
    );
    
    const responseInterceptor = api.interceptors.response.use(
      (response) => {
        console.log(`✅ API RESPONSE: ${response.config.method.toUpperCase()} ${response.config.url} - ${response.status}`);
        return response;
      },
      (error) => {
        console.error(`❌ API RESPONSE ERROR: ${error.config?.method?.toUpperCase()} ${error.config?.url} - ${error.response?.status}`, error.response?.data);
        return Promise.reject(error);
      }
    );
    
    return () => {
      api.interceptors.request.eject(requestInterceptor);
      api.interceptors.response.eject(responseInterceptor);
    };
  }, [api]);
  const [content, setContent] = useState([]);
  const [externalContent, setExternalContent] = useState([]);
  const [externalChannels, setExternalChannels] = useState([]);
  const [watchlist, setWatchlist] = useState([]);
  const [continueWatching, setContinueWatching] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedTab, setSelectedTab] = useState('all'); // 'all', 'user', 'external', 'channels', 'live_tv'
  const [showReportDialog, setShowReportDialog] = useState(false);
  const [reportContent, setReportContent] = useState(null);
  
  // Content Aggregator - Pluto TV Live Channels
  const [plutoChannels, setPlutoChannels] = useState([]);
  const [plutoCategories, setPlutoCategories] = useState([]);
  const [selectedPlutoCategory, setSelectedPlutoCategory] = useState('all');
  const [loadingPluto, setLoadingPluto] = useState(false);
  
  // Unified Content Search states
  const [searchResults, setSearchResults] = useState([]);
  const [showSearchResults, setShowSearchResults] = useState(false);
  const [requestedContent, setRequestedContent] = useState(null);
  const [relatedContent, setRelatedContent] = useState([]);
  
  // Player state
  const [showPlayer, setShowPlayer] = useState(false);
  const [currentContent, setCurrentContent] = useState(null);

  useEffect(() => {
    loadContent();
    loadExternalContent();
    loadExternalChannels();
    loadWatchlist();
    loadContinueWatching();
    loadPlutoChannels();
    loadPlutoCategories();
  }, []);

  const loadContent = async () => {
    try {
      const res = await api.get('/vod/content');
      setContent(res.data);
    } catch (err) {
      toast.error('Failed to load content');
    }
  };

  const loadExternalContent = async () => {
    try {
      const res = await api.get('/stremio/content?min_rating=6.0');
      setExternalContent(res.data);
    } catch (err) {
      console.error('Failed to load external content:', err);
    }
  };

  const loadExternalChannels = async () => {
    try {
      const res = await api.get('/stremio/channels');
      setExternalChannels(res.data);
    } catch (err) {
      console.error('Failed to load external channels:', err);
    }
  };

  const loadWatchlist = async () => {
    try {
      const res = await api.get('/vod/watchlist');
      setWatchlist(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const loadContinueWatching = async () => {
    try {
      const res = await api.get('/vod/continue-watching');
      setContinueWatching(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const loadPlutoChannels = async (category = null) => {
    try {
      setLoadingPluto(true);
      const params = category && category !== 'all' ? { category } : {};
      const res = await api.get('/content-aggregator/pluto-tv/channels', { params });
      
      if (res.data.success) {
        setPlutoChannels(res.data.channels || []);
        toast.success(`Loaded ${res.data.total_channels} Pluto TV channels`, { duration: 2000 });
      }
    } catch (err) {
      console.error('Failed to load Pluto TV channels:', err);
      toast.error('Failed to load live TV channels');
    } finally {
      setLoadingPluto(false);
    }
  };

  const loadPlutoCategories = async () => {
    try {
      const res = await api.get('/content-aggregator/pluto-tv/categories');
      
      if (res.data.success) {
        setPlutoCategories(['all', ...res.data.categories]);
      }
    } catch (err) {
      console.error('Failed to load Pluto TV categories:', err);
    }
  };

  const handlePlutoCategoryChange = (category) => {
    setSelectedPlutoCategory(category);
    loadPlutoChannels(category !== 'all' ? category : null);
  };

  const isInWatchlist = (contentId) => {
    return watchlist.some(item => item.id === contentId);
  };

  const toggleWatchlist = async (contentId) => {
    try {
      if (isInWatchlist(contentId)) {
        await api.delete(`/vod/watchlist/${contentId}`);
        toast.success('Removed from watchlist');
      } else {
        await api.post(`/vod/watchlist/${contentId}`);
        toast.success('Added to watchlist');
      }
      loadWatchlist();
    } catch (err) {
      toast.error('Failed to update watchlist');
    }
  };

  const handleReport = (item) => {
    setReportContent(item);
    setShowReportDialog(true);
  };

  // Unified Content Search - FlixSyncTV only
  const handleUnifiedSearch = async (query) => {
    if (!query || query.trim().length < 2) {
      setShowSearchResults(false);
      return;
    }

    try {
      const res = await api.post('/flixsync/search', {
        query: query.trim(),
        limit: 20
      });
      
      if (res.data.success) {
        setSearchResults(res.data.results);
        setShowSearchResults(true);
        
        if (res.data.results.length === 0) {
          toast.info('No results found in FlixSyncTV catalog');
        }
      }
    } catch (err) {
      console.error('Search failed:', err);
      toast.error('Search failed');
    }
  };

  // Content Request - Auto-redirect to FlixSyncTV version
  const handleContentRequest = async (query) => {
    if (!query || query.trim().length < 2) {
      return;
    }

    try {
      const res = await api.post('/flixsync/request-content', {
        query: query.trim()
      });
      
      if (res.data.success && res.data.found) {
        setRequestedContent(res.data.content);
        setRelatedContent(res.data.related);
        setShowSearchResults(false);
        
        toast.success(`Found: ${res.data.content.title} on FlixSyncTV`);
        
        // Auto-redirect to content
        if (res.data.redirect_url) {
          navigate(res.data.redirect_url);
        }
      } else {
        toast.warning(res.data.message || 'Content not found in FlixSyncTV catalog');
      }
    } catch (err) {
      console.error('Content request failed:', err);
      toast.error('Failed to find content');
    }
  };

  const handleSearchKeyPress = (e) => {
    if (e.key === 'Enter') {
      handleContentRequest(searchQuery);
    }
  };

  const handlePlayContent = (item) => {
    try {
      console.log('=== handlePlayContent called ===');
      console.log('Full item:', JSON.stringify(item, null, 2));
      console.log('Item source:', item.source, 'Item type:', item.type);
      console.log('Source check: item.source === "Pluto TV"?', item.source === 'Pluto TV');
      console.log('Type check: item.type === "live_tv"?', item.type === 'live_tv');
      
      // CRITICAL CHECK: Ensure we NEVER make API calls for Pluto TV
      if (!item || !item.source) {
        console.error('❌ Invalid item passed to handlePlayContent');
        toast.error('Invalid channel data');
        return;
      }
      
      // For Pluto TV channels OR any live_tv type, use the stream_url directly
      if (item.source === 'Pluto TV' || item.type === 'live_tv' || item.type === 'channel') {
        console.log('✅ Playing Pluto TV/Live TV channel directly, NO BACKEND FETCH');
        console.log('✅ This should NOT trigger any API calls');
        console.log('✅ Setting currentContent and opening player...');
        
        // Verify we have required data
        if (!item.video_url && !item.stream_url) {
          console.error('❌ No stream URL found');
          console.error('Item has:', Object.keys(item));
          toast.error('No stream URL available');
          return;
        }
        
        // Already has all needed data, no need to fetch from backend
        console.log('✅ About to call setCurrentContent...');
        setCurrentContent(item);
        console.log('✅ About to call setShowPlayer(true)...');
        setShowPlayer(true);
        console.log('✅ Player should open now!');
        toast.success(`Playing: ${item.title}`, { duration: 2000 });
        return; // EARLY RETURN - do not continue
      } else {
        console.log('Playing regular content (not Pluto TV or live_tv)');
        // For other content, existing logic
        setCurrentContent(item);
        setShowPlayer(true);
      }
    } catch (error) {
      console.error('❌ Error in handlePlayContent:', error);
      toast.error(`Error: ${error.message}`);
    }
  };

  const filteredContent = content.filter(item => 
    item.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    item.description.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const filteredExternalContent = externalContent.filter(item =>
    item.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    item.description.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const allContent = selectedTab === 'all' 
    ? [...filteredContent, ...filteredExternalContent]
    : selectedTab === 'user'
    ? filteredContent
    : filteredExternalContent;

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-blue-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <Film className="w-7 h-7 text-blue-400" />
            <span className="text-2xl font-bold text-white">FlixSyncTV</span>
          </div>
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              onClick={() => navigate('/')}
              data-testid="home-btn"
            >
              <Film className="w-4 h-4 mr-2" />
              Home
            </Button>
            <Button 
              variant="ghost" 
              onClick={() => navigate('/flixsync/sportsstream')}
              data-testid="sportsstream-nav-btn"
              className="border border-blue-500/50 hover:bg-blue-500/20"
            >
              <Tv className="w-4 h-4 mr-2" />
              SportsStream (+ Live Sports)
            </Button>
            {user?.role === 'creator' && (
              <Button 
                variant="ghost" 
                onClick={() => navigate('/creator')}
                data-testid="view-creatorhub-btn"
              >
                <Sparkles className="w-4 h-4 mr-2" />
                CreatorHub
              </Button>
            )}
            <Button 
              variant="ghost" 
              onClick={() => navigate('/account')}
              data-testid="account-btn"
            >
              <User className="w-4 h-4 mr-2" />
              Account
            </Button>
            <Button variant="ghost" onClick={logout} data-testid="logout-btn">
              <LogOut className="w-4 h-4 mr-2" />
              Logout
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Unified Search Bar - FlixSyncTV Only */}
        <div className="mb-8">
          <div className="relative max-w-2xl">
            <Search className="absolute left-4 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
            <Input
              placeholder="Request any movie, show, or sports stream (FlixSyncTV only)..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                handleUnifiedSearch(e.target.value);
              }}
              onKeyPress={handleSearchKeyPress}
              className="pl-12 py-6 bg-slate-800/50 border-slate-700 text-white text-lg"
              data-testid="search-input"
            />
            {searchQuery && (
              <Button
                size="sm"
                onClick={() => handleContentRequest(searchQuery)}
                className="absolute right-2 top-1/2 transform -translate-y-1/2 bg-blue-600 hover:bg-blue-700"
              >
                Find on FlixSyncTV
              </Button>
            )}
          </div>
          <p className="text-xs text-gray-500 mt-2">
            🔒 Showing only official FlixSyncTV content - No external links or unauthorized streams
          </p>
          
          {/* Search Results Dropdown */}
          {showSearchResults && searchResults.length > 0 && (
            <div className="mt-4 bg-slate-800/90 border border-slate-700 rounded-lg shadow-xl max-h-96 overflow-y-auto">
              <div className="p-4">
                <p className="text-sm text-gray-400 mb-3">
                  Found {searchResults.length} results in FlixSyncTV catalog
                </p>
                {searchResults.map((item) => (
                  <div
                    key={item.id}
                    onClick={() => {
                      setSearchQuery(item.title);
                      handleContentRequest(item.title);
                    }}
                    className="p-3 hover:bg-slate-700/50 rounded cursor-pointer mb-2 transition-all"
                  >
                    <div className="flex items-start gap-3">
                      <div className="flex-1">
                        <h4 className="text-white font-semibold">{item.title}</h4>
                        <p className="text-sm text-gray-400 line-clamp-1">{item.description}</p>
                        <div className="flex items-center gap-2 mt-1">
                          <span className="text-xs px-2 py-0.5 bg-blue-600/30 text-blue-300 rounded">
                            {item.type}
                          </span>
                          <span className="text-xs text-gray-500">{item.source}</span>
                          {item.match_score && (
                            <span className="text-xs text-green-400">
                              {Math.round(item.match_score * 100)}% match
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Content Type Tabs */}
        <div className="mb-8 flex gap-4 border-b border-slate-700">
          <button
            onClick={() => setSelectedTab('all')}
            className={`px-6 py-3 font-semibold transition-colors ${
              selectedTab === 'all'
                ? 'text-blue-400 border-b-2 border-blue-400'
                : 'text-gray-400 hover:text-white'
            }`}
            data-testid="tab-all"
          >
            All Content
          </button>
          <button
            onClick={() => setSelectedTab('user')}
            className={`px-6 py-3 font-semibold transition-colors ${
              selectedTab === 'user'
                ? 'text-blue-400 border-b-2 border-blue-400'
                : 'text-gray-400 hover:text-white'
            }`}
            data-testid="tab-user"
          >
            Creator Content ({content.length})
          </button>
          <button
            onClick={() => setSelectedTab('external')}
            className={`px-6 py-3 font-semibold transition-colors ${
              selectedTab === 'external'
                ? 'text-blue-400 border-b-2 border-blue-400'
                : 'text-gray-400 hover:text-white'
            }`}
            data-testid="tab-external"
          >
            Public Domain ({externalContent.length})
          </button>
          <button
            onClick={() => setSelectedTab('channels')}
            className={`px-6 py-3 font-semibold transition-colors ${
              selectedTab === 'channels'
                ? 'text-blue-400 border-b-2 border-blue-400'
                : 'text-gray-400 hover:text-white'
            }`}
            data-testid="tab-channels"
          >
            Live Channels ({externalChannels.length})
          </button>
          <button
            onClick={() => setSelectedTab('live_tv')}
            className={`px-6 py-3 font-semibold transition-colors ${
              selectedTab === 'live_tv'
                ? 'text-blue-400 border-b-2 border-blue-400'
                : 'text-gray-400 hover:text-white'
            }`}
            data-testid="tab-live-tv"
          >
            <Radio className="w-4 h-4 inline-block mr-2" />
            Live TV ({plutoChannels.length})
          </button>
        </div>

        {/* Continue Watching */}
        {continueWatching.length > 0 && (
          <section className="mb-12">
            <h2 className="text-2xl font-bold text-white mb-4">Continue Watching</h2>
            <div className="content-grid" data-testid="continue-watching-grid">
              {continueWatching.map((item) => (
                <ContentCard 
                  key={item.id} 
                  item={item} 
                  navigate={navigate}
                  isInWatchlist={isInWatchlist(item.id)}
                  onToggleWatchlist={() => toggleWatchlist(item.id)}
                  onReport={handleReport}
                  onPlay={handlePlayContent}
                />
              ))}
            </div>
          </section>
        )}

        {/* My Watchlist */}
        {watchlist.length > 0 && (
          <section className="mb-12">
            <h2 className="text-2xl font-bold text-white mb-4">My Watchlist</h2>
            <div className="content-grid" data-testid="watchlist-grid">
              {watchlist.map((item) => (
                <ContentCard 
                  key={item.id} 
                  item={item} 
                  navigate={navigate}
                  isInWatchlist={true}
                  onToggleWatchlist={() => toggleWatchlist(item.id)}
                  onReport={handleReport}
                  onPlay={handlePlayContent}
                />
              ))}
            </div>
          </section>
        )}

        {/* All Content */}
        <section>
          <h2 className="text-2xl font-bold text-white mb-4">
            {searchQuery ? 'Search Results' : 
             selectedTab === 'live_tv' ? 'Live TV Channels (Pluto TV)' :
             selectedTab === 'channels' ? 'Live Channels' :
             selectedTab === 'external' ? 'Public Domain Movies' :
             selectedTab === 'user' ? 'Creator Content' : 'Browse Content'}
          </h2>
          
          {/* Pluto TV Category Filters */}
          {selectedTab === 'live_tv' && plutoCategories.length > 0 && (
            <div className="mb-6 flex flex-wrap gap-2">
              {plutoCategories.map((category) => (
                <Button
                  key={category}
                  variant={selectedPlutoCategory === category ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => handlePlutoCategoryChange(category)}
                  className={selectedPlutoCategory === category ? 'bg-blue-600' : ''}
                >
                  {category === 'all' ? 'All Categories' : category}
                </Button>
              ))}
            </div>
          )}
          
          {selectedTab === 'live_tv' ? (
            loadingPluto ? (
              <div className="text-center py-20">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-400 mx-auto mb-4"></div>
                <p className="text-gray-400">Loading Pluto TV channels...</p>
              </div>
            ) : plutoChannels.length === 0 ? (
              <div className="text-center py-20">
                <Radio className="w-20 h-20 text-gray-600 mx-auto mb-4" />
                <h3 className="text-2xl font-semibold text-gray-400 mb-2">No channels available</h3>
                <p className="text-gray-500">Pluto TV channels will appear here</p>
              </div>
            ) : (
              <div className="content-grid" data-testid="pluto-channels-grid">
                {plutoChannels.map((channel) => (
                  <PlutoChannelCard 
                    key={channel.id} 
                    channel={channel}
                    onPlay={handlePlayContent}
                  />
                ))}
              </div>
            )
          ) : selectedTab === 'channels' ? (
            externalChannels.length === 0 ? (
              <div className="text-center py-20" data-testid="empty-channels">
                <Film className="w-20 h-20 text-gray-600 mx-auto mb-4" />
                <h3 className="text-2xl font-semibold text-gray-400 mb-2">No channels available yet</h3>
                <p className="text-gray-500">Live channels will appear here once synced</p>
              </div>
            ) : (
              <div className="content-grid" data-testid="channels-grid">
                {externalChannels.map((channel) => (
                  <ChannelCard 
                    key={channel.id} 
                    channel={channel}
                    onPlay={handlePlayContent}
                  />
                ))}
              </div>
            )
          ) : (
            allContent.length === 0 ? (
              <div className="text-center py-20" data-testid="empty-content">
                <Film className="w-20 h-20 text-gray-600 mx-auto mb-4" />
                <h3 className="text-2xl font-semibold text-gray-400 mb-2">
                  {searchQuery ? 'No results found' : 'No content available yet'}
                </h3>
                <p className="text-gray-500">
                  {searchQuery ? 'Try a different search term' : 'Check back soon for new content'}
                </p>
              </div>
            ) : (
              <div className="content-grid" data-testid="content-grid">
                {allContent.map((item) => (
                  <ContentCard 
                    key={item.id} 
                    item={item} 
                    navigate={navigate}
                    isInWatchlist={isInWatchlist(item.id)}
                    onToggleWatchlist={() => toggleWatchlist(item.id)}
                    isExternal={item.source !== undefined}
                    onReport={handleReport}
                    onPlay={handlePlayContent}
                  />
                ))}
              </div>
            )
          )}
        </section>
      </main>

      {/* Player Dialog */}
      <Dialog open={showPlayer} onOpenChange={setShowPlayer}>
        <DialogContent className="max-w-6xl max-h-[90vh]">
          <DialogHeader>
            <div className="flex items-center gap-3 mb-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowPlayer(false)}
                className="hover:bg-gray-100"
              >
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back to Catalog
              </Button>
            </div>
            <DialogTitle className="flex items-center justify-between">
              <span>{currentContent?.title}</span>
              <div className="flex items-center gap-2">
                {currentContent?.type && (
                  <Badge>{currentContent.type}</Badge>
                )}
                {currentContent?.year && (
                  <Badge variant="outline">{currentContent.year}</Badge>
                )}
              </div>
            </DialogTitle>
          </DialogHeader>
          
          {currentContent && (
            <div className="space-y-4">
              {/* Video Player Container */}
              <div className="bg-black rounded-lg overflow-hidden aspect-video">
                {currentContent.video_url ? (
                  <div className="w-full h-full">
                    {/* For Pluto TV, YouTube, Twitch embeds */}
                    {(currentContent.video_url.includes('pluto.tv') || 
                      currentContent.video_url.includes('youtube.com') ||
                      currentContent.video_url.includes('youtu.be') ||
                      currentContent.video_url.includes('twitch.tv') ||
                      currentContent.video_url.includes('archive.org') ||
                      currentContent.embed_url ||
                      currentContent.channel_url) ? (
                      <iframe
                        className="w-full h-full"
                        src={currentContent.video_url || currentContent.embed_url || currentContent.channel_url}
                        frameBorder="0"
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                        allowFullScreen
                        title={currentContent.title}
                      />
                    ) : currentContent.video_url.includes('.m3u8') || currentContent.video_url.includes('hls') || currentContent.stream_url ? (
                      /* For HLS/M3U8 streams - Try iframe first, fallback to info */
                      currentContent.source === 'Pluto TV' ? (
                        <iframe
                          className="w-full h-full"
                          src={`https://pluto.tv/live-tv/${currentContent.slug || currentContent.id}`}
                          frameBorder="0"
                          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                          allowFullScreen
                          title={currentContent.title}
                        />
                      ) : (
                        <div className="w-full h-full flex items-center justify-center text-white p-8">
                          <div className="text-center max-w-2xl">
                            <Radio className="w-16 h-16 mx-auto mb-4 opacity-50" />
                            <p className="text-lg mb-2 font-semibold">{currentContent.title}</p>
                            <p className="text-sm text-blue-400 mb-4">Live Stream Available</p>
                            {currentContent.current_program && (
                              <div className="mb-4 p-3 bg-slate-800 rounded">
                                <p className="text-xs text-blue-400 mb-1">NOW PLAYING:</p>
                                <p className="text-white">{currentContent.current_program.title}</p>
                              </div>
                            )}
                            <div className="bg-slate-800 p-4 rounded text-left mb-4">
                              <p className="text-xs text-gray-400 mb-2">Stream URL:</p>
                              <p className="text-xs text-blue-300 break-all font-mono">{currentContent.video_url || currentContent.stream_url}</p>
                            </div>
                            <p className="text-xs text-gray-400">
                              Note: HLS streams require a compatible player. You can use VLC or similar media player with the URL above.
                            </p>
                          </div>
                        </div>
                      )
                    ) : (
                      /* For regular video URLs (MP4, WebM, etc) */
                      <video 
                        className="w-full h-full"
                        controls
                        autoPlay
                        src={currentContent.video_url}
                      >
                        Your browser does not support the video tag.
                      </video>
                    )}
                  </div>
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-white p-8">
                    <div className="text-center">
                      <Film className="w-16 h-16 mx-auto mb-4 opacity-50" />
                      <p className="text-lg mb-2">{currentContent.title}</p>
                      <p className="text-sm text-gray-400">Video player placeholder</p>
                    </div>
                  </div>
                )}
              </div>

              {/* Content Info */}
              {currentContent.description && (
                <div>
                  <h3 className="text-lg font-semibold mb-2">Description</h3>
                  <p className="text-gray-600">{currentContent.description}</p>
                </div>
              )}

              {currentContent.genre && currentContent.genre.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold mb-2">Genres</h3>
                  <div className="flex flex-wrap gap-2">
                    {currentContent.genre.map((g) => (
                      <Badge key={g} variant="outline">{g}</Badge>
                    ))}
                  </div>
                </div>
              )}
              
              {/* Show current and next program for live TV */}
              {currentContent.source === 'Pluto TV' && (
                <div className="space-y-3">
                  {currentContent.current_program && (
                    <div className="p-3 bg-blue-50 border border-blue-200 rounded">
                      <p className="text-xs text-blue-600 font-semibold mb-1">NOW PLAYING:</p>
                      <p className="text-sm font-medium text-gray-900">{currentContent.current_program.title}</p>
                    </div>
                  )}
                  {currentContent.next_program && (
                    <div className="p-3 bg-gray-50 border border-gray-200 rounded">
                      <p className="text-xs text-gray-600 font-semibold mb-1">UP NEXT:</p>
                      <p className="text-sm text-gray-700">{currentContent.next_program.title}</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>

      <ReportDialog
        isOpen={showReportDialog}
        onOpenChange={setShowReportDialog}
        content={reportContent}
      />
    </div>
  );
};

const ContentCard = ({ item, navigate, isInWatchlist, onToggleWatchlist, isExternal = false, onReport, onPlay }) => {
  const placeholderImage = 'https://via.placeholder.com/400x225/1f2937/9ca3af?text=No+Thumbnail';
  
  const handleCardClick = (e) => {
    e.preventDefault();
    e.stopPropagation();
    
    // Always use onPlay if provided, OR if it's a live_tv/channel type
    if (onPlay || item.type === 'live_tv' || item.type === 'channel') {
      if (onPlay) {
        onPlay(item);
      }
    } else if (!isExternal) {
      navigate(`/flixsync/watch/${item.id}`);
    }
  };
  
  return (
    <div 
      className="card group relative"
      data-testid={`content-card-${item.id}`}
    >
      <div 
        className="aspect-video bg-gradient-to-br from-blue-900/40 to-purple-900/40 rounded-lg mb-4 flex items-center justify-center cursor-pointer overflow-hidden relative"
        onClick={handleCardClick}
      >
        {item.thumbnail ? (
          <img src={item.thumbnail} alt={item.title} className="w-full h-full object-cover" />
        ) : (
          <Film className="w-12 h-12 text-blue-300" />
        )}
        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
          <Play className="w-16 h-16 text-white" />
        </div>
        {isExternal && (
          <div className="absolute top-2 left-2 px-2 py-1 bg-green-600 text-white text-xs font-semibold rounded">
            {item.source || 'Public Domain'}
          </div>
        )}
        {item.imdb_rating && (
          <div className="absolute bottom-2 left-2 px-2 py-1 bg-yellow-600 text-white text-xs font-semibold rounded flex items-center gap-1">
            <span>⭐</span>
            <span>{item.imdb_rating}</span>
          </div>
        )}
      </div>
      
      <div className="absolute top-2 right-2 flex gap-2">
        {!isExternal && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onToggleWatchlist();
            }}
            className="p-2 rounded-full bg-slate-900/80 hover:bg-slate-800 transition"
            data-testid={`watchlist-btn-${item.id}`}
          >
            {isInWatchlist ? (
              <Check className="w-5 h-5 text-green-400" />
            ) : (
              <Plus className="w-5 h-5 text-white" />
            )}
          </button>
        )}
        <button
          onClick={(e) => {
            e.stopPropagation();
            onReport && onReport(item);
          }}
          className="p-2 rounded-full bg-slate-900/80 hover:bg-red-900/80 transition"
          title="Report content"
        >
          <Flag className="w-5 h-5 text-gray-400 hover:text-red-400" />
        </button>
      </div>
      
      <h3 className="text-xl font-semibold text-white mb-2">{item.title}</h3>
      <p className="text-gray-400 text-sm mb-3 line-clamp-2">{item.description}</p>
      <div className="flex items-center justify-between text-xs text-gray-500">
        <span>{isExternal ? `${item.year || ''}` : `By ${item.creator_email}`}</span>
        <span>{item.views || 0} views</span>
      </div>
    </div>
  );
};

const ChannelCard = ({ channel, onPlay }) => {
  const handleClick = (e) => {
    // Prevent any default behavior and stop event propagation
    e.preventDefault();
    e.stopPropagation();
    
    // Make channel playable if onPlay is provided
    if (onPlay && channel) {
      const playableContent = {
        id: channel.id,
        title: channel.name,
        description: channel.description,
        video_url: channel.channel_url || channel.embed_url || channel.url,
        type: 'live_tv',
        genre: [channel.category],
        source: channel.source,
        thumbnail: channel.thumbnail
      };
      onPlay(playableContent);
    }
  };

  return (
    <div 
      className="card group relative cursor-pointer"
      onClick={handleClick}
      data-testid={`channel-card-${channel.id}`}
    >
      <div className="aspect-video bg-gradient-to-br from-purple-900/40 to-pink-900/40 rounded-lg mb-4 flex items-center justify-center overflow-hidden relative">
        {channel.thumbnail ? (
          <img src={channel.thumbnail} alt={channel.name} className="w-full h-full object-cover" />
        ) : (
          <Film className="w-12 h-12 text-purple-300" />
        )}
        <div className="absolute top-2 left-2 px-2 py-1 bg-red-600 text-white text-xs font-semibold rounded animate-pulse">
          LIVE
        </div>
        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
          <Play className="w-16 h-16 text-white" />
        </div>
      </div>
      
      <h3 className="text-xl font-semibold text-white mb-2">{channel.name}</h3>
      <p className="text-gray-400 text-sm mb-3 line-clamp-2">{channel.description}</p>
      <div className="flex items-center justify-between text-xs text-gray-500">
        <span className="capitalize">{channel.category}</span>
        <span className="text-green-400">• {channel.source}</span>
      </div>
    </div>
  );
};

const PlutoChannelCard = ({ channel, onPlay }) => {
  const playChannel = (e) => {
    // Prevent any default behavior and stop event propagation
    e.preventDefault();
    e.stopPropagation();
    
    try {
      console.log('PlutoChannelCard clicked, channel:', channel);
      
      // Convert Pluto TV channel to playable format
      const playableContent = {
        id: channel.id,
        title: channel.name,
        description: channel.description,
        video_url: channel.stream_url,
        slug: channel.slug, // For iframe embedding
        type: 'live_tv',
        genre: [channel.category],
        source: 'Pluto TV',
        current_program: channel.current_program,
        next_program: channel.next_program,
        thumbnail: channel.thumbnail
      };
      
      console.log('Calling onPlay with playableContent:', playableContent);
      onPlay(playableContent);
    } catch (error) {
      console.error('Error in playChannel:', error);
      alert('Error playing channel: ' + error.message);
    }
  };

  return (
    <div 
      className="card group relative cursor-pointer"
      onClick={playChannel}
      data-testid={`pluto-channel-card-${channel.id}`}
    >
      <div className="aspect-video bg-gradient-to-br from-blue-900/40 to-purple-900/40 rounded-lg mb-4 flex items-center justify-center overflow-hidden relative">
        {channel.thumbnail ? (
          <img src={channel.thumbnail} alt={channel.name} className="w-full h-full object-cover" />
        ) : (
          <Radio className="w-12 h-12 text-blue-300" />
        )}
        <div className="absolute top-2 left-2 px-2 py-1 bg-red-600 text-white text-xs font-semibold rounded animate-pulse">
          LIVE
        </div>
        {channel.category && (
          <div className="absolute top-2 right-2 px-2 py-1 bg-blue-600/80 text-white text-xs font-semibold rounded">
            {channel.category}
          </div>
        )}
        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
          <Play className="w-16 h-16 text-white" />
        </div>
      </div>
      
      <h3 className="text-xl font-semibold text-white mb-2">{channel.name}</h3>
      
      {/* Current Program Info */}
      {channel.current_program && (
        <div className="mb-2 p-2 bg-slate-800/50 rounded border border-slate-700">
          <p className="text-xs text-blue-400 font-semibold mb-1">NOW PLAYING:</p>
          <p className="text-sm text-white truncate">{channel.current_program.title}</p>
        </div>
      )}
      
      {/* Next Program Info */}
      {channel.next_program && (
        <div className="mb-2 p-2 bg-slate-800/30 rounded">
          <p className="text-xs text-gray-400 font-semibold mb-1">UP NEXT:</p>
          <p className="text-xs text-gray-300 truncate">{channel.next_program.title}</p>
        </div>
      )}
      
      {!channel.current_program && (
        <p className="text-gray-400 text-sm mb-3 line-clamp-2">{channel.description}</p>
      )}
      
      <div className="flex items-center justify-between text-xs text-gray-500">
        <span className="text-green-400 flex items-center gap-1">
          <span className="w-2 h-2 bg-green-400 rounded-full animate-pulse"></span>
          Live Stream
        </span>
        <span className="text-blue-400">Pluto TV</span>
      </div>
    </div>
  );
};

export default FlixSyncTV;