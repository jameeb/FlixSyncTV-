// Pick a creator, pick or type an amount, pay on Stripe's page.
import { useEffect, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { ArrowLeft, Heart, Loader2, Search } from 'lucide-react';
import { OUTLINE, PRIMARY, TestModeNote, errorText, money, newRequestId } from '@/components/billing/billing';

const TipCreator = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const { creatorId } = useParams();
  const [params] = useSearchParams();
  const [query, setQuery] = useState(params.get('title') || '');
  const [data, setData] = useState(null);
  const [payments, setPayments] = useState(null);
  const [chosen, setChosen] = useState(creatorId || null);
  const [amount, setAmount] = useState('5.00');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const request = useRef(newRequestId());            // one id per tip, so a double click can never make two

  useEffect(() => {
    let stop = false;
    const t = setTimeout(async () => {
      try {
        const res = await api.get('/payments/creators', { params: { q: query } });
        if (stop) return;
        setData(res.data);
        if (res.data.creators.length === 1 && query && !creatorId) setChosen(res.data.creators[0].id);
      } catch (err) {
        if (!stop) setError(errorText(err, 'Creators could not be loaded.'));
      }
    }, 250);
    return () => { stop = true; clearTimeout(t); };
  }, [api, query, creatorId]);
  useEffect(() => { api.get('/payments/plans').then((r) => setPayments(r.data.payments)).catch(() => {}); }, [api]);
  useEffect(() => { request.current = newRequestId(); }, [chosen, amount, message]);

  const min = data?.minimum || 1; const max = data?.maximum || 500;
  const valid = /^\d{1,3}(\.\d{1,2})?$/.test(amount) && Number(amount) >= min && Number(amount) <= max;
  const who = data?.creators.find((c) => c.id === chosen);

  const send = async () => {
    setError(''); setBusy(true);
    try {
      const res = await api.post('/payments/checkout/donation', { creator_id: chosen, amount: Number(amount), message: message || null, request_id: request.current, origin_url: window.location.origin });
      window.location.href = res.data.checkout_url;
    } catch (err) {
      if (err?.response?.status === 409) request.current = newRequestId();
      setError(errorText(err, 'The tip could not be started. You were not charged.'));
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 px-4 py-8">
      <div className="max-w-2xl mx-auto">
        <Button variant="ghost" className="text-white mb-6" onClick={() => navigate(-1)}><ArrowLeft className="w-4 h-4 mr-2" />Back</Button>
        <h1 className="text-3xl font-bold text-white mb-2 flex items-center gap-3"><Heart className="w-8 h-8 text-pink-400" />Tip a creator</h1>
        <p className="text-gray-400 mb-6">Send a one-time thank you to someone whose work you enjoy.</p>
        <TestModeNote payments={payments} />
        <Card className="p-6 bg-slate-900/80 border-slate-700 mb-6">
          <label htmlFor="creator-search" className="text-white font-semibold">1. Choose a creator</label>
          <div className="relative my-3">
            <Search className="w-4 h-4 absolute left-3 top-3 text-gray-500" />
            <Input id="creator-search" data-testid="creator-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by name or title" className="pl-9 bg-slate-800 border-slate-700 text-white" />
          </div>
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {!data && !error && <Loader2 className="w-6 h-6 animate-spin text-purple-400 mx-auto" />}
            {data?.creators.length === 0 && <p className="text-gray-400 text-sm" data-testid="no-creators">No creators found.</p>}
            {data?.creators.map((c) => (
              <button type="button" key={c.id} data-testid={`creator-${c.id}`} aria-pressed={chosen === c.id} onClick={() => setChosen(c.id)}
                className={`w-full text-left text-white p-3 rounded-lg border ${chosen === c.id ? 'border-pink-500 bg-pink-500/10' : 'border-slate-700 bg-slate-800 hover:border-slate-500'}`}>
                <span className="text-white font-medium block">{c.name}</span>
                <span className="text-gray-400 text-sm">{c.titles.join(' · ')}</span>
              </button>
            ))}
          </div>
        </Card>
        <Card className="p-6 bg-slate-900/80 border-slate-700">
          <label htmlFor="tip-amount" className="text-white font-semibold">2. Choose an amount</label>
          <div className="grid grid-cols-4 gap-2 my-3">
            {(data?.presets || [2, 5, 10, 20]).map((p) => (
              <Button key={p} type="button" data-testid={`preset-${p}`} className={Number(amount) === p ? PRIMARY : OUTLINE} onClick={() => setAmount(p.toFixed(2))}>${p}</Button>
            ))}
          </div>
          <div className="relative mb-1">
            <span className="absolute left-3 top-2 text-gray-400">$</span>
            <Input id="tip-amount" data-testid="tip-amount" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value.trim())} className="pl-7 bg-slate-800 border-slate-700 text-white" />
          </div>
          <p className={`text-sm mb-4 ${valid ? 'text-gray-500' : 'text-red-400'}`}>From {money(min)} to {money(max)}.</p>
          <label htmlFor="tip-message" className="text-white font-semibold">Message (optional)</label>
          <Textarea id="tip-message" data-testid="tip-message" maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} className="mt-2 mb-4 bg-slate-800 border-slate-700 text-white" />
          {error && <p role="alert" className="text-red-400 mb-4" data-testid="tip-error">{error}</p>}
          <Button className={`w-full ${PRIMARY}`} data-testid="send-tip" disabled={!chosen || !valid || busy} onClick={send}>
            {busy && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
            {who && valid ? `Tip ${who.name} ${money(amount)}` : 'Continue to payment'}
          </Button>
        </Card>
      </div>
    </div>
  );
};

export default TipCreator;
