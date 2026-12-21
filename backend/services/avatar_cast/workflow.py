"""The 10-step production casting workflow, persisted per production in the cast store.

 1 identify characters       (script_reader)            6 attach identity references (pinned sha256)
 2 analyse requirements       (+ director overrides)     7 assign voice and performance profiles
 3 search the 220 slots       (casting.recommend)        8 generation packets with the same identity refs
 4 recommend avatars                                     9 MAGNUS identity / voice / continuity checks
 5 director selects/approves  (manual or recommended)   10 save approved cast to the production (locked)
Each step records status, time, actor and detail in production['workflow']['steps'].
"""
import uuid

from . import casting as C
from . import identity as I
from . import integrations as X
from . import profile as P
from . import safeguards as G
from . import script_reader as R
from .store import now

STEPS = {1: 'identify_characters', 2: 'analyze_requirements', 3: 'search_database', 4: 'recommend',
         5: 'director_selection', 6: 'attach_identity_references', 7: 'assign_voice_and_performance',
         8: 'generation_packets', 9: 'magnus_checks', 10: 'save_cast'}
PRODUCTION_TYPES = ('film', 'tv_episode', 'micro_episode', 'anime', 'animation', 'short_film', 'feature', 'other')


class WorkflowError(ValueError):
    pass


def _mark(prod, n, status, actor, detail=None):
    prod['workflow']['steps'][str(n)] = {'name': STEPS[n], 'status': status, 'at': now(), 'by': actor, 'detail': detail or {}}
    prod['workflow']['current_step'] = n


def create(store, title, ptype='film', genre=None, actor='director'):
    if ptype not in PRODUCTION_TYPES:
        raise WorkflowError('production type must be one of %s' % ', '.join(PRODUCTION_TYPES))
    prod = {'id': 'PROD-' + uuid.uuid4().hex[:10], 'title': title, 'type': ptype, 'genre': genre, 'created_by': actor,
            'characters': [], 'recommendations': {}, 'shots': {}, 'workflow': {'steps': {}, 'current_step': 0}}
    return store.save_production(prod, actor)


def identify(store, pid, script_text=None, characters=None, actor='director'):
    prod = store.production(pid)
    found = R.read(script_text) if script_text else []
    for c in characters or []:          # explicit character list from the director (merged by name)
        key = c.get('character_id') or c['name'].upper().replace(' ', '_')
        ex = next((f for f in found if f['character_id'] == key), None)
        if ex:
            ex.update({k: v for k, v in c.items() if v is not None})
        else:
            found.append(dict({'character_id': key, 'dialogue': 'light', 'physical': [], 'emotional_range': [],
                               'content_flags': [], 'evidence': {}, 'evidence_lines': []}, **c))
    if not found:
        raise WorkflowError('no characters found; give a script or a character list')
    prod['characters'] = found
    _mark(prod, 1, 'done', actor, {'characters': [c['name'] for c in found]})
    return store.save_production(prod, actor)


def analyze(store, pid, overrides=None, actor='director'):
    """Fill each role's requirements. Age (or age_category) must be known before a role can be cast."""
    prod = store.production(pid)
    overrides = overrides or {}
    missing = []
    for c in prod['characters']:
        c.update({k: v for k, v in (overrides.get(c['character_id']) or {}).items() if v is not None})
        if c.get('age') is not None:
            c['age_category'] = G.age_category_for_age(c['age'])
        c.setdefault('genre', prod.get('genre'))
        c.setdefault('production_type', prod.get('type'))
        if not c.get('age_category'):
            missing.append(c['name'])
    _mark(prod, 2, 'needs_input' if missing else 'done', actor,
          {'age_unknown': missing} if missing else {'roles': len(prod['characters'])})
    return store.save_production(prod, actor)


def _cast_map(store, pid, except_char=None):
    return {a['avatar_id']: a['character_name'] for a in store.assignments(pid) if a['character_id'] != except_char
            and a['status'] in ('approved', 'locked', 'director_selected')}


