// A creator's own tip records: every tip, refund and dispute, with the creator's share.
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { ArrowLeft, Loader2 } from 'lucide-react';
import { day, errorText, money } from '@/components/billing/billing';

const KIND = { tip: 'Tip', refund: 'Refund', dispute: 'Dispute' };

const CreatorTips = () => {
  const { api, user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    api.get(`/payments/creator/balance/${user.id}`).then((r) => setData(r.data)).catch((e) => setError(errorText(e, 'Your tips could not be loaded.')));
  }, [api, user.id]);
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 px-4 py-8">
      <div className="max-w-3xl mx-auto">
        <Button variant="ghost" className="text-white mb-6" onClick={() => navigate(-1)}><ArrowLeft className="w-4 h-4 mr-2" />Back</Button>
        <h1 className="text-3xl font-bold text-white mb-6">Tips you received</h1>
        {error && <p role="alert" className="text-red-400">{error}</p>}
        {!data && !error && <Loader2 className="w-8 h-8 animate-spin text-purple-400" />}
        {data && (
          <>
            <div className="grid grid-cols-2 gap-4 mb-6">
              <Card className="p-5 bg-slate-900/80 border-slate-700"><p className="text-gray-400 text-sm">Your balance</p><p className="text-2xl font-bold text-white" data-testid="tips-balance">{money(data.balance.pending_balance)}</p></Card>
              <Card className="p-5 bg-slate-900/80 border-slate-700"><p className="text-gray-400 text-sm">Tips given to you</p><p className="text-2xl font-bold text-white" data-testid="tips-total">{money(data.balance.total_donations)}</p></Card>
            </div>
            <p className="text-gray-400 text-sm mb-4">You receive {data.creator_percent}% of each tip. Paying out to your bank is not available yet.</p>
            <Card className="bg-slate-900/80 border-slate-700 divide-y divide-slate-800">
              {data.transactions.length === 0 && <p className="p-5 text-gray-400">No tips yet.</p>}
              {data.transactions.map((t) => (
                <div key={t.id} className="p-4 flex justify-between gap-4" data-testid="tip-row">
                  <div className="min-w-0">
                    <p className="text-white">{KIND[t.kind] || t.kind} · {money(Math.abs(t.tip))}</p>
                    <p className="text-gray-500 text-sm">{day(t.date)}</p>
                    {t.message && <p className="text-gray-300 text-sm break-words">“{t.message}”</p>}
                  </div>
                  <p className={`font-semibold whitespace-nowrap ${t.creator_amount < 0 ? 'text-red-400' : 'text-green-400'}`}>{t.creator_amount < 0 ? '−' : '+'}{money(Math.abs(t.creator_amount))}</p>
                </div>
              ))}
            </Card>
          </>
        )}
      </div>
    </div>
  );
};

export default CreatorTips;
