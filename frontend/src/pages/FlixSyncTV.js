import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { toast } from 'sonner';
import Hls from 'hls.js';
import { 
  Play, Film, TrendingUp, Clock, Star, Plus, Search, 
  Bell, Settings, Menu, Home, Compass, Tv, 
  List, Video, Radio, Library, ArrowLeft, ArrowRight,
  Eye, ThumbsUp, Users, ChevronRight, Calendar, Theater
} from 'lucide-react';

const FlixSyncTVEnhanced = () => {
  const { user, logout, api } = useAuth();
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const hlsRef = useRef(null);

  // State
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [activeSection, setActiveSection] = useState('home');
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

      // Load Premium US Channels (curated - CBS, NBC, ABC, Fox, ESPN, etc.)
      try {
        console.log('📡 Fetching Premium US Channels...');
        const premiumRes = await api.get('/premium-channels/by-category', {
          timeout: 30000
        });
        console.log('📡 Premium Channels API response:', premiumRes.data);
        
        if (premiumRes.data.success && premiumRes.data.channels_by_category) {
          const categorized = premiumRes.data.channels_by_category;
          const allChannels = Object.values(categorized).flat();
          
          console.log(`✅ Loaded ${premiumRes.data.total_channels} Premium US Channels`);
          console.log(`📺 Categories: ${Object.keys(categorized).join(', ')}`);
          
          setOrganizedChannels(categorized);
          setAvailableCategories(Object.keys(categorized));
          setPlutoChannels(allChannels);
          setLiveNow(allChannels.slice(0, 10));
        } else {
          console.warn('⚠️ Premium Channels API returned no channels');
        }
      } catch (err) {
        console.error('❌ Failed to load Premium Channels:', err);
        toast.error('Could not load premium channels');
      }

      // Categories
      setCategories([
        { id: 'movies', name: 'Movies', icon: Film },
        { id: 'series', name: 'Series', icon: Tv },
        { id: 'live', name: 'Live TV', icon: Radio },
        { id: 'clips', name: 'Micro Series', icon: Video },
        { id: 'explore', name: 'Explore All', icon: TrendingUp }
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
      
      const videoUrl = selectedContent.video_url || selectedContent.stream_url;
      
      // Only initialize HLS for .m3u8 streams
      if (!videoUrl || !videoUrl.includes('.m3u8')) {
        console.log('⏭️ Not an HLS stream, skipping HLS initialization');
        return;
      }
      
      // Wait for video element to be mounted (with retries)
      let retries = 0;
      while (!videoRef.current && retries < 20) {
        await new Promise(resolve => setTimeout(resolve, 100));
        retries++;
      }
      
      if (!videoRef.current) {
        console.error('❌ Video element not found after retries');
        return;
      }

      const videoElement = videoRef.current;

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
          // Use hls.js for HLS playback with enhanced codec handling
          const hls = new Hls({
            enableWorker: true,
            lowLatencyMode: false,
            debug: false,
            // Enhanced buffer and codec handling
            maxBufferLength: 30,
            maxMaxBufferLength: 60,
            maxBufferSize: 60 * 1000 * 1000, // 60 MB
            maxBufferHole: 0.5,
            // Prefer AAC audio codec for better compatibility
            audioPreference: {
              characteristics: [],
              channels: 2
            },
            // Prefer H.264 video codec for better compatibility  
            capLevelToPlayerSize: true,
            startLevel: -1, // Auto quality selection
            // Error recovery settings
            fragLoadingTimeOut: 20000,
            fragLoadingMaxRetry: 6,
            levelLoadingTimeOut: 10000,
            manifestLoadingTimeOut: 10000,
            xhrSetup: function(xhr, url) {
              // Set CORS mode
              xhr.withCredentials = false;
            },
            fetchSetup: function(context, initParams) {
              // CORS requests without unsafe headers
              return new Request(context.url, {
                ...initParams,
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
              
              // Check for codec/compatibility errors - handle various codec error types
              const codecErrors = [
                'bufferAddCodecError',
                'bufferIncompatibleCodecsError', 
                'manifestIncompatibleCodecsError',
                'audioTrackLoadError'
              ];
              
              if (codecErrors.some(err => data.details?.includes(err) || data.details === err)) {
                console.error('🎬 Codec not supported in this browser:', data.details);
                toast.error('This channel uses an unsupported audio/video format. Please try another channel.');
                hls.destroy();
                setShowPlayer(false);
                return;
              }
              
              switch (data.type) {
                case Hls.ErrorTypes.NETWORK_ERROR:
                  console.log('🔄 Attempting to recover from network error...');
                  toast.info('Network issue detected, retrying...');
                  setTimeout(() => {
                    hls.startLoad();
                  }, 1000);
                  break;
                case Hls.ErrorTypes.MEDIA_ERROR:
                  console.log('🔄 Attempting to recover from media error...');
                  // Try swapping audio codec if available
                  if (data.details === 'bufferAddCodecError') {
                    console.log('🎵 Trying alternative audio track...');
                    if (hls.audioTracks && hls.audioTracks.length > 1) {
                      hls.audioTrack = (hls.audioTrack + 1) % hls.audioTracks.length;
                    }
                  }
                  hls.recoverMediaError();
                  break;
                default:
                  console.error('💥 Unrecoverable error:', data);
                  toast.error('This stream is currently unavailable. Please try another channel.');
                  hls.destroy();
                  setShowPlayer(false);
                  break;
              }
            } else {
              // Non-fatal errors - try to recover silently
              if (data.type === Hls.ErrorTypes.MEDIA_ERROR) {
                hls.recoverMediaError();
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
            <NavItem 
              icon={Home} 
              label="Home" 
              active={activeSection === 'home'}
              onClick={() => setActiveSection('home')}
            />
            <NavItem 
              icon={Compass} 
              label="Explore" 
              active={activeSection === 'explore'}
              onClick={() => setActiveSection('explore')}
            />
            <button 
              onClick={() => navigate('/flixsync/coming-soon')}
              className="w-full flex items-center gap-3 px-4 py-3 rounded-lg hover:bg-purple-600/20 text-purple-400 border border-purple-500/30"
            >
              <Calendar className="w-5 h-5" />
              <span className="font-medium">Coming Soon</span>
            </button>
            <button 
              onClick={() => navigate('/cineverse')}
              className="w-full flex items-center gap-3 px-4 py-3 rounded-lg hover:bg-cyan-600/20 text-cyan-400 border border-cyan-500/30"
              data-testid="nav-cineverse-btn"
            >
              <Theater className="w-5 h-5" />
              <span className="font-medium">CineVerse</span>
            </button>
            <NavItem 
              icon={Users} 
              label="Subscriptions" 
              active={activeSection === 'subscriptions'}
              onClick={() => setActiveSection('subscriptions')}
            />
            <NavItem 
              icon={List} 
              label="My List" 
              active={activeSection === 'mylist'}
              onClick={() => setActiveSection('mylist')}
            />
            <div className="border-t border-gray-800 my-4"></div>
            <NavItem 
              icon={Film} 
              label="Movies" 
              active={activeSection === 'movies'}
              onClick={() => setActiveSection('movies')}
            />
            <NavItem 
              icon={Tv} 
              label="Series" 
              active={activeSection === 'series'}
              onClick={() => setActiveSection('series')}
            />
            <NavItem 
              icon={Video} 
              label="Micro Series" 
              active={activeSection === 'clips'}
              onClick={() => setActiveSection('clips')}
            />
            <NavItem 
              icon={Radio} 
              label="Live" 
              active={activeSection === 'live'}
              onClick={() => setActiveSection('live')}
            />
            <div className="border-t border-gray-800 my-4"></div>
            <NavItem 
              icon={Library} 
              label="My Library" 
              active={activeSection === 'library'}
              onClick={() => setActiveSection('library')}
            />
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
            {/* HOME SECTION */}
            {activeSection === 'home' && (
              <>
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
              </>
            )}

            {/* MOVIES SECTION */}
            {activeSection === 'movies' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2">Movies</h2>
                  <p className="text-gray-400">Browse all movies</p>
                </div>
                <ContentRow
                  title="Popular Movies"
                  icon={Film}
                  items={trendingContent.filter(c => c.type === 'movie' || c.category === 'Movies')}
                  onPlay={playContent}
                />
              </>
            )}

            {/* SERIES SECTION */}
            {activeSection === 'series' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2">TV Series</h2>
                  <p className="text-gray-400">Browse all series</p>
                </div>
                <ContentRow
                  title="Popular Series"
                  icon={Tv}
                  items={trendingContent.filter(c => c.type === 'series' || c.category === 'Series')}
                  onPlay={playContent}
                />
              </>
            )}

            {/* LIVE SECTION */}
            {activeSection === 'live' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2 flex items-center gap-2">
                    <Radio className="w-8 h-8 text-red-500" />
                    Live TV Channels
                  </h2>
                  <p className="text-gray-400">{plutoChannels.length} channels available</p>
                </div>
              </>
            )}

            {/* MY LIST SECTION */}
            {activeSection === 'mylist' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2">My List</h2>
                  <p className="text-gray-400">Content you've saved</p>
                </div>
                <div className="text-center py-12">
                  <List className="w-16 h-16 text-gray-600 mx-auto mb-4" />
                  <p className="text-gray-500">Your list is empty. Add content to watch later!</p>
                </div>
              </>
            )}

            {/* EXPLORE SECTION */}
            {activeSection === 'explore' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2">Explore</h2>
                  <p className="text-gray-400">Discover new content</p>
                </div>
                <ContentRow
                  title="All Content"
                  icon={Compass}
                  items={[...trendingContent, ...creatorUploads]}
                  onPlay={playContent}
                />
              </>
            )}

            {/* SUBSCRIPTIONS SECTION */}
            {activeSection === 'subscriptions' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2">Subscriptions</h2>
                  <p className="text-gray-400">Content from channels you follow</p>
                </div>
                <ContentRow
                  title="Latest from Subscriptions"
                  icon={Users}
                  items={creatorUploads}
                  onPlay={playContent}
                />
              </>
            )}

            {/* MICRO SERIES SECTION */}
            {activeSection === 'clips' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2">Micro Series</h2>
                  <p className="text-gray-400">Quick binge-worthy episodic content</p>
                </div>
                <ContentRow
                  title="Popular Micro Series"
                  icon={Video}
                  items={trendingContent.filter(c => c.type === 'short' || c.category === 'Shorts')}
                  onPlay={playContent}
                />
                <div className="text-center py-8">
                  <Video className="w-12 h-12 text-gray-600 mx-auto mb-3" />
                  <p className="text-gray-500">More micro series coming soon!</p>
                </div>
              </>
            )}

            {/* LIBRARY SECTION */}
            {activeSection === 'library' && (
              <>
                <div className="mb-8">
                  <h2 className="text-3xl font-bold mb-2">My Library</h2>
                  <p className="text-gray-400">Your downloads and saved content</p>
                </div>
                <div className="text-center py-12">
                  <Library className="w-16 h-16 text-gray-600 mx-auto mb-4" />
                  <p className="text-gray-500">Your library is empty</p>
                </div>
              </>
            )}

            {/* Premium US TV Channels - Show on Home and Live sections */}
            {(activeSection === 'home' || activeSection === 'live') && plutoChannels.length > 0 && (
              <div className="space-y-8">
                {activeSection === 'home' && (
                  <div className="flex items-center justify-between">
                    <h2 className="text-3xl font-bold text-white flex items-center gap-2">
                      <Radio className="w-8 h-8 text-blue-500" />
                      Premium US TV Channels
                      <Badge className="bg-blue-600">{plutoChannels.length} Channels</Badge>
                    </h2>
                  </div>
                )}

                {/* Show channels by category — cap each row at 25 for DOM/perf */}
                {Object.entries(organizedChannels).map(([category, channels]) => {
                  const visible = (channels || []).slice(0, 25);
                  const overflow = (channels || []).length - visible.length;
                  return (
                    <div key={category} className="mb-8">
                      <ContentRow
                        title={overflow > 0 ? `${category} Channels (showing 25 of ${channels.length})` : `${category} Channels`}
                        icon={Radio}
                        items={visible.map(ch => ({
                          id: ch.id,
                          title: ch.name,
                          thumbnail: ch.thumbnail,
                          creator: category,
                          description: ch.description || `${category} Channel`,
                          stream_url: ch.stream_url,
                          video_url: ch.stream_url,
                          duration: 'LIVE',
                          views: ch.category || category
                        }))}
                        onPlay={playContent}
                      />
                    </div>
                  );
                })}

                <div className="text-center bg-slate-800/50 rounded-lg p-6">
                  <p className="text-gray-300 mb-2">
                    <strong className="text-white">{plutoChannels.length} Premium Channels</strong> including CBS, NBC, ABC, Fox, ESPN, CNN, HGTV, Discovery & more
                  </p>
                  <p className="text-sm text-gray-400">
                    All channels are free, legal, and from IPTV-org community repository
                  </p>
                </div>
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
                      setActiveSection(cat.id);
                      window.scrollTo({ top: 0, behavior: 'smooth' });
                    }}
                    className={`aspect-video bg-gradient-to-br from-blue-600 to-purple-600 rounded-lg flex flex-col items-center justify-center cursor-pointer hover:scale-105 transition-transform ${
                      activeSection === cat.id ? 'ring-4 ring-white' : ''
                    }`}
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

      {/* FULLSCREEN PLAYER */}
      {showPlayer && (
        <div className="fixed inset-0 z-[100] bg-black flex flex-col">
          {/* Top Bar */}
          <div className="absolute top-0 left-0 right-0 z-10 bg-gradient-to-b from-black/80 to-transparent p-4 flex items-center gap-4">
            <Button 
              variant="ghost" 
              size="sm" 
              onClick={() => setShowPlayer(false)}
              className="text-white hover:bg-white/10"
            >
              <ArrowLeft className="w-5 h-5 mr-2" />
              Back
            </Button>
            <h2 className="text-white text-xl font-semibold">{selectedContent?.title}</h2>
          </div>

          {selectedContent && (
            <div className="flex-1 flex items-center justify-center">
              <div className="w-full h-full bg-black">
                {selectedContent.video_url || selectedContent.stream_url ? (
                  selectedContent.video_url?.includes('.m3u8') || selectedContent.stream_url?.includes('.m3u8') ? (
                    // HLS.js player for HLS streams (IPTV channels)
                    <video
                      key={selectedContent.id}
                      ref={videoRef}
                      className="w-full h-full object-contain"
                      controls
                      autoPlay
                      playsInline
                    />
                  ) : (
                    // Regular video player
                    <video
                      key={selectedContent.id}
                      src={selectedContent.video_url || selectedContent.stream_url}
                      className="w-full h-full object-contain"
                      controls
                      autoPlay
                      playsInline
                    />
                  )
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-white">
                    <Play className="w-20 h-20 opacity-50" />
                  </div>
                )}
              </div>

              {/* Bottom Info Bar (overlay) */}
              <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/90 to-transparent p-6">
                <div className="flex items-end justify-between gap-4">
                  <div className="flex-1">
                    <h3 className="text-2xl font-bold text-white mb-2">{selectedContent.title}</h3>
                    <p className="text-gray-300 text-sm line-clamp-2">{selectedContent.description}</p>
                    <div className="flex items-center gap-4 mt-2 text-sm">
                      <span className="text-gray-400">{selectedContent.creator || selectedContent.source || 'FlixSync'}</span>
                      {selectedContent.duration === 'LIVE' && (
                        <span className="px-2 py-0.5 bg-red-600 text-white text-xs font-bold rounded">● LIVE</span>
                      )}
                      {selectedContent.category && (
                        <span className="text-gray-400">{selectedContent.category}</span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

// Helper Components
const NavItem = ({ icon: Icon, label, active = false, onClick }) => (
  <button
    onClick={onClick}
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