def recommend(store, pid, top=5, actor='casting_ai'):
    prod = store.production(pid)
    avatars = store.avatars()
    recs, used = {}, {}
    for c in prod['characters']:
        if not c.get('age_category'):
            recs[c['character_id']] = {'error': 'age unknown; set age or age_category first'}
            continue
        cast = _cast_map(store, pid, except_char=c['character_id'])
        cast.update(used)
        r = C.recommend(avatars, c, cast, allow_multi_roles=bool(c.get('allow_multi_roles')), top=top)
        recs[c['character_id']] = r
        # Suggest distinct avatars across roles (no automatic reuse).
        if r['candidates'] and not c.get('allow_multi_roles'):
            used[r['candidates'][0]['avatar_id']] = c['name']
    prod['recommendations'] = recs
    _mark(prod, 3, 'done', actor, {'searched': len(avatars)})
    _mark(prod, 4, 'done', actor, {c: [x['avatar_id'] for x in r.get('candidates', [])] for c, r in recs.items()})
    return store.save_production(prod, actor)


def select(store, pid, character_id, avatar_id, actor='director', allow_multi_roles=False, approve=True):
    """Director's manual pick or approval of a recommendation. Safeguards and the no-reuse rule always apply."""
    prod = store.production(pid)
    c = next((x for x in prod['characters'] if x['character_id'] == character_id), None)
    if not c:
        raise WorkflowError('unknown character %s' % character_id)
    if allow_multi_roles:
        c['allow_multi_roles'] = True
    avatars = store.avatars()
    chk = C.manual_check(avatars, avatar_id, c, _cast_map(store, pid, except_char=character_id), allow_multi_roles=bool(c.get('allow_multi_roles')))
    if not chk['ok']:
        raise WorkflowError('cannot cast %s as %s: %s' % (avatar_id, c['name'], chk['reason']))
    sg = G.check_casting(avatars[avatar_id], c)
    doc = {'character_name': c['name'], 'production_title': prod['title'], 'role_type': c.get('role_type'),
           'emotional_range': c.get('emotional_range'), 'physical': c.get('physical'),
           'selected_by': actor, 'selection': 'manual' if avatar_id not in [x['avatar_id'] for x in (prod['recommendations'].get(character_id) or {}).get('candidates', [])] else 'recommended',
           'score': chk.get('score'), 'evidence': chk.get('evidence'), 'safeguard': sg}
    store.set_assignment(pid, character_id, avatar_id, 'approved' if approve else 'director_selected', doc, actor)
    sel = {a['character_id']: a['avatar_id'] for a in store.assignments(pid)}
    left = [x['name'] for x in prod['characters'] if x['character_id'] not in sel]
    _mark(prod, 5, 'done' if not left else 'in_progress', actor, {'cast': sel, 'uncast': left})
    return store.save_production(prod, actor)


def attach_references(store, pid, actor='system'):
    prod = store.production(pid)
    out = {}
    for a in store.assignments(pid):
        bad = store.verify_ref_files(a['avatar_id'])
        refs = [r for r in store.refs(a['avatar_id'], approved_only=True) if r['ref_id'] not in bad]
        a['identity_refs'] = [{'ref_id': r['ref_id'], 'kind': r['kind'], 'sha256': r['sha256'], 'variation': r['variation']} for r in refs]
        state = 'attached' if any(r['kind'] in ('face', 'body') for r in refs) else 'references_missing'
        a['identity_state'] = state
        store.set_assignment(pid, a['character_id'], a['avatar_id'], a['status'], _doc(a), actor)
        out[a['character_id']] = {'avatar_id': a['avatar_id'], 'state': state, 'refs': len(refs), 'changed_on_disk': bad}
    missing = [k for k, v in out.items() if v['state'] != 'attached']
    _mark(prod, 6, 'done' if not missing else 'needs_input', actor, {'characters': out, 'missing_references': missing})
    return store.save_production(prod, actor)


def assign_profiles(store, pid, actor='system'):
    prod = store.production(pid)
    avatars = store.avatars()
    out = {}
    for a in store.assignments(pid):
        doc = avatars[a['avatar_id']]
        c = next(x for x in prod['characters'] if x['character_id'] == a['character_id'])
        vp = (doc['to_fill'].get('voice_profile') or {}).get('value')
        a['voice_profile'] = vp
        a['performance_profile'] = {
            'role_emotion': c.get('emotional_range') or [], 'role_physical': c.get('physical') or [],
            'dialogue': c.get('dialogue'), 'avatar_tags': {g: sorted(t) for g, t in doc['derived']['tags'].items()},
            'avatar_emotional_range': (doc['to_fill'].get('emotional_range') or {}).get('value'),
            'avatar_movement': (doc['to_fill'].get('movement_capabilities') or {}).get('value'),
        }
        a['voice_state'] = 'assigned' if vp else 'voice_pending'
        store.set_assignment(pid, a['character_id'], a['avatar_id'], a['status'], _doc(a), actor)
        out[a['character_id']] = a['voice_state']
    _mark(prod, 7, 'done' if all(v == 'assigned' for v in out.values()) else 'needs_input', actor, out)
    return store.save_production(prod, actor)


