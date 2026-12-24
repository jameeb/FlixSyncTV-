import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/App';
import axios from 'axios';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { 
  Crown, Check, Sparkles, Tv, Film, Zap, Shield, 
  Download, Users, BarChart3, Star, ArrowLeft, 
  CreditCard, CheckCircle, Loader2, Gift, Rocket
} from 'lucide-react';
import { toast } from 'sonner';

const API = process.env.REACT_APP_BACKEND_URL;

const SubscriptionPlans = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { user } = useAuth();
  
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [checkoutLoading, setCheckoutLoading] = useState(null);
  const [currentSubscription, setCurrentSubscription] = useState(null);
  const [activeTab, setActiveTab] = useState('viewer');

  // Check for success/cancel from Stripe redirect
  const success = searchParams.get('success');
  const canceled = searchParams.get('canceled');

  useEffect(() => {
    fetchPlans();
    if (user) {
      fetchCurrentSubscription();
    }
  }, [user]);

  useEffect(() => {
    if (success === 'true') {
      toast.success('Subscription activated successfully!');
      fetchCurrentSubscription();
    } else if (canceled === 'true') {
      toast.info('Checkout was canceled');
    }
  }, [success, canceled]);

  const fetchPlans = async () => {
    setLoading(true);
    try {
      const res = await axios.get(`${API}/api/payments/plans`);
      setPlans(res.data.plans || []);
    } catch (err) {
      console.error('Failed to fetch plans:', err);
      // Use fallback plans
      setPlans([
        {
          id: 'viewer_basic',
          name: 'Basic',
          amount: 5.99,
          currency: 'usd',
          description: 'Ad-free FlixSyncTV in Full HD',
          features: ['Ad-free streaming', 'HD 1080p', '2 devices', 'Live TV included']
        },
        {
          id: 'viewer_plus',
          name: 'Plus',
          amount: 9.99,
          currency: 'usd',
          description: '4K for titles made in 4K, on more screens',
          features: ['Ad-free streaming', '4K Ultra HD', '4 devices', 'Live TV included', 'Offline downloads (coming soon)']
        },
        {
          id: 'viewer_premium',
          name: 'Premium',
          amount: 14.99,
          currency: 'usd',
          description: 'Everything, plus early access to FlixSyncTV Originals',
          features: ['Ad-free streaming', '4K Ultra HD', '8 devices', 'Live TV included', 'Offline downloads (coming soon)', 'Early access to FlixSyncTV Originals']
        },
        {
          id: 'creator_pro',
          name: 'CreatorOne Studios Pro',
          amount: 14.99,
          currency: 'usd',
          description: '255 credits a month (~4h 15m of final video)',
          features: ['255 credits/month', 'CreatorOne & Realtimeone', 'EasyEdit & RealTimeEasyEdit', 'Unlimited images with PictureMe', 'Filmhub + FlixSyncTV exports', 'Season Maker / Movie Maker', 'OmniAnime / PanelVerse 60 min/week']
        },
        {
          id: 'creator_premium',
          name: 'CreatorOne Studios Premium',
          amount: 39.99,
          currency: 'usd',
          description: '400 credits a month (~6h 40m of final video)',
          features: ['400 credits/month', 'CreatorOne & Realtimeone', 'EasyEdit & RealTimeEasyEdit', 'Unlimited images with PictureMe', 'Filmhub + FlixSyncTV exports', 'Public Mode / Season Maker / Movie Maker / Reality TV Show Maker / Pipeline Studio', 'OmniAnime / PanelVerse / CineVerse full access']
        },
        {
          id: 'creator_ultimate',
          name: 'CreatorOne Studios Ultimate',
          amount: 99.99,
          currency: 'usd',
          description: '480 credits a month (~8h). Invite-only.',
          features: ['480 credits/month', 'Full AI Studio', 'Max GPU priority', 'Unlimited images with PictureMe', 'Filmhub + FlixSyncTV exports', 'OmniAnime / PanelVerse / CineVerse full access', 'SkyReel + LongLive']
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const fetchCurrentSubscription = async () => {
    try {
      // In a real app, fetch from user's subscription data
      const userData = JSON.parse(localStorage.getItem('user') || '{}');
      setCurrentSubscription(userData.subscription || null);
    } catch (err) {
      console.error('Failed to fetch subscription:', err);
    }
  };

  const handleSubscribe = async (planId) => {
    if (!user) {
      toast.error('Please log in to subscribe');
      navigate('/login', { state: { redirectTo: '/subscribe' } });
      return;
    }

    setCheckoutLoading(planId);
    try {
      const res = await axios.post(`${API}/api/payments/checkout/subscription`, {
        plan_id: planId,
        origin_url: window.location.origin,
        user_email: user.email,
        metadata: {
          user_id: user.id
        }
      });

      if (res.data.checkout_url) {
        // Redirect to Stripe checkout
        window.location.href = res.data.checkout_url;
      } else {
        toast.error('Failed to create checkout session');
      }
    } catch (err) {
      console.error('Checkout error:', err);
      toast.error(err.response?.data?.detail || 'Failed to start checkout');
    } finally {
      setCheckoutLoading(null);
    }
  };

  const viewerPlans = plans.filter(p => p.id.startsWith('viewer'));
  const creatorPlans = plans.filter(p => p.id.startsWith('creator'));

  const getPlanIcon = (planId) => {
    if (planId.includes('premium') || planId.includes('pro')) {
      return Crown;
    } else if (planId.includes('creator')) {
      return Film;
    }
    return Tv;
  };

  const getPlanColor = (planId) => {
    if (planId.includes('pro')) return 'from-purple-500 to-pink-600';
    if (planId.includes('premium')) return 'from-yellow-500 to-amber-600';
    if (planId.includes('starter')) return 'from-blue-500 to-cyan-600';
    return 'from-slate-500 to-slate-600';
  };

  const isCurrentPlan = (planId) => {
    return currentSubscription?.plan_id === planId;
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950/30 to-slate-950">
      {/* Header */}
      <header className="border-b border-purple-500/20 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              onClick={() => navigate(-1)}
              className="text-white hover:bg-slate-800"
            >
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back
            </Button>
          </div>
          <div className="flex items-center gap-4">
            {user && (
              <Badge className="bg-purple-500/20 text-purple-300 border-purple-500/30">
                {user.email}
              </Badge>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <div className="relative overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-purple-500/20 via-transparent to-transparent" />
        
        <div className="relative max-w-7xl mx-auto px-6 py-16 text-center">
          <div className="flex justify-center mb-6">
            <div className="relative">
              <Crown className="w-16 h-16 text-purple-500" />
              <Sparkles className="w-6 h-6 text-yellow-400 absolute -top-1 -right-1" />
            </div>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-white mb-4">
            Choose Your Plan
          </h1>
          <p className="text-xl text-gray-300 max-w-2xl mx-auto">
            Unlock the full FlixSync experience with premium features for viewers and creators
          </p>
        </div>
      </div>

      {/* Plans Content */}
      <div className="max-w-6xl mx-auto px-6 py-12">
        {/* Tabs */}
        <Tabs value={activeTab} onValueChange={setActiveTab} className="mb-12">
          <TabsList className="grid w-full max-w-md mx-auto grid-cols-2 bg-slate-800/50 border border-purple-500/20">
            <TabsTrigger 
              value="viewer" 
              className="data-[state=active]:bg-purple-500/20 data-[state=active]:text-purple-300"
            >
              <Tv className="w-4 h-4 mr-2" />
              Viewer Plans
            </TabsTrigger>
            <TabsTrigger 
              value="creator"
              className="data-[state=active]:bg-purple-500/20 data-[state=active]:text-purple-300"
            >
              <Film className="w-4 h-4 mr-2" />
              Creator Plans
            </TabsTrigger>
          </TabsList>

          {/* Viewer Plans */}
          <TabsContent value="viewer" className="mt-8">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-white mb-2">Viewer Subscriptions</h2>
              <p className="text-gray-400">Enjoy ad-free streaming with premium quality</p>
            </div>
            
            {loading ? (
              <div className="flex justify-center py-12">
                <Loader2 className="w-8 h-8 animate-spin text-purple-500" />
              </div>
            ) : (
              <div className="grid md:grid-cols-2 gap-6 max-w-4xl mx-auto">
                {viewerPlans.map((plan) => {
                  const Icon = getPlanIcon(plan.id);
                  const isPremium = plan.id.includes('premium');
                  const isCurrent = isCurrentPlan(plan.id);
                  
                  return (
                    <Card 
                      key={plan.id}
                      className={`relative overflow-hidden transition-all ${
                        isPremium 
                          ? 'bg-gradient-to-br from-slate-900 to-purple-950/50 border-purple-500/50 hover:border-purple-500' 
                          : 'bg-slate-900/80 border-slate-700/50 hover:border-slate-600'
                      } ${isCurrent ? 'ring-2 ring-green-500' : ''}`}
                    >
                      {isPremium && (
                        <div className="absolute top-0 right-0 px-3 py-1 bg-gradient-to-r from-yellow-500 to-amber-600 text-black text-xs font-bold">
                          POPULAR
                        </div>
                      )}
                      {isCurrent && (
                        <div className="absolute top-0 left-0 px-3 py-1 bg-green-500 text-white text-xs font-bold">
                          CURRENT PLAN
                        </div>
                      )}
                      
                      <CardHeader className="pb-4">
                        <div className="flex items-center gap-3 mb-2">
                          <div className={`p-2 rounded-lg bg-gradient-to-br ${getPlanColor(plan.id)}`}>
                            <Icon className="w-6 h-6 text-white" />
                          </div>
                          <div>
                            <CardTitle className="text-white">{plan.name}</CardTitle>
                            <CardDescription className="text-gray-400">{plan.description}</CardDescription>
                          </div>
                        </div>
                        <div className="mt-4">
                          <span className="text-4xl font-bold text-white">${plan.amount}</span>
                          <span className="text-gray-400">/month</span>
                        </div>
                      </CardHeader>
                      
                      <CardContent>
                        <ul className="space-y-3 mb-6">
                          {plan.features.map((feature, idx) => (
                            <li key={idx} className="flex items-center gap-2 text-gray-300">
                              <Check className="w-5 h-5 text-green-500 flex-shrink-0" />
                              {feature}
                            </li>
                          ))}
                        </ul>
                        
                        <Button
                          className={`w-full ${
                            isPremium 
                              ? 'bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-500 hover:to-pink-500' 
                              : 'bg-slate-700 hover:bg-slate-600'
                          }`}
                          onClick={() => handleSubscribe(plan.id)}
                          disabled={checkoutLoading === plan.id || isCurrent}
                        >
                          {checkoutLoading === plan.id ? (
                            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                          ) : isCurrent ? (
                            <CheckCircle className="w-4 h-4 mr-2" />
                          ) : (
                            <CreditCard className="w-4 h-4 mr-2" />
                          )}
                          {isCurrent ? 'Current Plan' : 'Subscribe Now'}
                        </Button>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            )}
          </TabsContent>

          {/* Creator Plans */}
          <TabsContent value="creator" className="mt-8">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-white mb-2">Creator Subscriptions</h2>
              <p className="text-gray-400">Everything you need to create and monetize your content</p>
            </div>
            
            {loading ? (
              <div className="flex justify-center py-12">
                <Loader2 className="w-8 h-8 animate-spin text-purple-500" />
              </div>
            ) : (
              <div className="grid md:grid-cols-2 gap-6 max-w-4xl mx-auto">
                {creatorPlans.map((plan) => {
                  const Icon = getPlanIcon(plan.id);
                  const isPro = plan.id.includes('pro');
                  const isCurrent = isCurrentPlan(plan.id);
                  
                  return (
                    <Card 
                      key={plan.id}
                      className={`relative overflow-hidden transition-all ${
                        isPro 
                          ? 'bg-gradient-to-br from-slate-900 to-purple-950/50 border-purple-500/50 hover:border-purple-500' 
                          : 'bg-slate-900/80 border-slate-700/50 hover:border-slate-600'
                      } ${isCurrent ? 'ring-2 ring-green-500' : ''}`}
                    >
                      {isPro && (
                        <div className="absolute top-0 right-0 px-3 py-1 bg-gradient-to-r from-purple-500 to-pink-600 text-white text-xs font-bold">
                          BEST VALUE
                        </div>
                      )}
                      {isCurrent && (
                        <div className="absolute top-0 left-0 px-3 py-1 bg-green-500 text-white text-xs font-bold">
                          CURRENT PLAN
                        </div>
                      )}
                      
                      <CardHeader className="pb-4">
                        <div className="flex items-center gap-3 mb-2">
                          <div className={`p-2 rounded-lg bg-gradient-to-br ${getPlanColor(plan.id)}`}>
                            <Icon className="w-6 h-6 text-white" />
                          </div>
                          <div>
                            <CardTitle className="text-white">{plan.name}</CardTitle>
                            <CardDescription className="text-gray-400">{plan.description}</CardDescription>
                          </div>
                        </div>
                        <div className="mt-4">
                          <span className="text-4xl font-bold text-white">${plan.amount}</span>
                          <span className="text-gray-400">/month</span>
                        </div>
                      </CardHeader>
                      
                      <CardContent>
                        <ul className="space-y-3 mb-6">
                          {plan.features.map((feature, idx) => (
                            <li key={idx} className="flex items-center gap-2 text-gray-300">
                              <Check className="w-5 h-5 text-green-500 flex-shrink-0" />
                              {feature}
                            </li>
                          ))}
                          {isPro && (
                            <>
                              <li className="flex items-center gap-2 text-purple-300">
                                <Star className="w-5 h-5 text-yellow-500 flex-shrink-0" />
                                Award eligibility
                              </li>
                              <li className="flex items-center gap-2 text-purple-300">
                                <Rocket className="w-5 h-5 text-purple-500 flex-shrink-0" />
                                Featured placement
                              </li>
                            </>
                          )}
                        </ul>
                        
                        <Button
                          className={`w-full ${
                            isPro 
                              ? 'bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-500 hover:to-pink-500' 
                              : 'bg-slate-700 hover:bg-slate-600'
                          }`}
                          onClick={() => handleSubscribe(plan.id)}
                          disabled={checkoutLoading === plan.id || isCurrent}
                        >
                          {checkoutLoading === plan.id ? (
                            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                          ) : isCurrent ? (
                            <CheckCircle className="w-4 h-4 mr-2" />
                          ) : (
                            <CreditCard className="w-4 h-4 mr-2" />
                          )}
                          {isCurrent ? 'Current Plan' : 'Subscribe Now'}
                        </Button>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            )}
          </TabsContent>
        </Tabs>

        {/* Features Comparison */}
        <section className="mt-16 pt-16 border-t border-purple-500/20">
          <h2 className="text-2xl font-bold text-white text-center mb-12">Why Subscribe?</h2>
          
          <div className="grid md:grid-cols-3 gap-8">
            <div className="text-center">
              <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-br from-blue-500 to-cyan-600 flex items-center justify-center">
                <Shield className="w-8 h-8 text-white" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-2">Ad-Free Experience</h3>
              <p className="text-gray-400">
                Enjoy uninterrupted streaming without any advertisements
              </p>
            </div>
            
            <div className="text-center">
              <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-br from-purple-500 to-pink-600 flex items-center justify-center">
                <Download className="w-8 h-8 text-white" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-2">Offline Downloads</h3>
              <p className="text-gray-400">
                Download content to watch offline on Premium plans
              </p>
            </div>
            
            <div className="text-center">
              <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-br from-yellow-500 to-amber-600 flex items-center justify-center">
                <Users className="w-8 h-8 text-white" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-2">Multiple Devices</h3>
              <p className="text-gray-400">
                Stream on multiple devices simultaneously
              </p>
            </div>
          </div>
        </section>

        {/* FAQ Section */}
        <section className="mt-16 pt-16 border-t border-purple-500/20">
          <h2 className="text-2xl font-bold text-white text-center mb-8">Frequently Asked Questions</h2>
          
          <div className="max-w-3xl mx-auto space-y-4">
            <Card className="bg-slate-900/50 border-slate-700/50">
              <CardContent className="p-6">
                <h3 className="text-lg font-semibold text-white mb-2">Can I cancel anytime?</h3>
                <p className="text-gray-400">
                  Yes, you can cancel your subscription at any time. You'll continue to have access until the end of your billing period.
                </p>
              </CardContent>
            </Card>
            
            <Card className="bg-slate-900/50 border-slate-700/50">
              <CardContent className="p-6">
                <h3 className="text-lg font-semibold text-white mb-2">What payment methods are accepted?</h3>
                <p className="text-gray-400">
                  We accept all major credit cards, debit cards, and digital wallets through our secure Stripe payment system.
                </p>
              </CardContent>
            </Card>
            
            <Card className="bg-slate-900/50 border-slate-700/50">
              <CardContent className="p-6">
                <h3 className="text-lg font-semibold text-white mb-2">Can I upgrade or downgrade my plan?</h3>
                <p className="text-gray-400">
                  Yes, you can change your plan at any time. Changes take effect at the start of your next billing cycle.
                </p>
              </CardContent>
            </Card>
          </div>
        </section>
      </div>

      {/* Footer */}
      <footer className="border-t border-purple-500/20 bg-slate-900/50 mt-16">
        <div className="max-w-7xl mx-auto px-6 py-8 text-center">
          <p className="text-gray-400 text-sm">
            Secure payments powered by Stripe. Your payment information is encrypted and secure.
          </p>
          <div className="flex items-center justify-center gap-4 mt-4">
            <Badge variant="outline" className="text-gray-400 border-gray-600">
              <Shield className="w-3 h-3 mr-1" />
              SSL Secure
            </Badge>
            <Badge variant="outline" className="text-gray-400 border-gray-600">
              <CreditCard className="w-3 h-3 mr-1" />
              Stripe
            </Badge>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default SubscriptionPlans;
