import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { toast } from 'sonner';
import Hls from 'hls.js';
import { 
  Play, Film, TrendingUp, Clock, Star, Plus, Search, 
  Bell, Upload, Settings, Menu, Home, Compass, Tv, 
  List, Video, Radio, Library, ArrowLeft, ArrowRight,
  Eye, ThumbsUp, Users, ChevronRight
} from 'lucide-react';

const FlixSyncTVEnhanced = () => {
  const { user, logout, api } = useAuth();
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const hlsRef = useRef(null);

  // State
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [heroContent, setHeroContent] = useState(null);
  const [trendingContent, setTrendingContent] = useState([]);
  const [continueWatching, setContinueWatching] = useState([]);
  const [creatorUploads, setCreatorUploads] = useState([]);
  const [liveNow, setLiveNow] = useState([]);
  const [plutoChannels, setPlutoChannels] = useState([]);
  const [organizedChannels, setOrganizedChannels] = useState({});
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [selectedLanguage, setSelectedLanguage] = useState('all');
  const [availableCategories, setAvailableCategories] = useState([]);
  const [categories, setCategories] = useState([]);
  const [selectedContent, setSelectedContent] = useState(null);
  const [showPlayer, setShowPlayer] = useState(false);

  useEffect(() => {
    loadAllContent();
  }, []);

  const loadAllContent = async () => {
    try {
      // Load hero content
      const heroRes = await api.get('/vod/content?limit=1&sort=trending');
      if (heroRes.data.length > 0) {
        setHeroContent(heroRes.data[0]);
      }

      // Load trending
      const trendingRes = await api.get('/vod/content?limit=20&sort=trending');
      setTrendingContent(trendingRes.data);

      // Load continue watching
      const continueRes = await api.get('/vod/continue-watching');
      setContinueWatching(continueRes.data);

      // Load creator uploads
      const creatorRes = await api.get('/vod/content?limit=20&sort=recent');
      setCreatorUploads(creatorRes.data);

      // Load IPTV channels - Use simpler endpoint to avoid large payload
      try {
        console.log('📡 Fetching IPTV non-sports channels...');
        const iptvRes = await api.get('/iptv/non-sports', {
          timeout: 30000 // 30 second timeout
        });
        console.log('📡 IPTV API response:', iptvRes.data);
        
        if (iptvRes.data.success && iptvRes.data.channels) {
          const channels = iptvRes.data.channels;
          console.log(`✅ Loaded ${channels.length} non-sports IPTV channels`);
          
          // Organize channels by category on the frontend (optimized)
          const organized = {};
          const maxChannelsPerCategory = 50; // Limit for performance
          
          channels.forEach(ch => {
            const category = ch.category || 'General';
            const language = ch.detected_language || ch.language || 'International';
            
            if (!organized[category]) {
              organized[category] = {};
            }
            if (!organized[category][language]) {
              organized[category][language] = [];
            }
            
            // Only add if under limit
            const categoryTotal = Object.values(organized[category]).flat().length;
            if (categoryTotal < maxChannelsPerCategory) {
              organized[category][language].push(ch);
            }
          });
          
          // Sort categories by channel count
          const sortedCategories = Object.entries(organized)
            .sort(([, a], [, b]) => {
              const countA = Object.values(a).flat().length;
              const countB = Object.values(b).flat().length;
              return countB - countA;
            })
            .reduce((acc, [key, value]) => ({ ...acc, [key]: value }), {});
          
          setOrganizedChannels(sortedCategories);
          setAvailableCategories(Object.keys(sortedCategories));
          setPlutoChannels(channels);
          setLiveNow(channels.slice(0, 10));
        } else {
          console.warn('⚠️ IPTV API returned no channels');
        }
      } catch (err) {
        console.error('❌ Failed to load IPTV channels:', err);
        if (err.message.includes('abort')) {
          toast.error('Request took too long. Please refresh the page.');
        } else {
          toast.error('Could not load live TV channels');
        }
      }

      // Categories
      setCategories([
        { id: 'movies', name: 'Movies', icon: Film },
        { id: 'series', name: 'Series', icon: Tv },
        { id: 'live', name: 'Live TV', icon: Radio },
        { id: 'shorts', name: 'Shorts', icon: Video },
        { id: 'sports', name: 'Sports', icon: TrendingUp }
      ]);

    } catch (err) {
      console.error('Failed to load content:', err);
    }
  };

  // Handle HLS video playback
  useEffect(() => {
    // Small delay to ensure video element is mounted
    const initVideo = async () => {
      if (!showPlayer || !selectedContent) return;
      
      // Wait a tick for video element to be available
      await new Promise(resolve => setTimeout(resolve, 100));
      
      if (!videoRef.current) {
        console.error('❌ Video element not found');
        return;
      }

      const videoElement = videoRef.current;
      const videoUrl = selectedContent.video_url || selectedContent.stream_url;

      console.log('🎬 Player opened with content:', selectedContent);
      console.log('🎬 Video URL:', videoUrl);

      // Cleanup previous HLS instance
      if (hlsRef.current) {
        console.log('🧹 Destroying previous HLS instance');
        hlsRef.current.destroy();
        hlsRef.current = null;
      }

      if (!videoUrl) {
        console.warn('⚠️ No video URL provided');
        toast.error('No stream URL available');
        return;
      }

      // Check if it's an HLS stream
      if (videoUrl.includes('.m3u8')) {
        console.log('🎥 HLS stream detected');
        if (Hls.isSupported()) {
          console.log('✅ HLS.js is supported');
          // Use hls.js for HLS playback
          const hls = new Hls({
            enableWorker: true,
            lowLatencyMode: true,
            debug: false,
            xhrSetup: function(xhr, url) {
              // Pluto TV specific headers
              xhr.withCredentials = false;
              xhr.setRequestHeader('Origin', window.location.origin);
              xhr.setRequestHeader('Referer', window.location.origin);
            },
            fetchSetup: function(context, initParams) {
              // Add headers for fetch requests (for manifest and segments)
              return new Request(context.url, {
                ...initParams,
                headers: {
                  ...initParams.headers,
                },
                mode: 'cors',
                credentials: 'omit'
              });
            }
          });
          
          console.log('📡 Loading HLS source:', videoUrl);
          hls.loadSource(videoUrl);
          hls.attachMedia(videoElement);
          
          hls.on(Hls.Events.MANIFEST_PARSED, () => {
            console.log('✅ HLS manifest parsed successfully!');
            console.log('🎵 Available quality levels:', hls.levels.length);
            toast.success('Stream loaded! Starting playback...');
            videoElement.play().catch(err => {
              console.error('❌ Autoplay failed:', err);
              toast.info('Click the play button to start the stream');
            });
          });
          
          hls.on(Hls.Events.FRAG_LOADED, (event, data) => {
            console.log('📦 Fragment loaded:', data.frag.sn);
          });

          hls.on(Hls.Events.ERROR, (event, data) => {
            console.error('❌ HLS error:', data);
            if (data.fatal) {
              console.error('💀 FATAL HLS ERROR:', data.type, data.details);
              switch (data.type) {
                case Hls.ErrorTypes.NETWORK_ERROR:
                  console.log('🔄 Attempting to recover from network error...');
                  // Try to reload the source
                  setTimeout(() => {
                    hls.startLoad();
                  }, 1000);
                  break;
                case Hls.ErrorTypes.MEDIA_ERROR:
                  console.log('🔄 Attempting to recover from media error...');
                  hls.recoverMediaError();
                  break;
                default:
                  console.error('💥 Unrecoverable error:', data);
                  toast.error('This stream is currently unavailable. Try another channel.');
                  hls.destroy();
                  break;
              }
            }
          });

          hlsRef.current = hls;
        } else if (videoElement.canPlayType('application/vnd.apple.mpegurl')) {
          // Native HLS support (Safari)
          console.log('🍎 Using native HLS support (Safari)');
          videoElement.src = videoUrl;
          videoElement.addEventListener('loadedmetadata', () => {
            videoElement.play().catch(err => {
              console.error('❌ Autoplay failed:', err);
              toast.info('Click the play button to start the stream');
            });
          });
        } else {
          console.error('❌ HLS not supported in this browser');
          toast.error('HLS streaming not supported in this browser. Please use Chrome, Firefox, or Safari.');
        }
      } else {
        // Regular video file
        console.log('📹 Regular video file detected');
        videoElement.src = videoUrl;
      }
    };

    initVideo();

    // Cleanup on unmount or when player closes
    return () => {
      if (hlsRef.current) {
        console.log('🧹 Cleanup: Destroying HLS instance');
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
    };
  }, [showPlayer, selectedContent]);

  const playContent = (content) => {
    console.log('🎬 Playing content:', content);
    console.log('🎬 Creator:', content.creator);
    console.log('🎬 Slug:', content.slug);
    console.log('🎬 ID:', content.id);
    setSelectedContent(content);
    setShowPlayer(true);
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-gray-900 via-black to-gray-900">
      {/* TOP HEADER */}
      <header className="fixed top-0 left-0 right-0 z-50 bg-black/90 backdrop-blur-md border-b border-gray-800">
        <div className="flex items-center justify-between px-6 py-3">
          {/* Left */}
          <div className="flex items-center gap-6">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setSidebarOpen(!sidebarOpen)}
            >
              <Menu className="w-5 h-5" />
            </Button>
            
            <div className="flex items-center gap-2">
              <Film className="w-8 h-8 text-blue-500" />
              <span className="text-2xl font-bold text-white">FlixSync TV</span>
            </div>

            {/* Search Bar */}
            <div className="relative w-96">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                placeholder="Search titles, creators, genres..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2 bg-gray-800 text-white rounded-full border border-gray-700 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Right */}
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              size="sm"
              onClick={() => navigate('/flixsync/sportsstream')}
              className="text-blue-400 hover:text-blue-300"
            >
              <Tv className="w-5 h-5 mr-2" />
              SportsStream
            </Button>
            <Button variant="ghost" size="sm">
              <Upload className="w-5 h-5 mr-2" />
              Upload
            </Button>
            <Button variant="ghost" size="sm">
              <Bell className="w-5 h-5" />
            </Button>
            <Button variant="ghost" size="sm">
              <Settings className="w-5 h-5" />
            </Button>
            <div className="w-8 h-8 bg-gradient-to-br from-blue-500 to-purple-500 rounded-full flex items-center justify-center text-white font-semibold">
              {user?.email?.[0]?.toUpperCase() || 'U'}
            </div>
          </div>
        </div>
      </header>

      <div className="flex pt-16">
        {/* SIDEBAR NAVIGATION */}
        <aside className={`fixed left-0 top-16 bottom-0 bg-black/95 border-r border-gray-800 transition-all duration-300 ${sidebarOpen ? 'w-64' : 'w-0 overflow-hidden'} z-40`}>
          <nav className="p-4 space-y-2">
            <NavItem icon={Home} label="Home" active />
            <NavItem icon={Compass} label="Explore" />
            <NavItem icon={Users} label="Subscriptions" />
            <NavItem icon={List} label="My List" />
            <div className="border-t border-gray-800 my-4"></div>
            <NavItem icon={Film} label="Movies" />
            <NavItem icon={Tv} label="Series" />
            <NavItem icon={Video} label="Short Clips" />
            <NavItem icon={Radio} label="Live" />
            <div className="border-t border-gray-800 my-4"></div>
            <NavItem icon={Library} label="My Library" />
          </nav>
        </aside>

        {/* MAIN CONTENT */}
        <main className={`flex-1 transition-all duration-300 ${sidebarOpen ? 'ml-64' : 'ml-0'}`}>
          {/* HERO BANNER */}
          {heroContent && (
            <section className="relative h-[70vh] overflow-hidden">
              {/* Background */}
              <div 
                className="absolute inset-0 bg-cover bg-center"
                style={{
                  backgroundImage: `url(${heroContent.thumbnail || 'https://via.placeholder.com/1920x1080'})`,
                  filter: 'brightness(0.5)'
                }}
              />
              
              {/* Gradient Overlay */}
              <div className="absolute inset-0 bg-gradient-to-r from-black via-black/50 to-transparent" />
              <div className="absolute inset-0 bg-gradient-to-t from-black via-transparent to-transparent" />

              {/* Content */}
              <div className="relative h-full flex items-center px-12">
                <div className="max-w-2xl space-y-6">
                  {/* Tags */}
                  <div className="flex gap-2">
                    <Badge className="bg-red-600">Trending #1</Badge>
                    {heroContent.genre?.map(g => (
                      <Badge key={g} variant="outline">{g}</Badge>
                    ))}
                  </div>

                  {/* Title */}
                  <h1 className="text-6xl font-bold text-white drop-shadow-2xl">
                    {heroContent.title}
                  </h1>

                  {/* Meta */}
                  <div className="flex items-center gap-4 text-gray-300">
                    <span className="flex items-center gap-2">
                      <Eye className="w-4 h-4" />
                      {heroContent.views?.toLocaleString() || '0'} views
                    </span>
                    <span className="flex items-center gap-2">
                      <ThumbsUp className="w-4 h-4" />
                      {heroContent.likes?.toLocaleString() || '0'} likes
                    </span>
                    <span className="flex items-center gap-2">
                      <Clock className="w-4 h-4" />
                      {heroContent.duration || '2h 15m'}
                    </span>
                  </div>

                  {/* Description */}
                  <p className="text-lg text-gray-300 line-clamp-3">
                    {heroContent.description || 'An epic adventure awaits...'}
                  </p>

                  {/* Buttons */}
                  <div className="flex gap-4">
                    <Button
                      size="lg"
                      className="bg-white text-black hover:bg-gray-200"
                      onClick={() => playContent(heroContent)}
                    >
                      <Play className="w-5 h-5 mr-2 fill-current" />
                      Play
                    </Button>
                    <Button
                      size="lg"
                      variant="outline"
                      className="border-white text-white hover:bg-white/20"
                    >
                      <Plus className="w-5 h-5 mr-2" />
                      More Info
                    </Button>
                    <Button
                      size="lg"
                      variant="outline"
                      className="border-white text-white hover:bg-white/20"
                    >
                      <Star className="w-5 h-5 mr-2" />
                      Add to List
                    </Button>
                  </div>
                </div>
              </div>
            </section>
          )}

          {/* CONTENT SECTIONS */}
          <div className="px-8 py-12 space-y-12">
            {/* Continue Watching */}
            {continueWatching.length > 0 && (
              <ContentRow
                title="Continue Watching"
                items={continueWatching}
                onPlay={playContent}
                showProgress
              />
            )}

            {/* Trending Now */}
            <ContentRow
              title="Trending Now"
              icon={TrendingUp}
              items={trendingContent}
              onPlay={playContent}
            />

            {/* Creator Uploads */}
            <ContentRow
              title="Uploads From Creators You Follow"
              icon={Users}
              items={creatorUploads}
              onPlay={playContent}
            />

            {/* SportsStream Section */}
            <section className="mb-12">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-2xl font-bold text-white flex items-center gap-2">
                  <Tv className="w-6 h-6 text-blue-400" />
                  SportsStream
                </h2>
                <Button 
                  onClick={() => navigate('/flixsync/sportsstream')}
                  className="bg-blue-600 hover:bg-blue-700"
                >
                  View All Sports
                  <ChevronRight className="w-4 h-4 ml-1" />
                </Button>
              </div>
              <div 
                onClick={() => navigate('/flixsync/sportsstream')}
                className="relative h-48 bg-gradient-to-r from-blue-900 to-purple-900 rounded-xl overflow-hidden cursor-pointer hover:scale-[1.02] transition-transform"
              >
                <div className="absolute inset-0 flex items-center justify-center">
                  <div className="text-center">
                    <Tv className="w-20 h-20 text-blue-400 mx-auto mb-4" />
                    <h3 className="text-3xl font-bold text-white mb-2">Watch Live Sports</h3>
                    <p className="text-gray-300">NFL, NBA, Soccer & More - 100% Legal Streams</p>
                  </div>
                </div>
              </div>
            </section>

            {/* Live TV Channels - Organized by Category & Language */}
            {organizedChannels && Object.keys(organizedChannels).length > 0 && (
              <div className="space-y-12">
                <h2 className="text-3xl font-bold text-white flex items-center gap-2">
                  <Radio className="w-8 h-8 text-blue-500" />
                  Live TV Channels
                  <Badge className="bg-blue-600">{plutoChannels.length} Channels</Badge>
                  <Badge className="bg-green-600">{Object.keys(organizedChannels).length} Categories</Badge>
                </h2>

                {/* Show top categories (News, Entertainment, Movies, etc.) */}
                {Object.entries(organizedChannels).slice(0, 8).map(([category, languages]) => {
                  if (!languages || typeof languages !== 'object') return null;
                  
                  const totalInCategory = Object.values(languages).reduce((sum, chs) => sum + (chs?.length || 0), 0);
                  
                  return (
                    <div key={category} className="space-y-6">
                      <div className="border-t border-gray-800 pt-8">
                        <h3 className="text-2xl font-bold text-white mb-6 flex items-center gap-3">
                          <span className="text-blue-400">{category}</span>
                          <Badge className="bg-gray-700">{totalInCategory} channels</Badge>
                          <Badge variant="outline">{Object.keys(languages).length} languages</Badge>
                        </h3>

                        {/* Show languages within category */}
                        {Object.entries(languages).slice(0, 3).map(([language, channels]) => {
                          if (!channels || !Array.isArray(channels) || channels.length === 0) return null;
                          
                          return (
                            <div key={`${category}-${language}`} className="mb-8">
                              <ContentRow
                                title={`${category} - ${language}`}
                                icon={Radio}
                                items={channels.slice(0, 10).map(ch => ({
                                  id: ch.id,
                                  title: ch.name,
                                  thumbnail: ch.thumbnail,
                                  creator: `${language} • IPTV`,
                                  description: ch.description || `${category} channel`,
                                  stream_url: ch.stream_url,
                                  video_url: ch.stream_url,
                                  duration: 'LIVE',
                                  views: language
                                }))}
                                onPlay={playContent}
                              />
                            </div>
                          );
                        })}

                        {/* Show "more languages" indicator */}
                        {Object.keys(languages).length > 3 && (
                          <div className="text-center mt-4">
                            <Badge className="bg-gray-800">
                              + {Object.keys(languages).length - 3} more languages in {category}
                            </Badge>
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}

                {/* Show "more categories" indicator */}
                {Object.keys(organizedChannels).length > 8 && (
                  <div className="text-center py-8 border-t border-gray-800">
                    <Badge className="bg-blue-800 text-lg py-2 px-4">
                      + {Object.keys(organizedChannels).length - 8} more categories available
                    </Badge>
                  </div>
                )}
              </div>
            )}

            {/* Categories */}
            <section>
              <h2 className="text-2xl font-bold text-white mb-6 flex items-center gap-2">
                <Compass className="w-6 h-6" />
                Browse Categories
              </h2>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                {categories.map(cat => (
                  <div
                    key={cat.id}
                    onClick={() => {
                      if (cat.id === 'sports') {
                        navigate('/flixsync/sportsstream');
                      }
                    }}
                    className="aspect-video bg-gradient-to-br from-blue-600 to-purple-600 rounded-lg flex flex-col items-center justify-center cursor-pointer hover:scale-105 transition-transform"
                  >
                    <cat.icon className="w-12 h-12 text-white mb-2" />
                    <span className="text-white font-semibold text-lg">{cat.name}</span>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </main>
      </div>

      {/* PLAYER DIALOG */}
      <Dialog open={showPlayer} onOpenChange={setShowPlayer}>
        <DialogContent className="max-w-6xl max-h-[90vh] bg-gray-900 text-white border-gray-800">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-3">
              <Button variant="ghost" size="sm" onClick={() => setShowPlayer(false)}>
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back
              </Button>
              <span className="text-white">{selectedContent?.title}</span>
            </DialogTitle>
          </DialogHeader>
          
          {selectedContent && (
            <div className="space-y-4">
              <div className="aspect-video bg-black rounded-lg overflow-hidden">
                {selectedContent.video_url || selectedContent.stream_url ? (
                  selectedContent.video_url?.includes('.m3u8') || selectedContent.stream_url?.includes('.m3u8') ? (
                    // HLS.js player for HLS streams (IPTV channels)
                    <video
                      key={selectedContent.id}
                      ref={videoRef}
                      className="w-full h-full bg-black"
                      controls
                      playsInline
                    />
                  ) : (
                    // Regular video player
                    <video
                      key={selectedContent.id}
                      src={selectedContent.video_url || selectedContent.stream_url}
                      className="w-full h-full bg-black"
                      controls
                      playsInline
                    />
                  )
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-white">
                    <Play className="w-20 h-20 opacity-50" />
                  </div>
                )}
              </div>

              <div className="grid grid-cols-3 gap-4">
                <div className="col-span-2">
                  <h3 className="text-xl font-semibold mb-2 text-white">{selectedContent.title}</h3>
                  <p className="text-gray-300">{selectedContent.description}</p>
                  {selectedContent.views && (
                    <p className="text-sm text-blue-400 mt-2">Now: {selectedContent.views}</p>
                  )}
                </div>
                <div>
                  <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                    <p className="text-sm text-gray-400 mb-1">Channel</p>
                    <p className="font-semibold text-white">{selectedContent.creator || selectedContent.source || 'FlixSync Studios'}</p>
                    {selectedContent.duration === 'LIVE' && (
                      <div className="mt-2">
                        <span className="px-2 py-1 bg-red-600 text-white text-xs font-bold rounded">● LIVE</span>
                      </div>
                    )}
                    {selectedContent.category && (
                      <p className="text-xs text-gray-400 mt-1">{selectedContent.category}</p>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
};

// Helper Components
const NavItem = ({ icon: Icon, label, active = false }) => (
  <button
    className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg transition-colors ${
      active ? 'bg-blue-600 text-white' : 'text-gray-400 hover:bg-gray-800 hover:text-white'
    }`}
  >
    <Icon className="w-5 h-5" />
    <span className="font-medium">{label}</span>
  </button>
);

const ContentRow = ({ title, icon: Icon, items, onPlay, showProgress = false }) => {
  const scrollRef = useState(null);

  return (
    <section>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-white flex items-center gap-2">
          {Icon && <Icon className="w-6 h-6" />}
          {title}
        </h2>
        <Button variant="ghost" size="sm" className="text-blue-400">
          View All
          <ChevronRight className="w-4 h-4 ml-1" />
        </Button>
      </div>

      <div className="relative">
        <div className="flex gap-4 overflow-x-auto pb-4 scrollbar-hide">
          {items.map((item, idx) => (
            <ContentCard
              key={item.id || idx}
              item={item}
              onPlay={onPlay}
              showProgress={showProgress}
            />
          ))}
        </div>
      </div>
    </section>
  );
};

const ContentCard = ({ item, onPlay, showProgress = false }) => {
  return (
    <div
      className="flex-shrink-0 w-72 group cursor-pointer"
      onClick={() => onPlay(item)}
    >
      <div className="relative aspect-video bg-gray-800 rounded-lg overflow-hidden mb-3">
        <img
          src={item.thumbnail || 'https://via.placeholder.com/400x225'}
          alt={item.title}
          className="w-full h-full object-cover group-hover:scale-110 transition-transform duration-300"
        />
        
        {/* Overlay */}
        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
          <Play className="w-16 h-16 text-white" />
        </div>

        {/* Duration Badge */}
        {item.duration && (
          <div className="absolute bottom-2 right-2 px-2 py-1 bg-black/80 text-white text-xs rounded">
            {item.duration}
          </div>
        )}

        {/* Progress Bar */}
        {showProgress && item.progress && (
          <div className="absolute bottom-0 left-0 right-0 h-1 bg-gray-700">
            <div
              className="h-full bg-red-600"
              style={{ width: `${item.progress}%` }}
            />
          </div>
        )}
      </div>

      {/* Info */}
      <div>
        <h3 className="text-white font-semibold line-clamp-2 mb-1">{item.title}</h3>
        <p className="text-gray-400 text-sm">{item.creator || 'FlixSync'}</p>
        <div className="flex items-center gap-3 text-xs text-gray-500 mt-1">
          {item.views && <span>{item.views.toLocaleString()} views</span>}
          {item.uploadDate && <span>{item.uploadDate}</span>}
        </div>
      </div>
    </div>
  );
};

export default FlixSyncTVEnhanced;