def packets(store, pid, shots, actor='system'):
    """Step 8. Every shot packet carries the same identity references and the age metadata; unsafe shots are refused."""
    prod = store.production(pid)
    avatars = store.avatars()
    assigns = [a for a in store.assignments(pid) if a['status'] in ('approved', 'locked')]
    by_char = {a['character_id']: a for a in assigns}
    refs = {a['avatar_id']: store.refs(a['avatar_id'], approved_only=True) for a in assigns}
    made, refused = [], []
    for shot in shots:
        try:
            ids = [by_char[c]['avatar_id'] for c in shot.get('characters', [])]
        except KeyError as e:
            refused.append({'shot_id': shot.get('shot_id'), 'reasons': ['character %s not cast' % e.args[0]]})
            continue
        wardrobe_txt = {}
        for cid, var_id in (shot.get('wardrobe') or {}).items():
            aid = by_char[cid]['avatar_id']
            v = next((v for v in avatars[aid]['wardrobe_variations'] if v['id'] == var_id), None)
            wardrobe_txt[aid] = (v or {}).get('description') or var_id
        sg_shot = {'avatars': ids, 'prompt': shot.get('prompt'), 'direction': shot.get('direction'),
                   'dialogue': [{'avatar_id': by_char[d['character_id']]['avatar_id'], 'line': d.get('line', '')}
                                for d in (shot.get('dialogue') or []) if d.get('character_id') in by_char],
                   'wardrobe': wardrobe_txt, 'metadata': G.stamp(ids, avatars)}
        v = G.check_shot(sg_shot, avatars)
        if shot.get('purpose') != 'reference_creation':
            noref = [c for c in shot.get('characters', []) if not any(r['kind'] in ('face', 'body') for r in refs.get(by_char[c]['avatar_id'], []))]
            if noref:
                v = {'verdict': G.FAIL, 'reasons': v['reasons'] + ['no approved identity references for %s yet; generate a '
                     'reference_creation shot first and approve its frames' % ', '.join(noref)]}
        if v['verdict'] == G.FAIL:
            refused.append({'shot_id': shot.get('shot_id'), 'reasons': v['reasons']})
            continue
        pk = X.shot_packet(prod, shot, assigns, avatars, refs)
        pk['safeguard'] = v
        # reference_creation: MagaHuman builds the base identity from the avatar's fixed seed; the frames become
        # identity references only after a director approves them (store.approve_ref).
        pk['identity_mode'] = 'reference_creation' if shot.get('purpose') == 'reference_creation' else 'locked_references'
        prod['shots'][shot['shot_id']] = pk
        made.append(shot['shot_id'])
    _mark(prod, 8, 'done' if not refused else 'partly_refused', actor, {'packets': made, 'refused': refused})
    return store.save_production(prod, actor), refused


def verify_packet(store, packet):
    """Tamper check used by generation and editing: packet metadata must match the master database."""
    avatars = store.avatars()
    ids = [c['avatar_id'] for c in packet.get('characters', {}).values()]
    v = G.check_shot({'avatars': ids, 'prompt': packet.get('prompt'), 'metadata': packet.get('metadata'),
                      'dialogue': [{'line': d.get('line', '')} for d in packet.get('dialogue') or []]}, avatars)
    for cid, c in packet.get('characters', {}).items():
        d = avatars.get(c['avatar_id'])
        if d and c.get('age_category') != d['age_category']:
            v = {'verdict': G.FAIL, 'reasons': v.get('reasons', []) + ['character %s age_category changed in packet' % cid]}
    return v


