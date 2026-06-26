import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Film, Sparkles, Play, MessageCircle, Upload, PenTool, ArrowLeft, X, BookOpen, ChevronRight, Theater } from 'lucide-react';

const LandingPage = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [showChat, setShowChat] = useState(false);
  const [continueReading, setContinueReading] = useState([]);

  // Fetch device's recent reads (anonymous, via pv_did cookie)
  useEffect(() => {
    const API = process.env.REACT_APP_BACKEND_URL;
    axios.get(`${API}/api/panelverse-library/recent?limit=4`, { withCredentials: true })
      .then((r) => setContinueReading(r.data.items || []))
      .catch(() => {});
  }, []);

  // Featured content samples
  const featuredContent = [
    { title: 'Anime Action', video: 'https://www.youtube.com/embed/QhBnZ6NPOY0?autoplay=1&mute=1&loop=1&playlist=QhBnZ6NPOY0', type: 'anime' },
    { title: 'Live Action Thriller', video: 'https://www.youtube.com/embed/pU8-7BX9uxs?autoplay=1&mute=1&loop=1&playlist=pU8-7BX9uxs', type: 'live-action' },
    { title: 'VFX Inspiration', video: 'https://www.youtube.com/embed/eN1trwnxBhU?autoplay=1&mute=1&loop=1&playlist=eN1trwnxBhU', type: 'vfx' },
  ];

  // Show homepage for both logged-in and logged-out users

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 text-white">
      {/* Hero Section */}
      <div className="relative overflow-hidden">
        {/* Background elements - static */}
        <div className="absolute inset-0 overflow-hidden pointer-events-none">
          <div className="absolute top-20 left-10 w-72 h-72 bg-purple-600/10 rounded-full blur-3xl"></div>
          <div className="absolute bottom-20 right-10 w-96 h-96 bg-blue-600/10 rounded-full blur-3xl"></div>
        </div>

        {/* Navigation */}
        <nav className="relative z-10 px-6 py-6 flex justify-between items-center">
          <div className="flex items-center gap-3">
            <Film className="w-8 h-8 text-purple-400" />
            <span className="text-2xl font-bold gradient-text">FlixSync</span>
          </div>
          {user ? (
            <div className="flex items-center gap-4">
              {(user.role === 'creator' || user.role === 'admin') && (
                <Button 
                  onClick={() => navigate('/creator')} 
                  variant="outline" 
                  className="rounded-full"
                  data-testid="nav-creator-btn"
                >
                  Creator One Cinema
                </Button>
              )}
              <Button 
                onClick={() => navigate('/flixsync')} 
                variant="outline" 
                className="rounded-full"
                data-testid="nav-flixsync-btn"
              >
                FlixSyncTV
              </Button>
              <Button 
                onClick={() => navigate('/account')} 
                variant="outline" 
                className="rounded-full"
                data-testid="nav-account-btn"
              >
                Account
              </Button>
            </div>
          ) : (
            <Button onClick={() => navigate('/login', { state: { role: 'viewer', redirectTo: '/flixsync' } })} variant="outline" className="rounded-full" data-testid="nav-signin-btn">
              Sign In
            </Button>
          )}
        </nav>

        {/* Hero Content */}
        <div className="relative z-10 max-w-6xl mx-auto px-6 py-20 text-center">
          <h1 className="text-5xl sm:text-6xl lg:text-7xl font-bold mb-6 leading-tight">
            Create & Stream
            <span className="block gradient-text">AI-Powered Content</span>
          </h1>
          <p className="text-lg sm:text-xl text-gray-300 mb-10 max-w-2xl mx-auto">
            Build cinematic stories with cutting-edge AI tools in Creator One Cinema Studios, then publish to FlixSyncTV for the world to enjoy.
          </p>
          
          <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
            {user ? (
              <>
                <Button 
                  onClick={() => navigate('/profiles')} 
                  size="lg" 
                  className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
                  data-testid="choose-profile-btn"
                >
                  <Play className="w-5 h-5 mr-2" />
                  {(user.role === 'creator' || user.role === 'admin') ? 'Enter Cinema Studios' : 'Choose Profile & Watch'}
                </Button>
              </>
            ) : (
              <>
                <Button 
                  onClick={() => navigate('/login', { state: { role: 'creator', redirectTo: '/creator' } })} 
                  size="lg" 
                  className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
                  data-testid="become-creator-btn"
                >
                  <Upload className="w-5 h-5 mr-2" />
                  Creator One Cinema Studios
                </Button>
                <Button 
                  onClick={() => navigate('/login', { state: { role: 'creator', redirectTo: '/creator' } })} 
                  size="lg" 
                  className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700"
                  data-testid="be-a-writer-btn"
                >
                  <PenTool className="w-5 h-5 mr-2" />
                  Be a Writer
                </Button>
                <Button 
                  onClick={() => navigate('/login', { state: { role: 'viewer', redirectTo: '/flixsync' } })} 
                  size="lg" 
                  variant="outline" 
                  className="rounded-full px-8 py-6 text-lg border-2"
                  data-testid="flixsync-subscriber-btn"
                >
                  <Play className="w-5 h-5 mr-2" />
                  FlixSyncTV (Subscriber Only)
                </Button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* PanelVerse — Read Free, No Account Needed */}
      <div className="relative z-10 max-w-6xl mx-auto px-6 pt-10">
        <div className="rounded-2xl p-6 md:p-8 bg-gradient-to-br from-amber-500/10 via-pink-500/10 to-purple-500/10 border border-amber-500/30 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <BookOpen className="w-7 h-7 text-amber-300" />
              <h2 className="text-2xl md:text-3xl font-bold">PanelVerse · Read Free</h2>
            </div>
            <p className="text-sm md:text-base text-gray-300 max-w-xl">
              Comic chapters · no account required · first 3 chapters of every series always free.
              10 free chapters every week. Go Premium for unlimited reading + streaming.
            </p>
          </div>
          <Button
            size="lg"
            onClick={() => navigate('/library')}
            className="bg-gradient-to-r from-amber-500 to-pink-500 hover:opacity-90"
            data-testid="landing-library-cta"
          >
            <BookOpen className="w-4 h-4 mr-2" /> Open Library
          </Button>
        </div>
      </div>

      {/* FlixSync CineVerse — Virtual Cinema Plaza */}
      <div className="relative z-10 max-w-6xl mx-auto px-6 pt-10">
        <div className="rounded-2xl p-6 md:p-8 bg-gradient-to-br from-cyan-500/10 via-blue-500/10 to-purple-500/10 border border-cyan-500/30 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <Theater className="w-7 h-7 text-cyan-300" />
              <h2 className="text-2xl md:text-3xl font-bold">FlixSync CineVerse</h2>
            </div>
            <p className="text-sm md:text-base text-gray-300 max-w-xl">
              Step into the Virtual Cinema Plaza. 10 themed theaters, synchronized playback,
              21:9 cinematic screens. The show is already rolling — walk in and watch together.
            </p>
          </div>
          <Button
            size="lg"
            onClick={() => navigate('/cineverse')}
            className="bg-gradient-to-r from-cyan-500 to-blue-600 hover:opacity-90"
            data-testid="landing-cineverse-cta"
          >
            <Theater className="w-4 h-4 mr-2" /> Enter the Plaza
          </Button>
        </div>
      </div>

      {/* Continue Reading shelf — only renders for returning anon readers */}
      {continueReading.length > 0 && (
        <div className="relative z-10 max-w-6xl mx-auto px-6 pt-10" data-testid="continue-reading-shelf">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-xl md:text-2xl font-semibold">Continue Reading</h3>
            <button
              onClick={() => navigate('/library')}
              className="text-sm text-amber-300 hover:text-amber-200 flex items-center gap-1"
              data-testid="continue-see-all"
            >
              See all <ChevronRight className="w-4 h-4" />
            </button>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {continueReading.map((item) => (
              <button
                key={item.series.id}
                onClick={() => navigate(`/library/${item.series.slug}/${item.last_chapter}`)}
                className="text-left rounded-lg overflow-hidden border border-slate-800 hover:border-amber-500/50 bg-slate-900/40 transition-all"
                data-testid={`continue-${item.series.slug}`}
              >
                <div className="h-28 bg-gradient-to-br from-amber-900/30 via-pink-900/30 to-purple-900/30 flex items-center justify-center">
                  <BookOpen className="w-8 h-8 text-amber-400/50" />
                </div>
                <div className="p-3">
                  <div className="font-semibold text-sm truncate">{item.series.title}</div>
                  <div className="text-xs text-gray-400">Resume Ch. {item.last_chapter}</div>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Features Section */}
      <div className="relative z-10 max-w-6xl mx-auto px-6 py-20">
        <h2 className="text-3xl sm:text-4xl font-bold text-center mb-12">Featured Content Preview</h2>
        
        <div className="grid md:grid-cols-3 gap-6 mb-16">
          {featuredContent.map((content, idx) => (
            <div key={idx} className="card overflow-hidden" data-testid={`featured-${content.type}`}>
              <div className="aspect-video relative">
                <iframe
                  src={content.video}
                  className="w-full h-full"
                  frameBorder="0"
                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                  allowFullScreen
                  title={content.title}
                ></iframe>
              </div>
              <div className="p-4">
                <h3 className="text-lg font-semibold text-white">{content.title}</h3>
                <p className="text-sm text-gray-400 capitalize">{content.type.replace('-', ' ')}</p>
              </div>
            </div>
          ))}
        </div>

        <h2 className="text-3xl sm:text-4xl font-bold text-center mb-12">Two Powerful Platforms</h2>
        
        <div className="grid md:grid-cols-2 gap-8">
          {/* Creator One Cinema Studios */}
          <div className="card p-8">
            <div className="w-16 h-16 bg-gradient-to-br from-purple-600 to-blue-600 rounded-2xl flex items-center justify-center mb-6">
              <Sparkles className="w-8 h-8" />
            </div>
            <h3 className="text-2xl font-bold mb-4">Creator One Cinema Studios</h3>
            <p className="text-gray-400 mb-6">
              Professional creation studio with AI-powered tools for video generation, character design, script writing, and more.
            </p>
            <ul className="space-y-3 text-gray-300">
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-purple-500 mt-2"></div>
                <span>MiniMax Agent M2 orchestration</span>
              </li>
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-purple-500 mt-2"></div>
                <span>Season & episode management</span>
              </li>
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-purple-500 mt-2"></div>
                <span>AI character design & animation</span>
              </li>
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-purple-500 mt-2"></div>
                <span>Filmhub-ready exports</span>
              </li>
            </ul>
          </div>

          {/* FlixSyncTV */}
          <div className="card p-8">
            <div className="w-16 h-16 bg-gradient-to-br from-blue-600 to-cyan-600 rounded-2xl flex items-center justify-center mb-6">
              <Film className="w-8 h-8" />
            </div>
            <h3 className="text-2xl font-bold mb-4">FlixSyncTV</h3>
            <p className="text-gray-400 mb-6">
              Premium streaming platform for discovering and watching high-quality creator content.
            </p>
            <ul className="space-y-3 text-gray-300">
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-2"></div>
                <span>Netflix-style VOD catalog</span>
              </li>
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-2"></div>
                <span>Personalized recommendations</span>
              </li>
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-2"></div>
                <span>Watchlist & continue watching</span>
              </li>
              <li className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-2"></div>
                <span>Multiple subscription tiers</span>
              </li>
            </ul>
          </div>
        </div>
      </div>

      {/* Stats Section */}
      <div className="relative z-10 max-w-6xl mx-auto px-6 py-20">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-8">
          <div className="text-center">
            <div className="text-4xl font-bold gradient-text mb-2">15+</div>
            <div className="text-gray-400">AI Tools</div>
          </div>
          <div className="text-center">
            <div className="text-4xl font-bold gradient-text mb-2">4K</div>
            <div className="text-gray-400">Export Quality</div>
          </div>
          <div className="text-center">
            <div className="text-4xl font-bold gradient-text mb-2">100%</div>
            <div className="text-gray-400">Open Source</div>
          </div>
          <div className="text-center">
            <div className="text-4xl font-bold gradient-text mb-2">∞</div>
            <div className="text-gray-400">Creativity</div>
          </div>
        </div>
      </div>

      {/* CTA Section */}
      <div className="relative z-10 max-w-4xl mx-auto px-6 py-20 text-center">
        {user ? (
          <>
            <h2 className="text-3xl sm:text-4xl font-bold mb-6">Welcome back, {user.email}!</h2>
            <p className="text-lg text-gray-300 mb-8">
              {(user.role === 'creator' || user.role === 'admin') 
                ? 'Choose your profile and destination to continue your creative journey'
                : 'Choose your profile and start watching'}
            </p>
            <Button 
              onClick={() => navigate('/profiles')} 
              size="lg" 
              className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
              data-testid="cta-profiles-btn"
            >
              <Sparkles className="w-5 h-5 mr-2" />
              {(user.role === 'creator' || user.role === 'admin') ? 'Enter Cinema Studios' : 'Choose Profile'}
            </Button>
          </>
        ) : (
          <>
            <h2 className="text-3xl sm:text-4xl font-bold mb-6">Ready to Start Your Journey?</h2>
            <p className="text-lg text-gray-300 mb-8">
              Join creators and viewers building the future of entertainment
            </p>
            <Button 
              onClick={() => navigate('/login', { state: { role: 'creator', redirectTo: '/creator' } })} 
              size="lg" 
              className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
              data-testid="cta-signup-btn"
            >
              Get Started Free
            </Button>
          </>
        )}
      </div>

      {/* AI Support Chat */}
      <div className="fixed bottom-6 right-6 z-50">
        {showChat ? (
          <div className="bg-slate-900 border-2 border-purple-500 rounded-2xl shadow-2xl w-96 h-[500px] flex flex-col" data-testid="chat-widget">
            <div className="bg-gradient-to-r from-purple-600 to-blue-600 p-4 rounded-t-xl flex items-center justify-between">
              <div className="flex items-center gap-2">
                <MessageCircle className="w-5 h-5" />
                <span className="font-semibold">AI Support</span>
              </div>
              <button 
                onClick={() => setShowChat(false)} 
                className="hover:bg-white/20 p-1 rounded-lg transition-colors"
                data-testid="close-chat-btn"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="flex-1 p-4 overflow-y-auto">
              <div className="space-y-4">
                <div className="bg-slate-800 p-3 rounded-lg">
                  <p className="text-sm text-gray-300">Hello! 👋 I'm your AI assistant. How can I help you today?</p>
                </div>
                <div className="text-xs text-gray-500 text-center">
                  Ask me about Creator One Cinema Studios features, FlixSyncTV subscriptions, or getting started!
                </div>
              </div>
            </div>
            <div className="p-4 border-t border-slate-700">
              <div className="flex gap-2">
                <Input 
                  placeholder="Type your message..." 
                  className="bg-slate-800 border-slate-700 text-white"
                  data-testid="chat-input"
                />
                <Button size="sm" data-testid="send-chat-btn">Send</Button>
              </div>
            </div>
          </div>
        ) : (
          <Button 
            onClick={() => setShowChat(true)}
            size="lg"
            className="rounded-full w-16 h-16 bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700 shadow-2xl"
            data-testid="open-chat-btn"
          >
            <MessageCircle className="w-6 h-6" />
          </Button>
        )}
      </div>
    </div>
  );
};

export default LandingPage;