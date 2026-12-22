import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { ArrowLeft, User, CreditCard, Shield, CheckCircle, AlertTriangle, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import AgeVerificationModal from '@/components/AgeVerificationModal';
import { OUTLINE, PRIMARY, TestModeNote, day, errorText, money } from '@/components/billing/billing';

const AccountPage = () => {
  const { user, api } = useAuth();
  const navigate = useNavigate();
  const [subscription, setSubscription] = useState(null);
  const [tiers, setTiers] = useState([]);
  const [payments, setPayments] = useState(null);
  const [history, setHistory] = useState([]);
  const [busy, setBusy] = useState('');
  const [complianceStatus, setComplianceStatus] = useState(null);
  const [showAgeVerification, setShowAgeVerification] = useState(false);

  useEffect(() => {
    loadSubscription();
    loadComplianceStatus();
    api.get('/payments/plans').then((r) => { setTiers(r.data.plans.filter((p) => p.product === 'viewer')); setPayments(r.data.payments); }).catch(() => {});
    api.get('/payments/transactions').then((r) => setHistory(r.data.transactions)).catch(() => {});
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

  // Every button here runs one at a time and says plainly when it did not work.
  const run = async (name, work, fallback) => {
    setBusy(name);
    try {
      await work();
    } catch (err) {
      toast.error(errorText(err, fallback));
    }
    setBusy('');
  };

  const handleUpgrade = (plan) => run(plan.id, async () => {
    if (subscription?.can_manage) {
      if (!window.confirm(`Switch to ${plan.name} at ${money(plan.amount)} a month? It starts on your next billing date. Nothing is charged today.`)) return;
      await api.post('/payments/subscription/change', { plan_id: plan.id });
      toast.success(`${plan.name} starts on your next billing date`);
      await loadSubscription();
    } else {
      const res = await api.post('/billing/create-checkout', null, { params: { tier: plan.tier } });
      window.location.href = res.data.checkout_url;
    }
  }, 'Checkout could not be started. You were not charged.');

  const cancelPlan = (product) => {
    if (!window.confirm('Cancel this subscription? You keep access until the end of the time you have paid for.')) return;
    run('cancel', async () => { await api.post('/payments/subscription/cancel', { product }); await loadSubscription(); toast.success('Subscription cancelled'); }, 'The subscription could not be cancelled.');
  };
  const resumePlan = (product) => run('resume', async () => { await api.post('/payments/subscription/resume', { product }); await loadSubscription(); toast.success('Subscription will continue'); }, 'The subscription could not be continued.');
  const openPortal = () => run('portal', async () => { window.location.href = (await api.post('/billing/manage-subscription')).data.portal_url; }, 'The billing page could not be opened.');

  const PlanControls = ({ product, sub }) => (sub?.can_manage ? (
    <div className="mt-6 flex flex-wrap items-center gap-3" data-testid={`controls-${product}`}>
      <p className="text-gray-300 text-sm w-full">
        {sub.status === 'grace_period' || sub.status === 'suspended' ? 'Your last payment failed. Update your card to keep your plan.'
          : sub.cancel_at_period_end ? `Cancelled. You keep access until ${day(sub.current_period_end)}.`
            : `Renews on ${day(sub.current_period_end)}.`}
        {sub.pending_plan_id && ' Your new plan starts on that date.'}
      </p>
      <Button size="sm" className={OUTLINE} disabled={!!busy} onClick={openPortal} data-testid={`portal-${product}`}>Card and receipts</Button>
      {sub.cancel_at_period_end
        ? <Button size="sm" className={PRIMARY} disabled={!!busy} onClick={() => resumePlan(product)} data-testid={`resume-${product}`}>Keep my plan</Button>
        : <Button size="sm" variant="ghost" className="text-red-300 hover:text-red-200 hover:bg-slate-800" disabled={!!busy} onClick={() => cancelPlan(product)} data-testid={`cancel-${product}`}>Cancel subscription</Button>}
    </div>
  ) : null);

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
                <p className="text-white font-semibold capitalize" data-testid="billing-status">{subscription.status.replace('_', ' ')}</p>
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
          {PlanControls({ product: 'viewer', sub: subscription })}
        </Card>

        {/* Subscription Plans */}
        <TestModeNote payments={payments} />
        <div className="mb-8">
          <h2 className="text-2xl font-bold text-white mb-6">Subscription Plans</h2>
          <div className="grid md:grid-cols-3 gap-6">
            {tiers.map((tier) => (
              <Card 
                key={tier.id} 
                className={`p-6 border-2 ${
                  subscription?.tier === tier.tier
                    ? 'bg-purple-900/20 border-purple-500'
                    : 'bg-slate-900/50 border-slate-700'
                }`}
                data-testid={`tier-card-${tier.tier}`}
              >
                <h3 className="text-xl font-bold text-white mb-2">{tier.name}</h3>
                <div className="text-3xl font-bold text-white mb-4">{money(tier.amount)}<span className="text-sm text-gray-400">/mo</span></div>
                <ul className="space-y-2 mb-6">
                  {tier.features.map((feature, idx) => (
                    <li key={idx} className="text-gray-300 text-sm flex items-start gap-2">
                      <span className="text-purple-400 mt-1">✓</span>
                      {feature}
                    </li>
                  ))}
                </ul>
                {subscription?.tier !== tier.tier && (
                  <Button 
                    onClick={() => handleUpgrade(tier)}
                    disabled={!!busy || subscription?.pending_plan_id === tier.id}
                    className={`w-full ${PRIMARY}`}
                    data-testid={`upgrade-${tier.tier}-btn`}
                  >
                    {subscription?.pending_plan_id === tier.id ? 'Starts next billing date' : subscription?.can_manage ? 'Switch to this plan' : 'Choose this plan'}
                  </Button>
                )}
                {subscription?.tier === tier.tier && (
                  <div className="text-center text-purple-400 font-semibold" data-testid={`current-tier-${tier.tier}`}>
                    Current Plan
                  </div>
                )}
              </Card>
            ))}
          </div>
        </div>

        {/* Payments */}
        <Card className="p-8 bg-slate-900/50 border-slate-700 mb-8">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-2xl font-bold text-white">Payments</h2>
            <div className="flex gap-2">
              <Button size="sm" className={OUTLINE} onClick={() => navigate('/tip')} data-testid="tip-link">Tip a creator</Button>
              {user?.role === 'creator' && <Button size="sm" className={OUTLINE} onClick={() => navigate('/account/tips')} data-testid="tips-received-link">Tips you received</Button>}
            </div>
          </div>
          {history.length === 0 && <p className="text-gray-400">No payments yet.</p>}
          <div className="divide-y divide-slate-800">
            {history.map((t) => (
              <div key={t.id || t.session_id} className="py-3 flex justify-between gap-4" data-testid="payment-row">
                <div><p className="text-white">{t.type === 'donation' ? `Tip for ${t.creator_name || 'a creator'}` : t.plan_name}{t.renewal ? ' (renewal)' : ''}</p><p className="text-gray-500 text-sm">{day(t.created_at)}</p></div>
                <div className="text-right"><p className="text-white">{money(t.amount)}</p><p className="text-gray-400 text-sm capitalize">{(t.status === 'cancelled' || t.status === 'expired' ? t.status : t.payment_status || '').replace(/_/g, ' ')}</p></div>
              </div>
            ))}
          </div>
        </Card>

        {/* Account Compliance & Safety */}
        <Card className="p-8 bg-slate-900/50 border-slate-700">
          <div className="flex items-center gap-3 mb-6">
            <ShieldCheck className="w-6 h-6 text-blue-400" />
            <h2 className="text-2xl font-bold text-white">Account Compliance & Safety</h2>
          </div>

          <div className="space-y-6">
            {/* Age Verification Status */}
            <div className="flex items-start justify-between p-4 bg-slate-800 rounded-lg">
              <div className="flex items-start gap-3">
                {user?.age_verified ? (
                  <CheckCircle className="w-5 h-5 text-green-400 mt-1" />
                ) : (
                  <AlertTriangle className="w-5 h-5 text-yellow-400 mt-1" />
                )}
                <div>
                  <h3 className="text-white font-semibold mb-1">Age Verification (18+)</h3>
                  <p className="text-sm text-gray-400">
                    {user?.age_verified 
                      ? 'Verified - You can access NSFW/Adult content'
                      : 'Not verified - Required for NC-17 and NSFW content'}
                  </p>
                </div>
              </div>
              {!user?.age_verified && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setShowAgeVerification(true)}
                  className="bg-yellow-600 hover:bg-yellow-700"
                >
                  Verify Now
                </Button>
              )}
            </div>

            {/* Account Status */}
            {complianceStatus && (
              <div className="flex items-start justify-between p-4 bg-slate-800 rounded-lg">
                <div className="flex items-start gap-3">
                  {complianceStatus.account_status === 'active' ? (
                    <CheckCircle className="w-5 h-5 text-green-400 mt-1" />
                  ) : (
                    <AlertTriangle className="w-5 h-5 text-red-400 mt-1" />
                  )}
                  <div>
                    <h3 className="text-white font-semibold mb-1">Account Status</h3>
                    <p className={`text-sm font-medium ${
                      complianceStatus.account_status === 'active' ? 'text-green-400' :
                      complianceStatus.account_status === 'warned' ? 'text-yellow-400' :
                      complianceStatus.account_status === 'suspended' ? 'text-orange-400' :
                      'text-red-400'
                    }`}>
                      {complianceStatus.account_status.toUpperCase()}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-sm text-gray-400">Strikes</p>
                  <p className={`text-2xl font-bold ${
                    complianceStatus.strikes === 0 ? 'text-green-400' :
                    complianceStatus.strikes === 1 ? 'text-yellow-400' :
                    complianceStatus.strikes === 2 ? 'text-orange-400' :
                    'text-red-400'
                  }`}>
                    {complianceStatus.strikes} / 3
                  </p>
                </div>
              </div>
            )}

            {/* Strike History */}
            {complianceStatus?.strike_history && complianceStatus.strike_history.length > 0 && (
              <div className="p-4 bg-slate-800 rounded-lg">
                <h3 className="text-white font-semibold mb-3">Strike History</h3>
                <div className="space-y-2">
                  {complianceStatus.strike_history.map((strike, idx) => (
                    <div key={idx} className="p-3 bg-slate-700 rounded text-sm">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-red-400 font-semibold">{strike.type}</span>
                        <span className="text-gray-500 text-xs">{strike.issued_at}</span>
                      </div>
                      <p className="text-gray-400">{strike.reason}</p>
                      {strike.notes && (
                        <p className="text-gray-500 text-xs mt-1">{strike.notes}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Policy Info */}
            <div className="p-4 bg-blue-900/20 border border-blue-800 rounded-lg">
              <p className="text-blue-300 text-sm">
                ℹ️ Maintaining a clean compliance record is important for monetization and platform privileges.
                Review our <span className="text-blue-400 hover:underline cursor-pointer">Content Policy</span> to stay compliant.
              </p>
            </div>
          </div>
        </Card>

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
            <p className="text-white mb-4" data-testid="creator-tier">CreatorOneAiStudio plan: <span className="capitalize font-semibold">{subscription?.creator?.tier || 'basic'}</span></p>
            {PlanControls({ product: 'creator', sub: subscription?.creator })}
            <Button size="sm" className={`my-4 ${OUTLINE}`} onClick={() => navigate('/subscribe?plans=creator')} data-testid="creator-plans-link">See creator plans</Button>
            <p className="text-gray-300">
              <strong>Note:</strong> Partial payments are not available for creator accounts.
            </p>
          </Card>
        )}
      </main>

      {/* Age Verification Modal */}
      <AgeVerificationModal
        open={showAgeVerification}
        onOpenChange={setShowAgeVerification}
        onVerified={() => {
          setShowAgeVerification(false);
          loadComplianceStatus();
        }}
        api={api}
      />
    </div>
  );
};

export default AccountPage;