def magnus(store, pid, outputs, actor='magnus'):
    """Step 9. outputs: [{'shot_id', 'character_id', 'frames': [image paths or arrays], 'audio': path or None}]."""
    prod = store.production(pid)
    assigns = {a['character_id']: a for a in store.assignments(pid)}
    gallery = I.Gallery(store, [a['avatar_id'] for a in assigns.values()])
    results = []
    for o in outputs:
        a = assigns.get(o['character_id'])
        if not a:
            results.append({'shot_id': o.get('shot_id'), 'character_id': o['character_id'], 'verdict': 'FAIL', 'reason': 'not cast'})
            continue
        r = {'shot_id': o.get('shot_id'), 'character_id': o['character_id'], 'avatar_id': a['avatar_id']}
        if o.get('frames'):
            seq = I.sequence_check(gallery, a['avatar_id'], o['frames'])
            r['identity'] = seq
            store.save_check(pid, a['avatar_id'], o.get('shot_id'), 'identity', seq['verdict'], seq)
        if o.get('audio'):
            vc = gallery.check_voice(a['avatar_id'], o['audio'])
            r['voice'] = vc
            store.save_check(pid, a['avatar_id'], o.get('shot_id'), 'voice', vc['verdict'], vc)
        vs = [x['verdict'] for x in (r.get('identity'), r.get('voice')) if x]
        r['verdict'] = 'FAIL' if 'FAIL' in vs else 'FLAG' if 'FLAG' in vs else 'UNVERIFIED' if (not vs or 'UNVERIFIED' in vs) else 'PASS'
        results.append(r)
    summary = {k: sum(1 for r in results if r['verdict'] == k) for k in ('PASS', 'FLAG', 'FAIL', 'UNVERIFIED')}
    _mark(prod, 9, 'done', actor, {'summary': summary, 'backend': I.backend(), 'thresholds': gallery.thresholds})
    store.save_production(prod, actor)
    return results


def save_cast(store, pid, actor='director', accept_flags=False):
    """Step 10. Locks the approved cast. Refused while any MAGNUS check FAILed (or FLAGged, unless the director accepts)."""
    prod = store.production(pid)
    assigns = store.assignments(pid)
    uncast = [c['name'] for c in prod['characters'] if c['character_id'] not in {a['character_id'] for a in assigns}]
    if uncast:
        raise WorkflowError('not cast yet: %s' % ', '.join(uncast))
    latest = {}
    for c in store.checks(pid):
        latest[(c['avatar_id'], c['shot_id'], c['kind'])] = c
    bad = [c for c in latest.values() if c['verdict'] == 'FAIL' or (c['verdict'] == 'FLAG' and not accept_flags)]
    if bad:
        raise WorkflowError('MAGNUS checks not cleared: %s' % ', '.join('%s %s %s' % (c['avatar_id'], c['shot_id'], c['verdict']) for c in bad))
    for a in assigns:
        a['locked_at'] = now()
        a['locked_by'] = actor
        store.set_assignment(pid, a['character_id'], a['avatar_id'], 'locked', _doc(a), actor)
    open_items = {a['character_id']: [x for x in (a.get('identity_state') != 'attached' and 'identity references missing',
                                                 a.get('voice_state') != 'assigned' and 'voice pending') if x] for a in assigns}
    _mark(prod, 10, 'done', actor, {'locked': {a['character_id']: a['avatar_id'] for a in assigns},
                                    'still_to_do': {k: v for k, v in open_items.items() if v}})
    return store.save_production(prod, actor)


def release(store, pid, character_id, actor='director'):
    store.clear_assignment(pid, character_id, actor)
    prod = store.production(pid)
    _mark(prod, 5, 'in_progress', actor, {'released': character_id})
    return store.save_production(prod, actor)


def _doc(a):
    return {k: v for k, v in a.items() if k not in ('production_id', 'character_id', 'avatar_id', 'status')}


def bible(store, pid):
    """Cinema Studios / CreatorOne runtime continuity bible 'characters' block for this production's locked cast."""
    avatars = store.avatars()
    out = {}
    for a in store.assignments(pid):
        refs = store.refs(a['avatar_id'], approved_only=True)
        voice = [r['path'] for r in refs if r['kind'] == 'voice']
        out[a['character_id']] = X.continuity_character(avatars[a['avatar_id']], {'name': a['character_name']}, refs, voice[0] if voice else None)
    return {'characters': out}
