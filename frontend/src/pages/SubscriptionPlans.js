import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { 
  Crown, Check, Sparkles, Tv, Film, Shield, 
  Download, Users, ArrowLeft, 
  CreditCard, CheckCircle, Loader2
} from 'lucide-react';
import { toast } from 'sonner';
import { PRIMARY, TestModeNote, errorText, useSubscriptions } from '@/components/billing/billing';

const SubscriptionPlans = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { user, api } = useAuth();
  
  const [plans, setPlans] = useState([]);
  const [payments, setPayments] = useState(null);
  const [loading, setLoading] = useState(true);
  const [problem, setProblem] = useState('');
  const [checkoutLoading, setCheckoutLoading] = useState(null);
  const [subs, setSubs] = useSubscriptions(api, user);
  const [activeTab, setActiveTab] = useState(searchParams.get('plans') === 'creator' ? 'creator' : 'viewer');

  useEffect(() => {
    // Prices always come from the server. There is no built-in price list to fall back on, so a wrong price can never be shown.
    api.get('/payments/plans')
      .then((res) => { setPlans(res.data.plans || []); setPayments(res.data.payments); })
      .catch(() => setProblem('The plans could not be loaded. Please try again.'))
      .finally(() => setLoading(false));
  }, [api]);

  const choose = async (plan) => {
    if (!user) {
      toast.error('Please log in to subscribe');
      navigate('/login', { state: { role: plan.product, redirectTo: `/subscribe?plans=${plan.product}` } });
      return;
    }
    const switching = subs?.[plan.product]?.can_manage;
    if (switching && !window.confirm(`Switch to ${plan.name} at $${plan.amount.toFixed(2)} a month? It starts on your next billing date. Nothing is charged today.`)) return;
    setCheckoutLoading(plan.id);
    try {
      if (switching) {
        const res = await api.post('/payments/subscription/change', { plan_id: plan.id });
        setSubs(res.data);
        toast.success(`${plan.name} starts on your next billing date`);
      } else {
        const res = await api.post('/payments/checkout/subscription', { plan_id: plan.id, origin_url: window.location.origin });
        window.location.href = res.data.checkout_url;
        return;
      }
    } catch (err) {
      toast.error(errorText(err, 'Checkout could not be started. You were not charged.'));
    }
    setCheckoutLoading(null);
  };

  const getPlanIcon = (plan) => (plan.tier === 'premium' || plan.tier === 'ultimate' ? Crown : plan.product === 'creator' ? Film : Tv);
  const getPlanColor = (plan) => ({ plus: 'from-blue-500 to-cyan-600', pro: 'from-purple-500 to-pink-600', premium: 'from-yellow-500 to-amber-600', ultimate: 'from-pink-500 to-red-600' }[plan.tier] || 'from-slate-500 to-slate-600');

  const PlanCard = ({ plan }) => {
    const mine = subs?.[plan.product];
    const isCurrent = !!mine && (mine.plan_id === plan.id || (plan.amount === 0 && !mine.plan_id && user?.role === 'creator'));
    const pending = mine?.pending_plan_id === plan.id;
    const Icon = getPlanIcon(plan);
    const highlight = plan.id === 'viewer_premium' || plan.id === 'creator_pro';
    const label = isCurrent ? 'Current Plan' : pending ? 'Starts next billing date' : plan.amount === 0 ? 'Free' : mine?.can_manage ? 'Switch to this plan' : 'Subscribe Now';
    return (
      <Card data-testid={`plan-${plan.id}`} className={`relative overflow-hidden transition-all flex flex-col ${highlight ? 'bg-gradient-to-br from-slate-900 to-purple-950/50 border-purple-500/50' : 'bg-slate-900/80 border-slate-700/50'} ${isCurrent ? 'ring-2 ring-green-500' : ''}`}>
        {plan.invite_only && <div className="absolute top-0 right-0 px-3 py-1 bg-slate-600 text-white text-xs font-bold">INVITE ONLY</div>}
        <CardHeader className="pb-4">
          <div className="flex items-center gap-3 mb-2">
            <div className={`p-2 rounded-lg bg-gradient-to-br ${getPlanColor(plan)}`}><Icon className="w-6 h-6 text-white" /></div>
            <CardTitle className="text-white">{plan.name}</CardTitle>
          </div>
          <CardDescription className="text-gray-400">{plan.description}</CardDescription>
          <div className="mt-4">
            <span className="text-4xl font-bold text-white" data-testid={`price-${plan.id}`}>{plan.amount === 0 ? 'Free' : `$${plan.amount.toFixed(2)}`}</span>
            {plan.amount > 0 && <span className="text-gray-400">/month</span>}
          </div>
        </CardHeader>
        <CardContent className="flex flex-col flex-1">
          <ul className="space-y-3 mb-6 flex-1">
            {plan.features.map((feature) => (
              <li key={feature} className="flex items-center gap-2 text-gray-300"><Check className="w-5 h-5 text-green-500 flex-shrink-0" />{feature}</li>
            ))}
          </ul>
          <Button data-testid={`choose-${plan.id}`} className={`w-full ${PRIMARY}`} onClick={() => choose(plan)} disabled={!!checkoutLoading || isCurrent || pending || plan.amount === 0}>
            {checkoutLoading === plan.id ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : isCurrent ? <CheckCircle className="w-4 h-4 mr-2" /> : <CreditCard className="w-4 h-4 mr-2" />}
            {label}
          </Button>
        </CardContent>
      </Card>
    );
  };

  const PlanGrid = ({ product, columns }) => (loading ? (
    <div className="flex justify-center py-12"><Loader2 className="w-8 h-8 animate-spin text-purple-500" /></div>
  ) : (
    <div className={`grid gap-6 mx-auto ${columns}`}>{plans.filter((p) => p.product === product).map((p) => PlanCard({ plan: p }))}</div>
  ));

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
        <TestModeNote payments={payments} />
        {problem && <p role="alert" className="text-center text-red-400 mb-8">{problem}</p>}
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
            
            {PlanGrid({ product: 'viewer', columns: 'md:grid-cols-3' })}
          </TabsContent>

          {/* Creator Plans */}
          <TabsContent value="creator" className="mt-8">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-white mb-2">Creator Subscriptions</h2>
              <p className="text-gray-400">Everything you need to create and monetize your content</p>
            </div>
            
            {PlanGrid({ product: 'creator', columns: 'md:grid-cols-2 lg:grid-cols-4' })}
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
