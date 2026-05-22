import React, { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import {
  BookOpen, Lock, Sparkles, Zap, Crown, ArrowLeft, ChevronLeft, ChevronRight,
  ArrowUpRight, Eye, Share2
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({
  baseURL: API,
  withCredentials: true, // critical — pv_did cookie
});

// Attach Authorization if a viewer token exists (so premium users bypass quota)
api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem('token');
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

const STYLE_TAGS = {
  western: { label: 'Western Comic', color: 'bg-amber-500/20 text-amber-300 border-amber-500/40' },
  manga: { label: 'Manga', color: 'bg-slate-200/20 text-slate-200 border-slate-200/40' },
  webtoon: { label: 'Webtoon', color: 'bg-pink-500/20 text-pink-300 border-pink-500/40' },
};

const QuotaBar = ({ quota, onUpgrade }) => {
  if (!quota || quota.premium) {
    return (
      <div className="flex items-center gap-2 text-sm" data-testid="quota-premium">
        <Crown className="w-4 h-4 text-yellow-400" />
        <span className="text-yellow-300 font-semibold">Premium · Unlimited</span>
      </div>
    );
  }
  const used = quota.chapters_used ?? 0;
  const total = quota.weekly_limit ?? 10;
  const pct = Math.min(100, (used / total) * 100);
  return (
    <div className="flex items-center gap-3 text-xs" data-testid="quota-bar">
      <span className="text-gray-400 whitespace-nowrap">
        {used}/{total} this week
      </span>
      <div className="w-32 h-2 bg-slate-800 rounded-full overflow-hidden">
        <div className="h-full bg-gradient-to-r from-amber-500 to-pink-500" style={{ width: `${pct}%` }} />
      </div>
      {used >= 7 && (
        <Button
          size="sm"
          onClick={onUpgrade}
          className="bg-gradient-to-r from-amber-500 to-pink-500 hover:opacity-90 h-7 text-xs"
          data-testid="quota-upgrade-btn"
        >
          <Crown className="w-3 h-3 mr-1" /> Upgrade
        </Button>
      )}
    </div>
  );
};

// -------- Library landing --------

export const PanelVerseLibrary = () => {
  const navigate = useNavigate();
  const [series, setSeries] = useState([]);
  const [quota, setQuota] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get('/api/panelverse-library/series'),
      api.get('/api/panelverse-library/quota'),
    ])
      .then(([s, q]) => {
        setSeries(s.data.series || []);
        setQuota(q.data);
      })
      .catch((err) => {
        console.error(err);
        toast.error('Failed to load library');
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-950 text-white p-6 md:p-10" data-testid="panelverse-library-page">
      <div className="max-w-7xl mx-auto">
        <div className="flex items-center justify-between mb-8 flex-wrap gap-4">
          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => navigate('/')} data-testid="library-back-btn">
              <ArrowLeft className="w-4 h-4 mr-2" /> Home
            </Button>
            <BookOpen className="w-8 h-8 text-amber-400" />
            <div>
              <h1 className="text-3xl md:text-4xl font-bold">PanelVerse Library</h1>
              <p className="text-sm text-gray-400">Read free. No account needed. First 3 chapters of every series always free.</p>
            </div>
          </div>
          <QuotaBar quota={quota} onUpgrade={() => navigate('/subscribe')} />
        </div>

        {loading ? (
          <div className="text-gray-400">Loading…</div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {series.map((s) => (
              <Card
                key={s.id}
                className="cursor-pointer bg-slate-900/50 border-slate-800 hover:border-amber-500/50 transition-all overflow-hidden"
                onClick={() => navigate(`/library/${s.slug}`)}
                data-testid={`series-card-${s.slug}`}
              >
                <CardContent className="p-0">
                  <div className="h-48 bg-gradient-to-br from-amber-900/40 via-pink-900/30 to-slate-900 flex items-center justify-center relative">
                    <BookOpen className="w-16 h-16 text-amber-400/40" />
                    <Badge className={`absolute top-3 left-3 ${STYLE_TAGS[s.panel_style]?.color || ''}`}>
                      {STYLE_TAGS[s.panel_style]?.label || s.panel_style}
                    </Badge>
                  </div>
                  <div className="p-4 space-y-2">
                    <h3 className="text-lg font-bold">{s.title}</h3>
                    <p className="text-xs text-gray-400 line-clamp-2">{s.description}</p>
                    <div className="flex items-center justify-between text-xs text-gray-500 pt-2">
                      <span>{s.chapter_count} chapters</span>
                      <span className="text-amber-300 flex items-center gap-1">
                        <Sparkles className="w-3 h-3" /> 3 free
                      </span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        <UpgradeCallout quota={quota} />
      </div>
    </div>
  );
};

// -------- Series detail --------

export const PanelVerseSeriesDetail = () => {
  const { slug } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [quota, setQuota] = useState(null);

  useEffect(() => {
    api.get(`/api/panelverse-library/series/${slug}`).then((r) => setData(r.data));
    api.get('/api/panelverse-library/quota').then((r) => setQuota(r.data));
  }, [slug]);

  if (!data) return <div className="min-h-screen bg-slate-950 text-gray-400 p-10">Loading…</div>;

  const { series, chapters, is_premium_user } = data;

  return (
    <div className="min-h-screen bg-slate-950 text-white p-6 md:p-10">
      <div className="max-w-5xl mx-auto">
        <div className="flex items-center justify-between mb-6 flex-wrap gap-4">
          <Button variant="ghost" size="sm" onClick={() => navigate('/library')} data-testid="series-back-btn">
            <ArrowLeft className="w-4 h-4 mr-2" /> Library
          </Button>
          <QuotaBar quota={quota} onUpgrade={() => navigate('/subscribe')} />
        </div>

        <div className="mb-8">
          <Badge className={`mb-2 ${STYLE_TAGS[series.panel_style]?.color || ''}`}>
            {STYLE_TAGS[series.panel_style]?.label}
          </Badge>
          <h1 className="text-4xl font-bold mb-2">{series.title}</h1>
          <p className="text-gray-400 max-w-2xl">{series.description}</p>
        </div>

        <h2 className="text-xl font-semibold mb-3">Chapters</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {chapters.map((c) => (
            <button
              key={c.id}
              onClick={() => navigate(`/library/${slug}/${c.number}`)}
              className={`p-4 rounded-lg border text-left transition-all ${
                c.requires_premium && !is_premium_user
                  ? 'border-yellow-500/40 bg-yellow-500/5 hover:border-yellow-500'
                  : 'border-slate-700 bg-slate-900/40 hover:border-amber-500/40'
              }`}
              data-testid={`chapter-${c.number}`}
            >
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="text-sm text-gray-500">Chapter {c.number}</div>
                  <div className="font-semibold">{c.title}</div>
                </div>
                <div className="flex items-center gap-2">
                  {c.is_free_preview && <Badge className="bg-emerald-500/20 text-emerald-300 border-emerald-500/30">Free</Badge>}
                  {c.requires_premium && !is_premium_user && <Lock className="w-4 h-4 text-yellow-400" />}
                  {c.requires_premium && <Badge className="bg-yellow-500/20 text-yellow-300 border-yellow-500/30">Premium</Badge>}
                  <ChevronRight className="w-4 h-4 text-gray-500" />
                </div>
              </div>
            </button>
          ))}
        </div>

        <UpgradeCallout quota={quota} />
      </div>
    </div>
  );
};

// -------- Chapter reader --------

export const PanelVerseReader = () => {
  const { slug, number } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [paywall, setPaywall] = useState(null);
  const chapterNum = parseInt(number, 10);

  // Detect ?ref=<token> for share-pass redemption
  const refToken = new URLSearchParams(window.location.search).get('ref');

  useEffect(() => {
    setData(null);
    setPaywall(null);
    const url = `/api/panelverse-library/series/${slug}/chapter/${number}${refToken ? `?ref=${refToken}` : ''}`;
    api
      .get(url)
      .then((r) => {
        setData(r.data);
        if (r.data.is_share_pass) {
          toast.success('🎁 Free chapter unlocked via share link!');
        }
        if (r.data.soft_upgrade_prompt) {
          toast('💡 Reading a lot? FlixSyncTV Premium = unlimited.', {
            action: { label: 'See plans', onClick: () => navigate('/subscribe') },
            duration: 6000,
          });
        }
      })
      .catch((err) => {
        if (err.response?.status === 402) {
          setPaywall(err.response.data);
        } else {
          toast.error('Failed to load chapter');
        }
      });
  }, [slug, number, refToken, navigate]);

  const handleShare = async () => {
    try {
      const r = await api.get(`/api/panelverse-library/share/issue/${slug}/${number}`);
      const fullUrl = `${window.location.origin}${r.data.share_url}`;
      try {
        await navigator.clipboard.writeText(fullUrl);
        toast.success('🔗 Share link copied — recipient gets this chapter free (once per IP)');
      } catch {
        // Fallback if clipboard API blocked
        window.prompt('Share this link:', fullUrl);
      }
    } catch {
      toast.error('Failed to generate share link');
    }
  };

  if (paywall) return <Paywall paywall={paywall} />;
  if (!data) return <div className="min-h-screen bg-slate-950 text-gray-400 p-10">Loading…</div>;

  const ch = data.chapter;
  return (
    <div className="min-h-screen bg-black text-white" data-testid="panelverse-reader-page">
      <div className="sticky top-0 z-20 bg-slate-950/95 backdrop-blur border-b border-slate-800 px-6 py-3 flex items-center justify-between flex-wrap gap-3">
        <Button variant="ghost" size="sm" onClick={() => navigate(`/library/${slug}`)} data-testid="reader-back-btn">
          <ArrowLeft className="w-4 h-4 mr-2" /> {slug}
        </Button>
        <div className="text-sm font-semibold">Ch. {ch.number} · {ch.title}</div>
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            onClick={handleShare}
            className="border-amber-500/40 text-amber-300 hover:bg-amber-500/10"
            data-testid="reader-share-btn"
          >
            <Share2 className="w-4 h-4 mr-1" /> Share Free
          </Button>
          <QuotaBar quota={data.quota} onUpgrade={() => navigate('/subscribe')} />
        </div>
      </div>

      <div className="max-w-3xl mx-auto p-6 space-y-4">
        {data.ads_enabled && (
          <div className="p-3 bg-slate-900/40 border border-slate-800 rounded text-center text-xs text-gray-500" data-testid="reader-ad-slot">
            [ Advertisement · upgrade to Premium for ad-free reading ]
          </div>
        )}
        {/* Demo "panel" rendering: tinted hero illustration placeholder.  
            In production this would render real generated panels for the chapter. */}
        <div className="aspect-[16/10] rounded-lg overflow-hidden bg-gradient-to-br from-amber-900/30 via-purple-900/30 to-pink-900/30 flex items-center justify-center border border-slate-800">
          <div className="text-center">
            <Sparkles className="w-12 h-12 mx-auto text-amber-300 mb-3" />
            <div className="text-2xl font-bold mb-1">{ch.title}</div>
            <div className="text-sm text-gray-400 capitalize">{ch.panel_style} style preview</div>
          </div>
        </div>

        <div className="flex items-center justify-between pt-4">
          <Button
            variant="outline"
            disabled={chapterNum <= 1}
            onClick={() => navigate(`/library/${slug}/${chapterNum - 1}`)}
            data-testid="reader-prev-btn"
          >
            <ChevronLeft className="w-4 h-4 mr-2" /> Previous
          </Button>
          <Button onClick={() => navigate(`/library/${slug}/${chapterNum + 1}`)} data-testid="reader-next-btn">
            Next <ChevronRight className="w-4 h-4 ml-2" />
          </Button>
        </div>

        <UpgradeCallout quota={data.quota} />
      </div>
    </div>
  );
};

// -------- Shared sub-components --------

const Paywall = ({ paywall }) => {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen bg-slate-950 text-white p-6 md:p-10 flex items-center justify-center" data-testid="paywall-screen">
      <div className="max-w-md w-full text-center space-y-6">
        <Lock className="w-16 h-16 mx-auto text-amber-400" />
        <h1 className="text-3xl font-bold">{paywall.message}</h1>
        <p className="text-gray-400">
          You've used <span className="text-white font-semibold">{paywall.quota?.chapters_used || 0}/{paywall.quota?.weekly_limit || 10}</span>{' '}
          free chapters this week. Resets {new Date(paywall.quota?.resets_at).toLocaleDateString()}.
        </p>
        <Button
          size="lg"
          onClick={() => navigate(paywall.upgrade_url || '/subscribe')}
          className="bg-gradient-to-r from-amber-500 via-pink-500 to-purple-500 hover:opacity-90 w-full"
          data-testid="paywall-upgrade-btn"
        >
          <Crown className="w-5 h-5 mr-2" /> {paywall.upgrade_cta || 'Upgrade to FlixSyncTV Premium'}
        </Button>
        <Button variant="outline" onClick={() => navigate('/library')} className="w-full">
          <Eye className="w-4 h-4 mr-2" /> Browse free chapters
        </Button>
      </div>
    </div>
  );
};

const UpgradeCallout = ({ quota }) => {
  const navigate = useNavigate();
  if (!quota || quota.premium) return null;
  return (
    <div className="mt-10 p-6 rounded-xl bg-gradient-to-r from-amber-500/10 via-pink-500/10 to-purple-500/10 border border-amber-500/30" data-testid="upgrade-callout">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Crown className="w-5 h-5 text-amber-300" />
            <span className="text-lg font-bold">FlixSyncTV Premium</span>
          </div>
          <p className="text-sm text-gray-300">Unlimited PanelVerse · Ad-free · Early releases · Full streaming</p>
        </div>
        <Button onClick={() => navigate('/subscribe')} className="bg-gradient-to-r from-amber-500 to-pink-500" data-testid="callout-upgrade-btn">
          <ArrowUpRight className="w-4 h-4 mr-2" /> See plans
        </Button>
      </div>
    </div>
  );
};

export default PanelVerseLibrary;
