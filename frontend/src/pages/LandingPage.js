import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Film, Sparkles, Users, TrendingUp, Play, MessageCircle, Upload, PenTool, ArrowLeft, X } from 'lucide-react';

const LandingPage = () => {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const [showAuth, setShowAuth] = useState(false);
  const [showChat, setShowChat] = useState(false);
  const [authRole, setAuthRole] = useState('viewer');
  
  const [loginData, setLoginData] = useState({ email: '', password: '' });
  const [registerData, setRegisterData] = useState({ email: '', password: '', confirmPassword: '' });

  // Force cleanup on component unmount or when modal closes
  useEffect(() => {
    if (!showAuth) {
      // Clean up any lingering modal artifacts
      const cleanup = () => {
        document.body.style.pointerEvents = '';
        document.body.style.overflow = '';
        document.body.removeAttribute('data-scroll-locked');
        
        // Remove any orphaned modal overlays
        const overlays = document.querySelectorAll('[data-radix-portal]');
        overlays.forEach(overlay => {
          if (!overlay.querySelector('[data-state="open"]')) {
            overlay.remove();
          }
        });
      };
      
      cleanup();
      const timer = setTimeout(cleanup, 100);
      return () => clearTimeout(timer);
    }
  }, [showAuth]);

  // Featured content samples
  const featuredContent = [
    { title: 'Anime Action', video: 'https://www.youtube.com/embed/QhBnZ6NPOY0?autoplay=1&mute=1&loop=1&playlist=QhBnZ6NPOY0', type: 'anime' },
    { title: 'Live Action Thriller', video: 'https://www.youtube.com/embed/pU8-7BX9uxs?autoplay=1&mute=1&loop=1&playlist=pU8-7BX9uxs', type: 'live-action' },
    { title: 'VFX Inspiration', video: 'https://www.youtube.com/embed/eN1trwnxBhU?autoplay=1&mute=1&loop=1&playlist=eN1trwnxBhU', type: 'vfx' },
  ];

  const forceCleanupModal = () => {
    // Aggressively clean up modal
    setShowAuth(false);
    
    // Force remove pointer-events block
    document.body.style.pointerEvents = '';
    document.body.style.overflow = '';
    
    // Remove any Radix Dialog overlays
    setTimeout(() => {
      const overlays = document.querySelectorAll('[data-radix-portal]');
      overlays.forEach(overlay => overlay.remove());
      
      // Remove data attributes
      document.body.removeAttribute('data-scroll-locked');
      document.body.style.pointerEvents = '';
      document.body.style.overflow = '';
    }, 50);
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    try {
      await login(loginData.email, loginData.password);
      setLoginData({ email: '', password: '' });
      forceCleanupModal();
      alert('Login successful! You can now access FlixSyncTV.');
    } catch (err) {
      console.error('Login error:', err);
      alert('Login failed: ' + (err.response?.data?.message || 'Please check your credentials'));
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    if (registerData.password !== registerData.confirmPassword) {
      alert('Passwords do not match');
      return;
    }
    try {
      await register(registerData.email, registerData.password, authRole);
      setRegisterData({ email: '', password: '', confirmPassword: '' });
      forceCleanupModal();
      alert('Registration successful! You can now access FlixSyncTV.');
    } catch (err) {
      console.error('Registration error:', err);
      alert('Registration failed: ' + (err.response?.data?.message || 'Please try again'));
    }
  };

  const openAuth = (role) => {
    setAuthRole(role);
    setShowAuth(true);
  };

  const closeAuth = () => {
    setLoginData({ email: '', password: '' });
    setRegisterData({ email: '', password: '', confirmPassword: '' });
    forceCleanupModal();
  };

  // Show homepage for both logged-in and logged-out users

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 text-white">
      {/* Hero Section */}
      <div className="relative overflow-hidden">
        {/* Animated background elements */}
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute top-20 left-10 w-72 h-72 bg-purple-600/20 rounded-full blur-3xl animate-pulse"></div>
          <div className="absolute bottom-20 right-10 w-96 h-96 bg-blue-600/20 rounded-full blur-3xl animate-pulse" style={{animationDelay: '1s'}}></div>
        </div>

        {/* Navigation */}
        <nav className="relative z-10 px-6 py-6 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <button 
              onClick={() => window.history.length > 1 ? navigate(-1) : navigate('/')}
              className="p-2 hover:bg-white/10 rounded-lg transition-colors"
              data-testid="back-tab"
              title="Back"
            >
              <ArrowLeft className="w-5 h-5" />
            </button>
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
                  CreatorHub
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
            <Button onClick={() => setShowAuth(true)} variant="outline" className="rounded-full" data-testid="nav-signin-btn">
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
            Build cinematic stories with cutting-edge AI tools in CreatorHub, then publish to FlixSyncTV for the world to enjoy.
          </p>
          
          <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
            {user ? (
              <>
                {(user.role === 'creator' || user.role === 'admin') && (
                  <Button 
                    onClick={() => navigate('/creator')} 
                    size="lg" 
                    className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
                    data-testid="go-to-creator-btn"
                  >
                    <Upload className="w-5 h-5 mr-2" />
                    Go to CreatorHub
                  </Button>
                )}
                <Button 
                  onClick={() => navigate('/flixsync')} 
                  size="lg" 
                  variant="outline" 
                  className="rounded-full px-8 py-6 text-lg border-2"
                  data-testid="go-to-flixsync-btn"
                >
                  <Play className="w-5 h-5 mr-2" />
                  Go to FlixSyncTV
                </Button>
              </>
            ) : (
              <>
                <Button 
                  onClick={() => { setAuthRole('creator'); setShowAuth(true); }} 
                  size="lg" 
                  className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
                  data-testid="creator-hub-btn"
                >
                  <Upload className="w-5 h-5 mr-2" />
                  Creator Hub
                </Button>
                <Button 
                  onClick={() => { setAuthRole('creator'); setShowAuth(true); }} 
                  size="lg" 
                  className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700"
                  data-testid="be-a-writer-btn"
                >
                  <PenTool className="w-5 h-5 mr-2" />
                  Be a Writer
                </Button>
                <Button 
                  onClick={() => { setAuthRole('viewer'); setShowAuth(true); }} 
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
          {/* CreatorHub */}
          <div className="card p-8">
            <div className="w-16 h-16 bg-gradient-to-br from-purple-600 to-blue-600 rounded-2xl flex items-center justify-center mb-6">
              <Sparkles className="w-8 h-8" />
            </div>
            <h3 className="text-2xl font-bold mb-4">CreatorHub</h3>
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
              Choose your platform to continue your creative journey
            </p>
            <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
              {(user.role === 'creator' || user.role === 'admin') && (
                <Button 
                  onClick={() => navigate('/creator')} 
                  size="lg" 
                  className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
                  data-testid="cta-creator-btn"
                >
                  <Sparkles className="w-5 h-5 mr-2" />
                  CreatorHub
                </Button>
              )}
              <Button 
                onClick={() => navigate('/flixsync')} 
                size="lg" 
                variant="outline" 
                className="rounded-full px-8 py-6 text-lg border-2"
                data-testid="cta-flixsync-btn"
              >
                <Play className="w-5 h-5 mr-2" />
                FlixSyncTV
              </Button>
            </div>
          </>
        ) : (
          <>
            <h2 className="text-3xl sm:text-4xl font-bold mb-6">Ready to Start Your Journey?</h2>
            <p className="text-lg text-gray-300 mb-8">
              Join creators and viewers building the future of entertainment
            </p>
            <Button 
              onClick={() => openAuth('creator')} 
              size="lg" 
              className="rounded-full px-8 py-6 text-lg bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700"
              data-testid="cta-signup-btn"
            >
              Get Started Free
            </Button>
          </>
        )}
      </div>

      {/* Auth Modal */}
      <Dialog open={showAuth} onOpenChange={closeAuth}>
        <DialogContent className="bg-slate-900 border-slate-700" data-testid="auth-modal">
          <button
            onClick={closeAuth}
            className="absolute right-4 top-4 rounded-sm opacity-70 ring-offset-background transition-opacity hover:opacity-100 focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2 disabled:pointer-events-none data-[state=open]:bg-accent data-[state=open]:text-muted-foreground"
          >
            <X className="h-4 w-4 text-white" />
            <span className="sr-only">Close</span>
          </button>
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">
              {authRole === 'creator' ? 'Creator Account' : 'Viewer Account'}
            </DialogTitle>
          </DialogHeader>
          
          <Tabs defaultValue="register" className="w-full">
            <TabsList className="grid w-full grid-cols-2 bg-slate-800">
              <TabsTrigger value="register" data-testid="register-tab">Register</TabsTrigger>
              <TabsTrigger value="login" data-testid="login-tab">Login</TabsTrigger>
            </TabsList>
            
            <TabsContent value="register">
              <form onSubmit={handleRegister} className="space-y-4" data-testid="register-form">
                <div>
                  <Label htmlFor="register-email" className="text-gray-300">Email</Label>
                  <Input
                    id="register-email"
                    type="email"
                    placeholder="your@email.com"
                    value={registerData.email}
                    onChange={(e) => setRegisterData({...registerData, email: e.target.value})}
                    className="bg-slate-800 border-slate-700 text-white"
                    required
                    data-testid="register-email-input"
                  />
                </div>
                <div>
                  <Label htmlFor="register-password" className="text-gray-300">Password</Label>
                  <Input
                    id="register-password"
                    type="password"
                    placeholder="••••••••"
                    value={registerData.password}
                    onChange={(e) => setRegisterData({...registerData, password: e.target.value})}
                    className="bg-slate-800 border-slate-700 text-white"
                    required
                    data-testid="register-password-input"
                  />
                </div>
                <div>
                  <Label htmlFor="confirm-password" className="text-gray-300">Confirm Password</Label>
                  <Input
                    id="confirm-password"
                    type="password"
                    placeholder="••••••••"
                    value={registerData.confirmPassword}
                    onChange={(e) => setRegisterData({...registerData, confirmPassword: e.target.value})}
                    className="bg-slate-800 border-slate-700 text-white"
                    required
                    data-testid="register-confirm-password-input"
                  />
                </div>
                <Button type="submit" className="w-full" data-testid="register-submit-btn">
                  Create Account
                </Button>
              </form>
            </TabsContent>
            
            <TabsContent value="login">
              <form onSubmit={handleLogin} className="space-y-4" data-testid="login-form">
                <div>
                  <Label htmlFor="login-email" className="text-gray-300">Email</Label>
                  <Input
                    id="login-email"
                    type="email"
                    placeholder="your@email.com"
                    value={loginData.email}
                    onChange={(e) => setLoginData({...loginData, email: e.target.value})}
                    className="bg-slate-800 border-slate-700 text-white"
                    required
                    data-testid="login-email-input"
                  />
                </div>
                <div>
                  <Label htmlFor="login-password" className="text-gray-300">Password</Label>
                  <Input
                    id="login-password"
                    type="password"
                    placeholder="••••••••"
                    value={loginData.password}
                    onChange={(e) => setLoginData({...loginData, password: e.target.value})}
                    className="bg-slate-800 border-slate-700 text-white"
                    required
                    data-testid="login-password-input"
                  />
                </div>
                <Button type="submit" className="w-full" data-testid="login-submit-btn">
                  Login
                </Button>
              </form>
            </TabsContent>
          </Tabs>
        </DialogContent>
      </Dialog>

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
                  Ask me about CreatorHub features, FlixSyncTV subscriptions, or getting started!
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