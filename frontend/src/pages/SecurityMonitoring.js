import React, { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { toast } from 'sonner';
import {
  Shield, AlertTriangle, CheckCircle, Activity, Users, FileText,
  Lock, TrendingUp, ArrowLeft, RefreshCw, Bell, Gavel
} from 'lucide-react';

const SEVERITY_COLORS = {
  critical: 'bg-red-600',
  high: 'bg-orange-600',
  medium: 'bg-yellow-600',
};
const getSeverityColor = (s) => SEVERITY_COLORS[s] || 'bg-blue-600';

const SecurityMonitoring = () => {
  const { api } = useAuth();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [health, setHealth] = useState(null);
  const [metrics, setMetrics] = useState({});
  const [alerts, setAlerts] = useState([]);
  const [enforcementStats, setEnforcementStats] = useState(null);
  const [auditLog, setAuditLog] = useState([]);
  const [ipPolicy, setIpPolicy] = useState(null);

  useEffect(() => {
    loadAll();
  }, []);

  const loadAll = async () => {
    try {
      setRefreshing(true);
      const [h, m, a, s, log, pol] = await Promise.all([
        api.get('/security/health').catch(() => ({ data: null })),
        api.get('/security/metrics').catch(() => ({ data: {} })),
        api.get('/security/alerts').catch(() => ({ data: { alerts: [] } })),
        api.get('/security/enforcement/stats').catch(() => ({ data: null })),
        api.get('/security/audit-log?limit=15').catch(() => ({ data: { entries: [] } })),
        api.get('/security/ip-check/policy').catch(() => ({ data: null }))
      ]);
      setHealth(h.data);
      setMetrics(m.data || {});
      setAlerts(a.data?.alerts || []);
      setEnforcementStats(s.data);
      setAuditLog(log.data?.entries || []);
      setIpPolicy(pol.data);
    } catch (err) {
      console.error('Security load failed:', err);
      toast.error('Failed to load some security data');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const acknowledgeAlert = async (alertId) => {
    try {
      await api.post(`/security/alerts/${alertId}/acknowledge`);
      toast.success('Alert acknowledged');
      loadAll();
    } catch (err) {
      toast.error('Failed to acknowledge alert');
    }
  };

  const getMetric = (key) => metrics?.[key]?.value ?? 0;

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <div className="text-white text-xl flex items-center gap-3">
          <RefreshCw className="w-5 h-5 animate-spin" />
          Loading security monitoring…
        </div>
      </div>
    );
  }

  const healthScore = health?.health_score ?? 100;

  const getHealthStyles = (score) => {
    if (score >= 90) {
      return { color: 'text-green-400', bg: 'bg-green-500/10 border-green-500/30' };
    }
    if (score >= 70) {
      return { color: 'text-yellow-400', bg: 'bg-yellow-500/10 border-yellow-500/30' };
    }
    return { color: 'text-red-400', bg: 'bg-red-500/10 border-red-500/30' };
  };

  const { color: healthColor, bg: healthBg } = getHealthStyles(healthScore);

  return (
    <div className="min-h-screen bg-slate-950 text-white p-6 md:p-10" data-testid="security-monitoring-page">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-4">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => navigate(-1)}
              className="text-gray-400 hover:text-white"
              data-testid="security-back-btn"
            >
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back
            </Button>
            <div>
              <h1 className="text-4xl font-bold flex items-center gap-3">
                <Shield className="w-9 h-9 text-blue-400" />
                Security Monitoring
              </h1>
              <p className="text-gray-400 mt-1">Real-time platform security, IP originality & enforcement</p>
            </div>
          </div>
          <Button
            onClick={loadAll}
            disabled={refreshing}
            className="bg-slate-800 hover:bg-slate-700 border border-slate-700"
            data-testid="security-refresh-btn"
          >
            <RefreshCw className={`w-4 h-4 mr-2 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>

        {/* Health Score */}
        <Card className={`mb-8 border ${healthBg}`} data-testid="security-health-card">
          <CardContent className="pt-6">
            <div className="flex items-center justify-between flex-wrap gap-4">
              <div>
                <p className="text-sm uppercase tracking-wide text-gray-400 mb-1">Overall Health</p>
                <div className={`text-6xl font-bold ${healthColor}`}>{healthScore}<span className="text-2xl text-gray-500 ml-1">/100</span></div>
                <p className="text-sm text-gray-300 mt-2">Status: <span className="capitalize">{health?.status || 'unknown'}</span></p>
              </div>
              <div className="grid grid-cols-3 gap-3">
                {Object.entries(health?.components || {}).map(([name, status]) => (
                  <div key={name} className="px-4 py-3 rounded-lg bg-slate-900/60 border border-slate-800 min-w-[140px]">
                    <p className="text-xs text-gray-500 capitalize">{name.replace(/_/g, ' ')}</p>
                    <div className="flex items-center gap-2 mt-1">
                      <CheckCircle className="w-4 h-4 text-green-400" />
                      <span className="text-sm font-semibold capitalize">{status}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Key Metrics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          <MetricTile icon={Bell} label="Active Alerts" value={alerts.length} color="text-yellow-400" testid="metric-alerts" />
          <MetricTile icon={Lock} label="Active Sessions" value={getMetric('security_active_sessions')} color="text-blue-400" testid="metric-sessions" />
          <MetricTile icon={Activity} label="API Requests" value={getMetric('security_api_requests_total')} color="text-purple-400" testid="metric-api" />
          <MetricTile icon={AlertTriangle} label="API Errors" value={getMetric('security_api_errors_total')} color="text-red-400" testid="metric-errors" />
          <MetricTile icon={Users} label="Logins Total" value={getMetric('security_login_total')} color="text-cyan-400" testid="metric-logins" />
          <MetricTile icon={AlertTriangle} label="Failed Logins" value={getMetric('security_login_failed_total')} color="text-orange-400" testid="metric-failed-logins" />
          <MetricTile icon={FileText} label="IP Checks Run" value={health?.stats?.ip_checks_performed ?? 0} color="text-pink-400" testid="metric-ip-checks" />
          <MetricTile icon={Gavel} label="Enforcement Actions" value={enforcementStats?.total_actions ?? 0} color="text-amber-400" testid="metric-enforcement" />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Active Alerts */}
          <Card className="bg-slate-900/50 border-slate-800 lg:col-span-2" data-testid="security-alerts-card">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bell className="w-5 h-5 text-yellow-400" />
                Active Security Alerts
              </CardTitle>
              <CardDescription>Unresolved alerts requiring attention</CardDescription>
            </CardHeader>
            <CardContent>
              {alerts.length === 0 ? (
                <div className="text-center py-8 text-gray-500">
                  <CheckCircle className="w-10 h-10 mx-auto mb-2 text-green-500/50" />
                  <p>No active alerts. System is clean.</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {alerts.map((al) => (
                    <div key={al.alert_id} className="p-4 rounded-lg bg-slate-800/50 border border-slate-700 flex items-start justify-between gap-4">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <Badge className={getSeverityColor(al.severity)}>
                            {al.severity || 'info'}
                          </Badge>
                          <span className="text-sm font-semibold">{al.title || al.alert_type || 'Alert'}</span>
                        </div>
                        <p className="text-xs text-gray-400">{al.description || al.message}</p>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => acknowledgeAlert(al.alert_id)}
                        data-testid={`ack-alert-${al.alert_id}`}
                      >
                        Acknowledge
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Enforcement */}
          <Card className="bg-slate-900/50 border-slate-800" data-testid="security-enforcement-card">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Gavel className="w-5 h-5 text-amber-400" />
                Enforcement
              </CardTitle>
              <CardDescription>Strikes & restrictions</CardDescription>
            </CardHeader>
            <CardContent>
              {enforcementStats ? (
                <div className="space-y-2 text-sm">
                  <Row label="Users with actions" value={enforcementStats.total_users_with_actions} />
                  <Row label="Warnings" value={enforcementStats.by_tier?.warnings} color="text-yellow-400" />
                  <Row label="Strikes" value={enforcementStats.by_tier?.strikes} color="text-orange-400" />
                  <Row label="Removals" value={enforcementStats.by_tier?.removals} color="text-red-400" />
                  <div className="border-t border-slate-700 pt-2 mt-2">
                    <Row label="Restricted" value={enforcementStats.current_restrictions?.restricted} />
                    <Row label="Suspended" value={enforcementStats.current_restrictions?.suspended} color="text-orange-400" />
                    <Row label="Banned" value={enforcementStats.current_restrictions?.banned} color="text-red-400" />
                  </div>
                  <div className="border-t border-slate-700 pt-2 mt-2">
                    <Row label="Pending Appeals" value={enforcementStats.pending_appeals} color="text-blue-400" />
                  </div>
                </div>
              ) : (
                <p className="text-sm text-gray-500">No enforcement data available.</p>
              )}
            </CardContent>
          </Card>

          {/* IP Policy */}
          {ipPolicy && (
            <Card className="bg-slate-900/50 border-slate-800 lg:col-span-1" data-testid="security-ip-policy-card">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <TrendingUp className="w-5 h-5 text-pink-400" />
                  IP Originality Policy
                </CardTitle>
                <CardDescription>Active rules & thresholds</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-2 text-sm">
                  {Object.entries(ipPolicy).slice(0, 10).map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-3 border-b border-slate-800/50 pb-1">
                      <span className="text-gray-400 capitalize text-xs">{k.replace(/_/g, ' ')}</span>
                      <span className="text-xs font-mono text-gray-200 text-right truncate max-w-[60%]">
                        {typeof v === 'object' ? JSON.stringify(v).slice(0, 40) : String(v)}
                      </span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          {/* Audit Log */}
          <Card className="bg-slate-900/50 border-slate-800 lg:col-span-2" data-testid="security-audit-card">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-cyan-400" />
                Recent Audit Log
              </CardTitle>
              <CardDescription>Last 15 security events</CardDescription>
            </CardHeader>
            <CardContent>
              {auditLog.length === 0 ? (
                <p className="text-sm text-gray-500 text-center py-6">No audit events yet.</p>
              ) : (
                <div className="space-y-2 max-h-96 overflow-y-auto">
                  {auditLog.map((entry, idx) => (
                    <div key={idx} className="text-xs px-3 py-2 rounded bg-slate-800/40 border border-slate-800 flex items-start gap-3">
                      <span className="text-gray-500 font-mono whitespace-nowrap">
                        {entry.timestamp ? new Date(entry.timestamp).toLocaleTimeString() : '--:--'}
                      </span>
                      <Badge variant="outline" className="text-[10px]">{entry.event_type || entry.action || 'event'}</Badge>
                      <span className="text-gray-300 flex-1">{entry.description || entry.message || JSON.stringify(entry).slice(0, 80)}</span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
};

const MetricTile = ({ icon: Icon, label, value, color, testid }) => (
  <div className="p-4 rounded-lg bg-slate-900/60 border border-slate-800" data-testid={testid}>
    <div className="flex items-center justify-between mb-1">
      <span className="text-xs text-gray-500 uppercase tracking-wide">{label}</span>
      <Icon className={`w-4 h-4 ${color}`} />
    </div>
    <div className={`text-2xl font-bold ${color}`}>{Number(value || 0).toLocaleString()}</div>
  </div>
);

const Row = ({ label, value, color = 'text-white' }) => (
  <div className="flex justify-between items-center">
    <span className="text-gray-400">{label}</span>
    <span className={`font-bold ${color}`}>{value ?? 0}</span>
  </div>
);

export default SecurityMonitoring;
