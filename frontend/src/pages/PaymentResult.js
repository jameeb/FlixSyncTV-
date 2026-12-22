// Where Stripe sends people back to: /payment/success and /payment/cancel. The result shown is what the server confirmed with
// Stripe, never the address in the browser.
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { CheckCircle, Clock, Loader2, XCircle } from 'lucide-react';
import { OUTLINE, PRIMARY, errorText, money } from '@/components/billing/billing';

const PaymentResult = ({ outcome }) => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [payment, setPayment] = useState(null);
  const [error, setError] = useState(null);
  const session = params.get('session_id');
  const reference = params.get('reference');

  useEffect(() => {
    let stop = false;
    let timer;
    const look = async (tries) => {
      try {
        const res = outcome === 'cancel'
          ? await api.post('/payments/cancelled', { reference })
          : await api.get(`/payments/status/${encodeURIComponent(session)}`);
        if (stop) return;
        setPayment(res.data);
        if (outcome !== 'cancel' && res.data.payment_status === 'pending' && tries > 0) timer = setTimeout(() => look(tries - 1), 2500);
      } catch (err) {
        if (!stop) setError(errorText(err, 'We could not check this payment. Your account page shows every payment.'));
      }
    };
    if (outcome === 'cancel' ? reference : session) look(8);
    else setError('This page needs a payment to show.');
    return () => { stop = true; clearTimeout(timer); };
  }, [api, outcome, reference, session]);

  const tip = payment?.type === 'donation';
  const paid = payment?.payment_status === 'paid';
  const what = tip ? `tip for ${payment?.creator_name}` : payment?.plan_name;
  let Icon = Loader2; let tone = 'text-purple-400 animate-spin'; let title = 'Checking your payment…'; let text = '';
  if (error) { Icon = XCircle; tone = 'text-red-400'; title = 'Payment not found'; text = error; }
  else if (paid) { Icon = CheckCircle; tone = 'text-green-400'; title = tip ? 'Thank you for your tip!' : 'You are subscribed!'; text = `${money(payment.amount)} · ${what}`; }
  else if (payment && outcome === 'cancel') { Icon = XCircle; tone = 'text-gray-400'; title = 'Checkout cancelled'; text = 'You were not charged.'; }
  else if (payment?.payment_status === 'failed') { Icon = XCircle; tone = 'text-red-400'; title = 'Payment failed'; text = 'The card was declined. You were not charged.'; }
  else if (payment) { Icon = Clock; tone = 'text-yellow-400'; title = 'Payment not confirmed yet'; text = 'This can take a minute. Your account page will show it.'; }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center p-6">
      <Card className="w-full max-w-md p-8 bg-slate-900/80 border-slate-700 text-center">
        <Icon className={`w-16 h-16 mx-auto mb-4 ${tone}`} />
        <h1 className="text-2xl font-bold text-white mb-2" data-testid="payment-title">{title}</h1>
        <p className="text-gray-300 mb-8" data-testid="payment-text">{text}</p>
        <div className="flex flex-col gap-3">
          {!paid && payment && <Button className={PRIMARY} onClick={() => navigate(tip ? `/tip/${payment.creator_id}` : '/subscribe')} data-testid="payment-retry">Try again</Button>}
          <Button className={paid ? PRIMARY : OUTLINE} onClick={() => navigate('/account')} data-testid="payment-account">Go to my account</Button>
          <Button variant="ghost" className="text-white" onClick={() => navigate('/flixsync')} data-testid="payment-home">Back to FlixSyncTV</Button>
        </div>
      </Card>
    </div>
  );
};

export default PaymentResult;
