import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { ArrowLeft, User, CreditCard, Shield, CheckCircle, AlertTriangle, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import AgeVerificationModal from '@/components/AgeVerificationModal';

const AccountPage = () => {
  const { user, api } = useAuth();
  const navigate = useNavigate();
  const [subscription, setSubscription] = useState(null);
  const [complianceStatus, setComplianceStatus] = useState(null);
  const [showAgeVerification, setShowAgeVerification] = useState(false);

  useEffect(() => {
    loadSubscription();
    loadComplianceStatus();
  }, []);

  const loadSubscription = async () => {
    try {
      const res = await api.get('/billing/subscription');
      setSubscription(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  const loadComplianceStatus = async () => {
    try {
      // Get user strikes and status
      const res = await api.get(`/moderation/user-strikes/${user.id}`);
      setComplianceStatus(res.data);
    } catch (err) {
      console.error('Failed to load compliance status');
    }
  };

  const handleUpgrade = async (tier) => {
    try {
      const res = await api.post('/billing/create-checkout', null, { params: { tier } });
      toast.success(`Opening checkout for ${tier} tier (mocked)`);
      // In production: window.location.href = res.data.checkout_url;
    } catch (err) {
      toast.error('Failed to create checkout session');
    }
  };

  const tiers = [
    { 
      id: 'free', 
      name: 'Free', 
      price: '$0', 
      features: ['1080p quality', 'Ad-supported', '1 device', 'Public content only'] 
    },
    { 
      id: 'basic', 
      name: 'Basic', 
      price: '$5.99', 
      features: ['1080p quality', 'Ad-free', '2 devices', 'Access to private channels'] 
    },
    { 
      id: 'plus', 
      name: 'Plus', 
      price: '$9.99', 
      features: ['4K + Full HD', 'Ad-free', '4 devices', 'Offline downloads'] 
    },
    { 
      id: 'premium', 
      name: 'Premium', 
      price: '$14.99', 
      features: ['4K HDR quality', 'Ad-free', '8 devices', 'Early access', 'All channels'] 
    },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <Button 
            variant="ghost" 
            onClick={() => navigate(user?.role === 'creator' ? '/creator' : '/flixsync')}
            className="text-white"
            data-testid="back-btn"
          >
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back
          </Button>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-12">
        <h1 className="text-4xl font-bold text-white mb-8">Account Settings</h1>

        {/* Profile Section */}
        <Card className="p-8 bg-slate-900/50 border-slate-700 mb-8">
          <div className="flex items-center gap-4 mb-6">
            <div className="w-16 h-16 rounded-full bg-gradient-to-br from-purple-600 to-blue-600 flex items-center justify-center">
              <User className="w-8 h-8 text-white" />
            </div>
            <div>
              <h2 className="text-2xl font-bold text-white" data-testid="user-email">{user?.email}</h2>
              <p className="text-gray-400 capitalize" data-testid="user-role">{user?.role} Account</p>
            </div>
          </div>
          
          {subscription && (
            <div className="grid md:grid-cols-3 gap-4 pt-6 border-t border-slate-700">
              <div>
                <p className="text-gray-400 text-sm">Subscription Tier</p>
                <p className="text-white font-semibold capitalize" data-testid="subscription-tier">{subscription.tier}</p>
              </div>
              <div>
                <p className="text-gray-400 text-sm">Billing Status</p>
                <p className="text-white font-semibold capitalize" data-testid="billing-status">{subscription.status}</p>
              </div>
              {subscription.grace_period_days_remaining > 0 && (
                <div>
                  <p className="text-gray-400 text-sm">Grace Period</p>
                  <p className="text-orange-400 font-semibold" data-testid="grace-days">
                    {subscription.grace_period_days_remaining} days remaining
                  </p>
                </div>
              )}
            </div>
          )}
        </Card>

        {/* Subscription Plans */}
        <div className="mb-8">
          <h2 className="text-2xl font-bold text-white mb-6">Subscription Plans</h2>
          <div className="grid md:grid-cols-4 gap-6">
            {tiers.map((tier) => (
              <Card 
                key={tier.id} 
                className={`p-6 border-2 ${
                  subscription?.tier === tier.id
                    ? 'bg-purple-900/20 border-purple-500'
                    : 'bg-slate-900/50 border-slate-700'
                }`}
                data-testid={`tier-card-${tier.id}`}
              >
                <h3 className="text-xl font-bold text-white mb-2">{tier.name}</h3>
                <div className="text-3xl font-bold text-white mb-4">{tier.price}<span className="text-sm text-gray-400">/mo</span></div>
                <ul className="space-y-2 mb-6">
                  {tier.features.map((feature, idx) => (
                    <li key={idx} className="text-gray-300 text-sm flex items-start gap-2">
                      <span className="text-purple-400 mt-1">✓</span>
                      {feature}
                    </li>
                  ))}
                </ul>
                {subscription?.tier !== tier.id && tier.id !== 'free' && (
                  <Button 
                    onClick={() => handleUpgrade(tier.id)}
                    className="w-full"
                    data-testid={`upgrade-${tier.id}-btn`}
                  >
                    Upgrade
                  </Button>
                )}
                {subscription?.tier === tier.id && (
                  <div className="text-center text-purple-400 font-semibold" data-testid={`current-tier-${tier.id}`}>
                    Current Plan
                  </div>
                )}
              </Card>
            ))}
          </div>
        </div>

        {/* Billing Info */}
        {user?.role === 'creator' && (
          <Card className="p-8 bg-slate-900/50 border-slate-700">
            <div className="flex items-center gap-3 mb-4">
              <CreditCard className="w-6 h-6 text-purple-400" />
              <h2 className="text-2xl font-bold text-white">Creator Billing</h2>
            </div>
            <p className="text-gray-400 mb-4">
              Creator accounts have a 14-day grace period for payment failures. After 14 days, your account will be suspended until payment is received.
            </p>
            <p className="text-gray-300">
              <strong>Note:</strong> Partial payments are not available for creator accounts.
            </p>
          </Card>
        )}
      </main>
    </div>
  );
};

export default AccountPage;