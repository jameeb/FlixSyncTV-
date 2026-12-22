// Persistent Universe: characters (look, voice, personality, history), locations (lighting, palette) and lore.
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { useAuth } from '@/App';
import StudiosNav from './StudiosNav';
import { Field, Section, apiError, btnCls, btn2Cls, inputCls } from './ui';

const blankChar = { name: '', role: '', kind: 'human', description: '', voice_id: '', traits: '', status: 'active', cast_slot_id: '' };

export default function UniverseEditor() {
  const { api } = useAuth();
  const { uid } = useParams();
  const [u, setU] = useState(null);
  const [c, setC] = useState(blankChar);
  const [editing, setEditing] = useState(null);
  const [loc, setLoc] = useState({ name: '', lighting: '', palette: '', description: '' });
  const [lore, setLore] = useState('');

  const load = useCallback(() => { api.get(`/studios/universes/${uid}`).then(r => setU(r.data)).catch(e => apiError(e)); }, [api, uid]);
  useEffect(() => { load(); }, [load]);

  const saveChar = async () => {
    const body = { name: c.name, role: c.role, status: c.status, cast_slot_id: c.cast_slot_id || null,
      appearance: { kind: c.kind, description: c.description }, voice: { voice_id: c.voice_id },
      personality: { traits: c.traits.split(',').map(x => x.trim()).filter(Boolean) } };
    try {
      if (editing) await api.put(`/studios/universes/${uid}/characters/${editing}`, body);
      else await api.post(`/studios/universes/${uid}/characters`, body);
      setC(blankChar); setEditing(null); load();
    } catch (e) { apiError(e); }
  };
  const edit = (x) => {
    setEditing(x.id);
    setC({ name: x.name, role: x.role || '', kind: x.appearance?.kind || 'human', description: x.appearance?.description || '',
      voice_id: x.voice?.voice_id || '', traits: (x.personality?.traits || []).join(', '), status: x.status || 'active', cast_slot_id: x.cast_slot_id || '' });
  };
  const saveLoc = async () => {
    try {
      await api.post(`/studios/universes/${uid}/locations`, { name: loc.name, description: loc.description,
        lighting: { style: loc.lighting }, palette: loc.palette });
      setLoc({ name: '', lighting: '', palette: '', description: '' }); load();
    } catch (e) { apiError(e); }
  };
  const addLore = async () => { try { await api.post(`/studios/universes/${uid}/lore`, { text: lore }); setLore(''); load(); } catch (e) { apiError(e); } };

  if (!u) return <div className="min-h-screen bg-slate-950"><StudiosNav /></div>;
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <StudiosNav />
      <div className="p-6 max-w-6xl">
        <h1 className="text-2xl font-bold mb-1">{u.name}</h1>
        <p className="text-sm text-slate-400 mb-5">{u.productions.length} production(s) share these characters and places.</p>
        <div className="grid lg:grid-cols-2 gap-6">
          <Section title="Characters">
            {u.characters.map(x => (
              <div key={x.id} className="flex items-center justify-between rounded bg-white/5 px-3 py-2 mb-2 text-sm">
                <span><b>{x.name}</b> · {x.appearance?.kind || 'human'} · v{x.version} · {x.status || 'active'} · {(x.reference_asset_ids || []).length} reference(s)</span>
                <button className={btn2Cls} onClick={() => edit(x)}>Edit</button>
              </div>
            ))}
            <div className="grid grid-cols-2 gap-x-3 mt-3">
              <Field label="Name (as in the script)"><input className={inputCls} value={c.name} onChange={e => setC({ ...c, name: e.target.value })} /></Field>
              <Field label="Role"><input className={inputCls} value={c.role} onChange={e => setC({ ...c, role: e.target.value })} /></Field>
              <Field label="Kind"><select className={inputCls} value={c.kind} onChange={e => setC({ ...c, kind: e.target.value })}>
                {['human', 'kaiju', 'creature', 'robot'].map(k => <option key={k}>{k}</option>)}</select></Field>
              <Field label="Voice id"><input className={inputCls} value={c.voice_id} onChange={e => setC({ ...c, voice_id: e.target.value })} /></Field>
              <Field label="Cast slot (master cast)"><input className={inputCls} placeholder="ACTOR001" value={c.cast_slot_id} onChange={e => setC({ ...c, cast_slot_id: e.target.value })} /></Field>
              <Field label="Status"><select className={inputCls} value={c.status} onChange={e => setC({ ...c, status: e.target.value })}>
                {['active', 'deceased', 'departed'].map(k => <option key={k}>{k}</option>)}</select></Field>
            </div>
            <Field label="Look"><textarea className={inputCls} rows={2} value={c.description} onChange={e => setC({ ...c, description: e.target.value })} /></Field>
            <Field label="Personality traits (comma separated)"><input className={inputCls} value={c.traits} onChange={e => setC({ ...c, traits: e.target.value })} /></Field>
            <button className={btnCls} onClick={saveChar} disabled={!c.name}>{editing ? 'Save new version' : 'Add character'}</button>
          </Section>
          <div>
            <Section title="Locations">
              {u.locations.map(x => <div key={x.id} className="text-sm rounded bg-white/5 px-3 py-2 mb-2"><b>{x.name}</b> · {x.lighting?.style || 'no lighting set'} · {(x.reference_asset_ids || []).length} reference(s)</div>)}
              <div className="grid grid-cols-2 gap-x-3 mt-3">
                <Field label="Name (as in the scene heading)"><input className={inputCls} value={loc.name} onChange={e => setLoc({ ...loc, name: e.target.value })} /></Field>
                <Field label="Lighting"><input className={inputCls} value={loc.lighting} onChange={e => setLoc({ ...loc, lighting: e.target.value })} /></Field>
                <Field label="Palette"><input className={inputCls} value={loc.palette} onChange={e => setLoc({ ...loc, palette: e.target.value })} /></Field>
                <Field label="Description"><input className={inputCls} value={loc.description} onChange={e => setLoc({ ...loc, description: e.target.value })} /></Field>
              </div>
              <button className={btnCls} onClick={saveLoc} disabled={!loc.name}>Add location</button>
            </Section>
            <Section title="World history">
              {u.lore.map((l, i) => <p key={i} className="text-sm text-slate-300 mb-1">• {l.text}</p>)}
              <div className="flex gap-2 mt-2"><input className={inputCls} value={lore} onChange={e => setLore(e.target.value)} />
                <button className={btnCls} onClick={addLore} disabled={!lore}>Add</button></div>
            </Section>
          </div>
        </div>
      </div>
    </div>
  );
}
