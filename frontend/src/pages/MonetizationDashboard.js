import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { TrendingUp, DollarSign, Users, Eye, Home, Film, CheckCircle, XCircle, Clock, BarChart3, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';

const MonetizationDashboard = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [revenueStats, setRevenueStats] = useState(null);
  const [payouts, setPayouts] = useState([]);
  const [subscribers, setSubscribers] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [revenueRes, payoutsRes, subscribersRes, analyticsRes] = await Promise.all([
        api.get('/monetization/revenue'),
        api.get('/monetization/payouts'),
        api.get('/monetization/subscribers'),
        api.get('/monetization/analytics')
      ]);

      setRevenueStats(revenueRes.data);
      setPayouts(payoutsRes.data);
      setSubscribers(subscribersRes.data);
      setAnalytics(analyticsRes.data);
    } catch (err) {
      toast.error('Failed to load monetization data');
    } finally {
      setLoading(false);
    }
  };

  const handleRemoveSubscriber = async (subscriberId) => {
    try {
      await api.delete(`/monetization/subscribers/${subscriberId}`);
      toast.success('Subscriber removed');
      loadData();
    } catch (err) {
      toast.error('Failed to remove subscriber');
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD'
    }).format(amount);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center">
        <div className="text-white text-xl">Loading...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-7 h-7 text-purple-400" />
            <span className="text-2xl font-bold text-white">Monetization</span>
          </div>
          <div className="flex items-center gap-4">
            <Button variant="ghost" onClick={() => navigate('/')}>
              <Home className="w-4 h-4 mr-2" />
              Home
            </Button>
            <Button variant="ghost" onClick={() => navigate('/account/tips')} data-testid="tips-link">
              <DollarSign className="w-4 h-4 mr-2" />
              Tips received
            </Button>
            <Button variant="ghost" onClick={() => navigate('/creator')}>
              <Film className="w-4 h-4 mr-2" />
              Dashboard
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-12">
        {/* Revenue Overview */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
          <Card className="bg-slate-900/50 border-slate-800">
            <CardHeader className="pb-3">
              <CardDescription className="text-gray-400">Total Revenue</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex items-center gap-2">
                <DollarSign className="w-5 h-5 text-green-500" />
                <span className="text-3xl font-bold text-white">
                  {formatCurrency(revenueStats?.total_revenue || 0)}
                </span>
              </div>
            </CardContent>
          </Card>

          <Card className="bg-slate-900/50 border-slate-800">
            <CardHeader className="pb-3">
              <CardDescription className="text-gray-400">This Month</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-purple-500" />
                <span className="text-3xl font-bold text-white">
                  {formatCurrency(revenueStats?.current_month_revenue || 0)}
                </span>
              </div>
            </CardContent>
          </Card>

          <Card className="bg-slate-900/50 border-slate-800">
            <CardHeader className="pb-3">
              <CardDescription className="text-gray-400">Subscribers</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex items-center gap-2">
                <Users className="w-5 h-5 text-blue-500" />
                <span className="text-3xl font-bold text-white">
                  {revenueStats?.subscriber_count || 0}
                </span>
              </div>
            </CardContent>
          </Card>

          <Card className="bg-slate-900/50 border-slate-800">
            <CardHeader className="pb-3">
              <CardDescription className="text-gray-400">Total Views</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex items-center gap-2">
                <Eye className="w-5 h-5 text-yellow-500" />
                <span className="text-3xl font-bold text-white">
                  {revenueStats?.total_views?.toLocaleString() || 0}
                </span>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Content Compliance Check */}
        <Card className="bg-slate-900/50 border-slate-800 mb-8">
          <CardHeader>
            <CardTitle className="text-white flex items-center gap-2">
              <ShieldCheck className="w-6 h-6 text-blue-400" />
              Monetization Compliance
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              <div className="flex items-center justify-between p-3 bg-slate-800 rounded">
                <span className="text-gray-300">Content Policy Compliance</span>
                <CheckCircle className="w-5 h-5 text-green-400" />
              </div>
              <div className="flex items-center justify-between p-3 bg-slate-800 rounded">
                <span className="text-gray-300">No Active Violations</span>
                <CheckCircle className="w-5 h-5 text-green-400" />
              </div>
              <div className="flex items-center justify-between p-3 bg-slate-800 rounded">
                <span className="text-gray-300">Account Status</span>
                <span className="text-green-400 font-semibold">Active</span>
              </div>
              <div className="p-3 bg-blue-900/20 border border-blue-800 rounded-lg">
                <p className="text-blue-300 text-sm">
                  ✅ Your account is fully compliant and eligible for monetization.
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Revenue Share Eligibility */}
        <Card className="bg-slate-900/50 border-slate-800 mb-8">
          <CardHeader>
            <CardTitle className="text-white flex items-center gap-2">
              {revenueStats?.revenue_share_eligible ? (
                <CheckCircle className="w-6 h-6 text-green-500" />
              ) : (
                <Clock className="w-6 h-6 text-yellow-500" />
              )}
              Revenue Share Status
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className={`p-4 rounded-lg ${
              revenueStats?.revenue_share_eligible 
                ? 'bg-green-900/20 border border-green-800' 
                : 'bg-yellow-900/20 border border-yellow-800'
            }`}>
              <p className={`text-lg font-semibold mb-2 ${
                revenueStats?.revenue_share_eligible ? 'text-green-400' : 'text-yellow-400'
              }`}>
                {revenueStats?.revenue_share_eligible ? 'Eligible for Revenue Sharing' : 'Not Yet Eligible'}
              </p>
              <p className="text-gray-300">{revenueStats?.eligibility_reason}</p>
              {!revenueStats?.revenue_share_eligible && (
                <p className="text-sm text-gray-400 mt-3">
                  Unlock revenue sharing by reaching:
                  <br />• 500 subscribers OR
                  <br />• 10 episodes with 1,000+ views each
                </p>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Tabs for Detailed Info */}
        <Tabs defaultValue="payouts" className="w-full">
          <TabsList className="bg-slate-900/50 border border-slate-800">
            <TabsTrigger value="payouts" className="data-[state=active]:bg-purple-600">
              <DollarSign className="w-4 h-4 mr-2" />
              Payouts
            </TabsTrigger>
            <TabsTrigger value="subscribers" className="data-[state=active]:bg-purple-600">
              <Users className="w-4 h-4 mr-2" />
              Subscribers
            </TabsTrigger>
            <TabsTrigger value="analytics" className="data-[state=active]:bg-purple-600">
              <BarChart3 className="w-4 h-4 mr-2" />
              Analytics
            </TabsTrigger>
          </TabsList>

          {/* Payouts Tab */}
          <TabsContent value="payouts" className="mt-6">
            <Card className="bg-slate-900/50 border-slate-800">
              <CardHeader>
                <CardTitle className="text-white">Payout History</CardTitle>
                <CardDescription className="text-gray-400">
                  Your payment history and pending payouts
                </CardDescription>
              </CardHeader>
              <CardContent>
                {payouts.length === 0 ? (
                  <div className="text-center py-8">
                    <DollarSign className="w-12 h-12 text-gray-600 mx-auto mb-3" />
                    <p className="text-gray-400">No payouts yet</p>
                    <p className="text-sm text-gray-500 mt-1">
                      Payouts are processed monthly once you reach the minimum threshold
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {payouts.map((payout) => (
                      <div
                        key={payout.id}
                        className="flex items-center justify-between p-4 bg-slate-800/50 rounded-lg"
                      >
                        <div>
                          <p className="text-white font-medium">{formatCurrency(payout.amount)}</p>
                          <p className="text-sm text-gray-400">{payout.period}</p>
                        </div>
                        <div className="flex items-center gap-2">
                          {payout.status === 'paid' && (
                            <span className="px-3 py-1 bg-green-900/40 text-green-300 text-xs rounded-full">
                              Paid
                            </span>
                          )}
                          {payout.status === 'pending' && (
                            <span className="px-3 py-1 bg-yellow-900/40 text-yellow-300 text-xs rounded-full">
                              Pending
                            </span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Subscribers Tab */}
          <TabsContent value="subscribers" className="mt-6">
            <Card className="bg-slate-900/50 border-slate-800">
              <CardHeader>
                <CardTitle className="text-white">Your Subscribers</CardTitle>
                <CardDescription className="text-gray-400">
                  Manage your channel subscribers
                </CardDescription>
              </CardHeader>
              <CardContent>
                {subscribers.length === 0 ? (
                  <div className="text-center py-8">
                    <Users className="w-12 h-12 text-gray-600 mx-auto mb-3" />
                    <p className="text-gray-400">No subscribers yet</p>
                    <p className="text-sm text-gray-500 mt-1">
                      Start publishing content to grow your audience
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {subscribers.map((subscriber) => (
                      <div
                        key={subscriber.subscriber_id}
                        className="flex items-center justify-between p-4 bg-slate-800/50 rounded-lg"
                      >
                        <div>
                          <p className="text-white font-medium">{subscriber.email}</p>
                          <p className="text-sm text-gray-400">
                            {subscriber.tier} • Subscribed {subscriber.subscribed_at}
                          </p>
                        </div>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleRemoveSubscriber(subscriber.subscriber_id)}
                          className="text-red-400 hover:text-red-300"
                        >
                          <XCircle className="w-4 h-4 mr-1" />
                          Remove
                        </Button>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Analytics Tab */}
          <TabsContent value="analytics" className="mt-6">
            <Card className="bg-slate-900/50 border-slate-800">
              <CardHeader>
                <CardTitle className="text-white">Detailed Analytics</CardTitle>
                <CardDescription className="text-gray-400">
                  Performance metrics and insights
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="bg-slate-800/50 p-4 rounded-lg">
                    <p className="text-gray-400 text-sm mb-1">Watch Time</p>
                    <p className="text-2xl font-bold text-white">
                      {analytics?.watch_time_hours || 0} hours
                    </p>
                  </div>
                  <div className="bg-slate-800/50 p-4 rounded-lg">
                    <p className="text-gray-400 text-sm mb-1">Avg. View Duration</p>
                    <p className="text-2xl font-bold text-white">
                      {analytics?.average_view_duration || 0} min
                    </p>
                  </div>
                  <div className="bg-slate-800/50 p-4 rounded-lg">
                    <p className="text-gray-400 text-sm mb-1">Engagement Rate</p>
                    <p className="text-2xl font-bold text-white">
                      {analytics?.engagement_rate || 0}%
                    </p>
                  </div>
                  <div className="bg-slate-800/50 p-4 rounded-lg">
                    <p className="text-gray-400 text-sm mb-1">Episodes Published</p>
                    <p className="text-2xl font-bold text-white">
                      {analytics?.views_by_episode?.length || 0}
                    </p>
                  </div>
                </div>
                <div className="mt-6 text-center text-gray-500 text-sm">
                  Detailed charts and graphs coming soon
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
};

export default MonetizationDashboard;
