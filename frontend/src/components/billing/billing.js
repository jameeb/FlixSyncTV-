// Shared by the plan, account, payment-result and tip pages. Card details are only ever typed on Stripe's own page.
import { useCallback, useEffect, useState } from 'react';

export const money = (n) => `$${Number(n || 0).toFixed(2)}`;
export const day = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : '');
export const errorText = (err, fallback) => {
  const d = err?.response?.data?.detail;
  return typeof d === 'string' ? d : fallback;
};
export const newRequestId = () => (window.crypto?.randomUUID ? window.crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}${Math.random().toString(36).slice(2)}`);

export function useSubscriptions(api, user) {
  const [subs, setSubs] = useState(null);
  const reload = useCallback(async () => {
    if (!user) return setSubs(null);
    try {
      setSubs((await api.get('/payments/subscription')).data);
    } catch (err) {
      setSubs(null);
    }
  }, [api, user]);
  useEffect(() => { reload(); }, [reload]);
  return [subs, setSubs, reload];
}

export function TestModeNote({ payments }) {
  if (!payments) return null;
  return (
    <div data-testid="test-mode-note" className="max-w-4xl mx-auto mb-8 p-3 rounded-lg border border-yellow-500/40 bg-yellow-500/10 text-yellow-200 text-sm text-center">
      {payments.ready ? 'Payments are in test mode. No real card is charged.' : 'Payments are not switched on yet.'}
    </div>
  );
}
