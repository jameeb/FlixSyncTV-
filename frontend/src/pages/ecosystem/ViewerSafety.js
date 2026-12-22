// Age status, parental PIN and per-profile controls (rating limit, After Dark, visibility, dark theme).
import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '@/App';
import { Field, Section, apiError, btnCls, inputCls } from './ui';

const LIMITS = [[0, 'All ages'], [7, '7+'], [12, 'Up to 12'], [13, 'PG-13 / TV-14'], [16, '16+'], [17, 'R / TV-MA']];

export default function ViewerSafety() {
  const { api } = useAuth();
  const [age, setAge] = useState(null);
  const [ctl, setCtl] = useState(null);
  const [dob, setDob] = useState('');
  const [pinNew, setPinNew] = useState('');
  const [pinCur, setPinCur] = useState('');
  const [pin, setPin] = useState('');
  const [form, setForm] = useState({});
  const profile = (() => { try { return JSON.parse(localStorage.getItem('selectedProfile') || 'null'); } catch { return null; } })();

  const load = useCallback(() => {
    api.get('/viewer-safety/age').then(r => setAge(r.data)).catch(e => apiError(e));
    api.get('/viewer-safety/profile-controls').then(r => { setCtl(r.data); setForm(r.data); }).catch(e => apiError(e));
  }, [api]);
  useEffect(() => { load(); }, [load]);

  const declare = async () => { try { await api.post('/viewer-safety/age/declare', { date_of_birth: dob }); load(); } catch (e) { apiError(e); } };
  const savePin = async () => {
    try { await api.post('/viewer-safety/parental-pin', { new_pin: pinNew, current_pin: pinCur || null }); setPinNew(''); setPinCur(''); }
    catch (e) { apiError(e); }
  };
  const saveCtl = async () => {
    try {
      const body = { pin, max_age: Number(form.max_age), after_dark_enabled: !!form.after_dark_enabled,
        show_after_dark: !!form.show_after_dark, dark_theme: !!form.dark_theme, timezone: form.timezone || null };
      const r = await api.put('/viewer-safety/profile-controls', body);
      setCtl(r.data); setForm(r.data); setPin('');
      if (!r.data.after_dark_enabled) sessionStorage.removeItem('afterDarkSession');
    } catch (e) { apiError(e); }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-white p-6 max-w-2xl">
      <h1 className="text-2xl font-bold mb-5">Age and parental controls</h1>
      <Section title="Account age">
        {age && <p className="text-sm text-slate-300 mb-3">Status: <b>{age.status.replace('_', ' ')}</b>{age.cleared_for_adult ? ' · cleared for 18+' : ''}</p>}
        {age && age.status === 'none' && (
          <div className="flex gap-2"><input type="date" className={inputCls} value={dob} onChange={e => setDob(e.target.value)} />
            <button className={btnCls} onClick={declare} disabled={!dob}>Save</button></div>
        )}
        {age && age.status === 'self_declared' && <p className="text-sm text-slate-400">Adult titles open once FlixSyncTV support has checked your ID.</p>}
        {age && age.status === 'minor' && <p className="text-sm text-slate-400">This account can't open adult titles.</p>}
      </Section>
      <Section title="Parental PIN">
        <div className="grid grid-cols-2 gap-3">
          <Field label="Current PIN (if you set one)"><input className={inputCls} type="password" inputMode="numeric" value={pinCur} onChange={e => setPinCur(e.target.value)} /></Field>
          <Field label="New PIN (4 to 8 digits)"><input className={inputCls} type="password" inputMode="numeric" value={pinNew} onChange={e => setPinNew(e.target.value)} /></Field>
        </div>
        <button className={btnCls} onClick={savePin} disabled={!pinNew}>Save PIN</button>
      </Section>
      <Section title={`Profile: ${profile?.profile_name || 'none chosen'}`}>
        {!profile && <p className="text-sm text-slate-400">Choose a profile first.</p>}
        {profile && ctl && (
          <>
            {ctl.kids && <p className="text-sm text-amber-300 mb-3">Kids profile: limited to all-ages titles, and After Dark can never be turned on.</p>}
            <Field label="Highest rating this profile can watch">
              <select className={inputCls} value={form.max_age} onChange={e => setForm({ ...form, max_age: e.target.value })}>
                {LIMITS.filter(([v]) => !ctl.kids || v <= 12).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            {!ctl.kids && (
              <>
                <label className="flex items-center gap-2 text-sm mb-2"><input type="checkbox" checked={!!form.after_dark_enabled} onChange={e => setForm({ ...form, after_dark_enabled: e.target.checked })} /> After Dark on for this profile</label>
                <label className="flex items-center gap-2 text-sm mb-2"><input type="checkbox" checked={!!form.show_after_dark} onChange={e => setForm({ ...form, show_after_dark: e.target.checked })} /> Show After Dark in menus</label>
              </>
            )}
            <label className="flex items-center gap-2 text-sm mb-3"><input type="checkbox" checked={!!form.dark_theme} onChange={e => setForm({ ...form, dark_theme: e.target.checked })} /> Darker theme</label>
            <Field label="Parental PIN to save"><input className={inputCls} type="password" inputMode="numeric" value={pin} onChange={e => setPin(e.target.value)} /></Field>
            <button className={btnCls} onClick={saveCtl} disabled={!pin}>Save profile controls</button>
          </>
        )}
      </Section>
    </div>
  );
}
