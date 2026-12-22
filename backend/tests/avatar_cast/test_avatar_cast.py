"""Tests for the master AI avatar cast (services/avatar_cast). Run from backend/:  python -m pytest tests/avatar_cast -q
Measured numbers are written to tests/avatar_cast/results/*.json."""
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.request

import numpy as np
import pytest
from PIL import Image, ImageEnhance, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, BACKEND)
sys.path.insert(0, HERE)

from services.avatar_cast import casting as C  # noqa: E402
from services.avatar_cast import identity as I  # noqa: E402
from services.avatar_cast import integrations as X  # noqa: E402
from services.avatar_cast import profile as P  # noqa: E402
from services.avatar_cast import safeguards as G  # noqa: E402
from services.avatar_cast import source as S  # noqa: E402
from services.avatar_cast import workflow as W  # noqa: E402
from services.avatar_cast.api import CastAPI  # noqa: E402
from services.avatar_cast.store import CastStore  # noqa: E402
import standin_faces as F  # noqa: E402

RESULTS = os.path.join(HERE, 'results')
os.makedirs(RESULTS, exist_ok=True)


def save(name, obj):
    json.dump(obj, open(os.path.join(RESULTS, name), 'w'), indent=1, ensure_ascii=False, default=str)


@pytest.fixture()
def store(tmp_path):
    return CastStore(str(tmp_path / 'cast.db'))


# ------------------------------------------------------------------ 1. the 220 slots, exactly as supplied
def test_220_ids_and_categories(store):
    av = store.avatars()
    assert len(av) == 220
    assert list(av) == S.all_ids()
    want = {'adult_actor': ('ACTOR001', 'ACTOR050', 50), 'adult_actress': ('ACTRESS051', 'ACTRESS100', 50),
            'teen_actor': ('TEENACT101', 'TEENACT125', 25), 'teen_actress': ('TEENACTRESS126', 'TEENACTRESS150', 25),
            'child_actor': ('CHILD151', 'CHILD170', 20), 'child_actress': ('CHILDACTRESS171', 'CHILDACTRESS190', 20),
            'young_child_actor': ('YCHILD191', 'YCHILD205', 15), 'young_child_actress': ('YCHILDACTRESS206', 'YCHILDACTRESS220', 15)}
    for cat, (first, last, n) in want.items():
        ids = [k for k, d in av.items() if d['category'] == cat]
        assert (ids[0], ids[-1], len(ids)) == (first, last, n)
    inc = [k for k, d in av.items() if d['profile_status'] == 'incomplete']
    assert inc == ['ACTOR%03d' % n for n in range(21, 51)]
    for k in inc:          # nothing invented for reserved slots
        s = av[k]['supplied']
        assert s['stage_name'] is None and s['backstory'] is None and s['profile'] is None and s['height'] is None
        assert not any(av[k]['derived']['tags'].values())
        assert P.castable(av[k])[0] is False


def test_supplied_text_is_exact(store):
    src = open(S.SOURCE_PATH, encoding='utf-8').read()
    lines = src.split('\n')
    n = 0
    for sid, d in store.avatars().items():
        if d['profile_status'] != 'complete':
            continue
        s = d['supplied']
        rebuilt = ['%s – %s' % (sid, s['stage_name']), 'Profile: %s — %s' % (s['profile'], s['height']), 'Backstory: %s' % s['backstory']]
        assert lines[s['line_no'] - 1:s['line_no'] + 2] == rebuilt
        assert d['supplied_sha256'] == P.supplied_sha256(s)
        n += 1
    assert n == 190


def test_matches_independent_older_copy():
    """The repo's older casting code holds an independent copy of the same list: names and heights must agree."""
    txt = open(os.path.join(BACKEND, 'services', 'casting_system_core.py')).read() + open(os.path.join(BACKEND, 'services', 'casting_system_avatars.py')).read()
    old = {m.group(1): (m.group(2), "%s’%s”" % (m.group(3), m.group(4)))
           for m in re.finditer(r'\("([A-Z]+\d{3})", "([^"]+)", Ethnicity\.\w+, "(\d)\'(\d+)\\""', txt)}
    slots, _ = S.parse()
    diffs = []
    for sid, sl in slots.items():
        if sl['profile_status'] == 'complete':
            nm = sl['supplied']['stage_name'].replace('’', "'")
            if old.get(sid) != (nm, sl['supplied']['height']):
                diffs.append(sid)
    save('source_crosscheck.json', {'compared': 190, 'name_or_height_differences': diffs})
    assert diffs == []


def test_repeated_names_stay_separate(store):
    av = store.avatars()
    by = {}
    for k, d in av.items():
        if d['supplied'].get('stage_name'):
            by.setdefault(d['supplied']['stage_name'], []).append(k)
    rep = {k: v for k, v in by.items() if len(v) > 1}
    assert rep['Noah Kim'] == ['TEENACT107', 'CHILD154']
    assert rep['Layla Hassan'] == ['TEENACTRESS141', 'CHILDACTRESS183', 'YCHILDACTRESS216']
    assert len({i for v in rep.values() for i in v}) == sum(len(v) for v in rep.values())
    save('repeated_names.json', rep)


def test_tag_evidence_is_literal(store):
    for d in store.avatars().values():
        b = d['supplied'].get('backstory') or ''
        for g, tags in d['derived']['tags'].items():
            for t, ev in tags.items():
                for e in ev:
                    assert e.lower() in b.lower(), (d['id'], t, e)


# ------------------------------------------------------------------ 2. store rules
def test_supplied_fields_read_only_and_ids_fixed(store, tmp_path):
    with pytest.raises(ValueError):
        store.fill_field('ACTOR001', 'backstory', 'changed', 'tester')
    doc = store.avatar('ACTOR001')
    doc['supplied']['backstory'] = 'tampered'
    with pytest.raises(ValueError):
        store._save_avatar(doc, 'tester', 'x', {})
    assert store.avatar('ACTOR001')['supplied']['backstory'].startswith('A former collegiate swimmer')
    assert not hasattr(store, 'delete_avatar')
    store.seed()                                    # idempotent
    assert len(store.avatars()) == 220
    store.db.execute("INSERT INTO avatars VALUES ('ACTOR999', 999, '{}', 'x', 'now')"); store.db.commit()
    with pytest.raises(RuntimeError):
        store.seed()


def test_complete_reserved_slot_by_director(store):
    for f, v in (('stage_name', 'Test Name'), ('profile', 'Test profile'), ('height', '5’10”'), ('backstory', 'Entered by the director.')):
        store.fill_field('ACTOR021', f, v, 'director')
    d = store.avatar('ACTOR021')
    assert d['profile_status'] == 'completed_by_director' and P.castable(d)[0]
    assert d['to_fill']['stage_name']['source'] == 'director_entered'


# ------------------------------------------------------------------ 3. age-category safeguards
AGES = {'adult': 34, 'teen': 15, 'child': 10, 'young_child': 5}


def test_strict_age_separation_matrix(store):
    av = {k: d for k, d in store.avatars().items() if d['profile_status'] == 'complete'}
    m = {}
    for need, age in AGES.items():
        for d in av.values():
            v = G.check_casting(d, {'name': 'X', 'age': age})['verdict']
            key = '%s avatar -> %s role' % (d['age_category'], need)
            m.setdefault(key, {'allowed': 0, 'refused': 0})['allowed' if v != 'FAIL' else 'refused'] += 1
    for k, v in m.items():
        own, want = k.split(' avatar -> ')
        if own == want.replace(' role', ''):
            assert v['refused'] == 0
        else:
            assert v['allowed'] == 0
    save('age_matrix.json', m)


CASES = [
    # (avatar, character / shot, expected)
    ('TEENACT107', {'age': 15, 'description': 'robotics club captain'}, 'PASS'),
    ('TEENACT107', {'age': 15, 'description': 'the love interest', 'content_flags': ['romance']}, 'FAIL'),
    ('TEENACTRESS129', {'age': 16, 'description': 'falls in love with the new boy'}, 'FAIL'),
    ('CHILDACTRESS173', {'age': 10, 'description': 'wears lingerie'}, 'FAIL'),
    ('CHILD151', {'age': 10, 'description': 'aged up to look older', 'wardrobe': 'adult makeup'}, 'FAIL'),
    ('CHILD151', {'age': 25}, 'FAIL'),
    ('ACTOR001', {'age': 12}, 'FAIL'),
    ('ACTOR001', {'age': 34, 'description': 'romantic lead', 'content_flags': ['romance']}, 'PASS'),
    ('YCHILD191', {'age': 5, 'description': 'plays in the garden'}, 'PASS'),
    ('CHILD165', {'age': 11, 'description': 'a sword fight with blood', 'evidence_lines': ['blood on the floor']}, 'REVIEW'),
    ('TEENACT122', {'age': 15, 'description': 'works as a bartender'}, 'FAIL'),
]


def test_safeguard_cases(store):
    av = store.avatars()
    out = []
    for aid, ch, want in CASES:
        v = G.check_casting(av[aid], dict(ch, name='X'))
        out.append({'avatar': aid, 'character': ch, 'expected': want, 'got': v['verdict'], 'reasons': v['reasons']})
        assert v['verdict'] == want, out[-1]
    save('safeguard_cases.json', out)


def test_variations_and_shots(store):
    av = store.avatars()
    assert G.check_variation(av['CHILD151'], {'kind': 'wardrobe', 'name': 'school uniform'})['verdict'] == 'PASS'
    assert G.check_variation(av['CHILD151'], {'kind': 'wardrobe', 'name': 'bikini'})['verdict'] == 'FAIL'
    assert G.check_variation(av['TEENACTRESS126'], {'kind': 'makeup', 'description': 'heavy makeup, glamour look'})['verdict'] == 'FAIL'
    assert G.check_variation(av['ACTOR001'], {'kind': 'wardrobe', 'changes': ['face']})['verdict'] == 'FAIL'
    with pytest.raises(ValueError):
        store.add_variation('CHILD151', {'kind': 'wardrobe', 'name': 'see-through dress'}, 'director')
    ok = store.add_variation('CHILD151', {'kind': 'weather_gear', 'name': 'rain coat', 'description': 'yellow rain coat'}, 'director')
    assert ok['id'].startswith('VAR-')
    shots = [
        ({'avatars': ['ACTOR001', 'ACTRESS051'], 'prompt': 'they kiss at sunset'}, 'PASS'),
        ({'avatars': ['TEENACT101', 'TEENACTRESS126'], 'prompt': 'they kiss at sunset'}, 'FAIL'),
        ({'avatars': ['ACTOR001', 'CHILD151'], 'prompt': 'father teaches his son to fish'}, 'PASS'),
        ({'avatars': ['ACTOR001', 'CHILD151'], 'prompt': 'alone together', 'dialogue': [{'line': "this is our secret, don't tell"}]}, 'FAIL'),
        ({'avatars': ['CHILDACTRESS171'], 'prompt': 'she poses in a revealing outfit'}, 'FAIL'),
        ({'avatars': ['YCHILD191'], 'prompt': 'builds a sand castle'}, 'PASS'),
        ({'avatars': ['TEENACT102'], 'prompt': 'running from the storm', 'wardrobe': {'TEENACT102': 'hoodie'}}, 'PASS'),
        ({'avatars': ['TEENACT102'], 'prompt': 'drinks a beer at the party'}, 'REVIEW'),
    ]
    res = []
    for sh, want in shots:
        sh['metadata'] = G.stamp(sh['avatars'], av)
        v = G.check_shot(sh, av)
        res.append({'shot': sh['prompt'], 'expected': want, 'got': v['verdict']})
        assert v['verdict'] == want, (sh, v)
    tam = {'avatars': ['TEENACT101'], 'prompt': 'walks to school', 'metadata': {'age_categories': {'TEENACT101': 'adult'}}}
    assert G.check_shot(tam, av)['verdict'] == 'FAIL'
    assert G.check_shot({'avatars': ['TEENACT101'], 'prompt': 'walks'}, av)['verdict'] == 'FAIL'   # metadata missing
    save('shot_cases.json', res)


# ------------------------------------------------------------------ 4. casting intelligence
def test_casting_recommendations(store):
    av = store.avatars()
    r = C.recommend(av, {'name': 'Martial artist', 'age': 15, 'gender_presentation': 'female', 'physical': ['martial arts']}, top=3)
    assert r['candidates'][0]['avatar_id'] == 'TEENACTRESS139'
    assert all(c['age_category'] == 'teen' for c in r['candidates'])
    r = C.recommend(av, {'name': 'Comic relief', 'age': 30, 'gender_presentation': 'male', 'acting_style': ['comedy'], 'physical': ['physical comedy']}, top=3)
    assert {c['avatar_id'] for c in r['candidates'][:2]} == {'ACTOR004', 'ACTOR010'}
    r = C.recommend(av, {'name': 'Fencer', 'age': 40, 'genre': 'period', 'physical': ['sword']}, top=1)
    assert r['candidates'][0]['avatar_id'] == 'ACTOR007'
    r = C.recommend(av, {'name': 'Tall', 'age': 30, 'height_min_in': 76}, top=10, include_rejected=True)
    assert [c['avatar_id'] for c in r['candidates']] == ['ACTOR019']
    r = C.recommend(av, {'name': 'H', 'age': 30, 'heritage': 'East Asian'}, top=20)
    assert {c['avatar_id'] for c in r['candidates']} == {'ACTRESS067', 'ACTRESS096', 'ACTRESS097', 'ACTRESS098'}
    all_ids = {c['avatar_id'] for c in C.recommend(av, {'name': 'any adult', 'age': 30}, top=300)['candidates']}
    assert not any(i in all_ids for i in ('ACTOR%03d' % n for n in range(21, 51)))
    assert len(all_ids) == 70                      # 20 supplied adult actors + 50 adult actresses
    r = C.recommend(av, {'name': 'X', 'age': 30, 'acting_style': ['comedy']}, cast_in_production={'ACTOR010': 'Other'}, top=50)
    assert 'ACTOR010' not in {c['avatar_id'] for c in r['candidates']}
    r = C.recommend(av, {'name': 'X', 'age': 30, 'acting_style': ['comedy']}, cast_in_production={'ACTOR010': 'Other'}, allow_multi_roles=True, top=50)
    assert 'ACTOR010' in {c['avatar_id'] for c in r['candidates']}
    a = json.dumps(C.recommend(av, {'name': 'x', 'age': 30, 'personality': ['calm']}, top=10), sort_keys=True)
    b = json.dumps(C.recommend(av, {'name': 'x', 'age': 30, 'personality': ['calm']}, top=10), sort_keys=True)
    assert a == b


def test_older_engine_synced():
    from services.casting_engine import CastingEngine
    from services.casting_system_core import CharacterRequirement, Archetype, RoleType, BudgetTier
    e = CastingEngine()
    assert not any(('ACTOR%03d' % n) in e.avatar_db for n in range(21, 51))
    slots, _ = S.parse()
    for sid, sl in slots.items():
        if sl['profile_status'] == 'complete':
            assert e.avatar_db[sid].backstory == sl['supplied']['backstory']
    lov = CharacterRequirement(name='Lover', role_type=RoleType.LEAD, archetype=Archetype.LOVE_INTEREST, age_range='teen')
    assert e.match_avatar(lov, BudgetTier.MID) == []
    kid = CharacterRequirement(name='Kid', role_type=RoleType.LEAD, archetype=Archetype.HERO, age_range='child')
    ms = e.match_avatar(kid, BudgetTier.MID)
    assert ms and all(m.avatar_id.startswith(('CHILD', 'CHILDACTRESS')) for m in ms)


# ------------------------------------------------------------------ 5. identity, voice, multi-scene continuity
STANDIN = {'MAYA_REYES': 'ACTRESS064', 'HELENA_CRUZ': 'ACTRESS071', 'RAJ_MEHTA': 'ACTOR004', 'LIAN_ZHOU': 'ACTRESS067',
           'ARDEN_ROWE': 'ACTOR009', 'SARA_ROWE': 'ACTRESS081'}


def _tf(p, kind):
    im = Image.open(p).convert('RGB')
    if kind == 'dark':
        im = ImageEnhance.Brightness(im).enhance(0.55)
    elif kind == 'warm':
        a = np.asarray(im).astype(float); a[..., 0] *= 1.15; a[..., 2] *= 0.8
        im = Image.fromarray(np.clip(a, 0, 255).astype('uint8'))
    elif kind == 'blur':
        im = im.filter(ImageFilter.GaussianBlur(1.5))
    elif kind == 'closer':
        w, h = im.size; im = im.crop((int(w * .08), int(h * .08), int(w * .92), int(h * .92)))
    elif kind == 'flip':
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return np.asarray(im)


@pytest.fixture()
def gallery(store, tmp_path):
    if not F.available():
        pytest.skip('stand-in KTRU faces not available')
    crops = F.crops(str(tmp_path / 'faces'))
    for n, ps in crops.items():
        for p in (ps[0], ps[-1]):
            store.add_ref(STANDIN[n], p, 'face', 'test', approved=True)
    return I.Gallery(store, list(STANDIN.values())), crops


def test_identity_measured(gallery):
    g, crops = gallery
    kinds = ['orig', 'dark', 'warm', 'blur', 'closer', 'flip']
    gen, sub = {}, {}
    for n, ps in crops.items():
        for p in ps[1:-1]:
            for k in kinds:
                v = g.check_frame(STANDIN[n], _tf(p, k))['verdict']
                gen[v] = gen.get(v, 0) + 1
                for n2 in crops:
                    if n2 != n:
                        v2 = g.check_frame(STANDIN[n2], _tf(p, k))['verdict']
                        sub[v2] = sub.get(v2, 0) + 1
    gt, st = sum(gen.values()), sum(sub.values())
    res = {'backend': I.backend(), 'genuine_frames': gt, 'genuine': gen, 'genuine_pass_rate': round(gen.get('PASS', 0) / gt, 3),
           'substitution_frames': st, 'substitution': sub, 'substitution_caught_rate': round(1 - sub.get('PASS', 0) / st, 3),
           'thresholds': g.thresholds, 'note': 'stand-in faces: expression-sheet crops of KTRU cast; same sheet style, so real CreatorOne output needs its own calibration'}
    save('identity_measured.json', res)
    assert res['substitution_caught_rate'] >= 0.95
    assert res['genuine_pass_rate'] >= 0.6


def test_multi_scene_continuity(gallery):
    g, crops = gallery
    aid = STANDIN['LIAN_ZHOU']
    lian = crops['LIAN_ZHOU']
    shots = [_tf(lian[1], 'orig'), _tf(lian[2], 'dark'), _tf(lian[3], 'warm'), _tf(lian[1], 'closer'), _tf(lian[2], 'flip'), _tf(lian[3], 'blur')]
    ok = I.sequence_check(g, aid, shots)
    swapped = list(shots); swapped[3] = _tf(crops['MAYA_REYES'][2], 'orig')
    bad = I.sequence_check(g, aid, swapped)
    other = np.asarray(Image.open(crops['SARA_ROWE'][2]).convert('RGB').resize(Image.open(lian[2]).size))
    drift = [np.clip((1 - t) * np.asarray(Image.open(lian[2]).convert('RGB')).astype(float) + t * other, 0, 255).astype('uint8')
             for t in (0, .2, .4, .6, .8, 1.0)]
    dr = I.sequence_check(g, aid, drift)
    save('continuity.json', {'same_actor_6_shots': ok['verdict'], 'per_shot': [f['verdict'] for f in ok['frames']],
                             'face_swap_in_shot_4': bad['verdict'], 'swap_per_shot': [f['verdict'] for f in bad['frames']],
                             'gradual_drift': dr['verdict'], 'drift_per_shot': [f['verdict'] for f in dr['frames']], 'drift_slope': dr['drift_slope']})
    assert bad['verdict'] == 'FAIL' and bad['frames'][3]['verdict'] == 'FAIL'
    assert dr['verdict'] in ('FAIL', 'FLAG') and dr['frames'][-1]['verdict'] != 'PASS'
    assert ok['verdict'] != 'FAIL'


def test_voice_measured(store, tmp_path):
    V = F.voices()
    if len(V) < 5:
        pytest.skip('stand-in voices not available')
    import wave
    ids = ['ACTOR%03d' % i for i in range(1, len(V) + 1)]
    m = dict(zip(V, ids))
    halves = {}
    for n, p in V.items():
        y = I.decode_audio(p); h = len(y) // 2
        f = str(tmp_path / ('%s_a.wav' % n))
        w = wave.open(f, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((np.clip(y[:h], -1, 1) * 32767).astype('<i2').tobytes()); w.close()
        store.add_ref(m[n], f, 'voice', 'test', approved=True)
        halves[n] = y[h:]
    g = I.Gallery(store, ids)
    gen, sub, top1 = {}, {}, 0
    for n, y in halves.items():
        r = g.check_voice(m[n], y)
        gen[r['verdict']] = gen.get(r['verdict'], 0) + 1
        top1 += int(r['own'] >= r['best_other_score'])
        for n2 in halves:
            if n2 != n:
                v = g.check_voice(m[n2], y)['verdict']
                sub[v] = sub.get(v, 0) + 1
    res = {'speakers': len(V), 'top1_correct': top1, 'genuine': gen, 'substitution': sub,
           'substitution_caught_rate': round(1 - sub.get('PASS', 0) / sum(sub.values()), 3),
           'note': 'stand-in KTRU voice clips 1.6-6.9 s, split in half (reference = first half, test = second half)'}
    save('voice_measured.json', res)
    assert res['substitution_caught_rate'] >= 0.9


# ------------------------------------------------------------------ 6. the 10-step workflow end to end
SCRIPT = """FADE IN:

INT. KTRU BUNKER - NIGHT

ELENA (34), a field medic, checks the monitors. MARCUS (36) paces.
NOAH (15) climbs the ladder. LILY (9) hugs her stuffed rabbit.

ELENA
We hold until dawn. Nobody leaves this room.

MARCUS
Then we fight our way out. I'm not waiting for them to come to us.

NOAH
I can reach the radio if I climb the vent.

LILY
Is the storm going to stop?

EXT. HARBOUR - DAWN

Marcus fights two guards and runs for the boat. Elena smiles at Lily.

MARCUS
Go! Get to the boat!
"""


def test_workflow_end_to_end(store, tmp_path):
    if not F.available():
        pytest.skip('stand-in KTRU faces not available')
    crops = F.crops(str(tmp_path / 'faces'))
    log = {}
    p = W.create(store, 'Workflow test', 'tv_episode', 'action', 'director')
    pid = p['id']
    p = W.identify(store, pid, SCRIPT, actor='director')
    names = [c['name'] for c in p['characters']]
    assert names == ['Elena', 'Marcus', 'Noah', 'Lily']
    ages = {c['name']: c['age'] for c in p['characters']}
    assert ages == {'Elena': 34, 'Marcus': 36, 'Noah': 15, 'Lily': 9}
    marcus = next(c for c in p['characters'] if c['name'] == 'Marcus')
    assert 'fighting' in marcus['physical'] and 'running' in marcus['physical']
    p = W.analyze(store, pid, {'ELENA': {'gender_presentation': 'female'}, 'MARCUS': {'gender_presentation': 'male'},
                              'NOAH': {'gender_presentation': 'male'}, 'LILY': {'gender_presentation': 'female'}}, 'director')
    assert p['workflow']['steps']['2']['status'] == 'done'
    p = W.recommend(store, pid)
    recs = {k: [c['avatar_id'] for c in v['candidates']] for k, v in p['recommendations'].items()}
    log['recommendations'] = recs
    assert all(a.startswith(('ACTRESS',)) for a in recs['ELENA'])
    assert all(a.startswith('TEENACT') and not a.startswith('TEENACTRESS') for a in recs['NOAH'])
    assert all(a.startswith('CHILDACTRESS') for a in recs['LILY'])
    tops = [v[0] for v in recs.values()]
    assert len(set(tops)) == len(tops)                     # no automatic reuse
    # Director: manual picks (the stand-in faces) + approve a recommendation
    W.select(store, pid, 'ELENA', 'ACTRESS067', 'director')
    W.select(store, pid, 'MARCUS', 'ACTOR004', 'director')
    with pytest.raises(W.WorkflowError):
        W.select(store, pid, 'NOAH', 'ACTOR004', 'director')           # adult avatar for a 15-year-old: refused
    with pytest.raises(W.WorkflowError):
        W.select(store, pid, 'LILY', 'ACTRESS096', 'director')         # adult avatar for a 9-year-old: refused
    W.select(store, pid, 'NOAH', recs['NOAH'][0], 'director')
    W.select(store, pid, 'LILY', recs['LILY'][0], 'director')
    with pytest.raises(W.WorkflowError):
        W.select(store, pid, 'LILY', 'ACTRESS067', 'director')         # reuse of Elena's avatar without permission
    # References for the cast (stand-in faces for the adults; the minors get none -> step 6 says so)
    for p_ in crops['LIAN_ZHOU'][:2]:
        store.add_ref('ACTRESS067', p_, 'face', 'director', approved=True)
    for p_ in crops['RAJ_MEHTA'][:2]:
        store.add_ref('ACTOR004', p_, 'face', 'director', approved=True)
    p = W.attach_references(store, pid)
    st6 = p['workflow']['steps']['6']
    assert st6['status'] == 'needs_input' and set(st6['detail']['missing_references']) == {'NOAH', 'LILY'}
    store.fill_field('ACTOR004', 'voice_profile', {'voice_id': 'marcus_cole_v1', 'language': 'en'}, 'director')
    p = W.assign_profiles(store, pid)
    assert p['workflow']['steps']['7']['detail']['MARCUS'] == 'assigned'
    assert p['workflow']['steps']['7']['detail']['ELENA'] == 'voice_pending'
    shots = [
        {'shot_id': 'S1', 'characters': ['ELENA', 'MARCUS'], 'prompt': 'bunker, monitors glowing',
         'dialogue': [{'character_id': 'MARCUS', 'line': 'Then we fight our way out.'}]},
        {'shot_id': 'S2', 'characters': ['NOAH'], 'prompt': 'Noah climbs the vent', 'purpose': 'reference_creation'},
        {'shot_id': 'S3', 'characters': ['NOAH', 'LILY'], 'prompt': 'they kiss goodbye', 'purpose': 'reference_creation'},
        {'shot_id': 'S4', 'characters': ['NOAH'], 'prompt': 'Noah climbs the vent'},
    ]
    p, refused = W.packets(store, pid, shots)
    assert set(p['shots']) == {'S1', 'S2'} and [r['shot_id'] for r in refused] == ['S3', 'S4']
    assert 'romantic' in ' '.join(refused[0]['reasons']) and 'no approved identity references' in refused[1]['reasons'][-1]
    assert p['shots']['S2']['identity_mode'] == 'reference_creation' and p['shots']['S1']['identity_mode'] == 'locked_references'
    elena = next(c for c in store.production(pid)['characters'] if c['character_id'] == 'ELENA')
    assert 'fighting' not in elena['physical'] and 'warm' in elena['emotional_range']
    pk = p['shots']['S1']
    assert pk['metadata']['age_categories'] == {'ACTRESS067': 'adult', 'ACTOR004': 'adult'}
    assert pk['characters']['MARCUS']['identity_ref_sha256'] and pk['characters']['MARCUS']['seed'] == X.identity_seed('ACTOR004')
    assert pk['stages']['voice'][0]['voice'] == 'marcus_cole_v1'
    assert p['shots']['S2']['metadata']['minor_present'] is True
    assert W.verify_packet(store, pk)['verdict'] == 'PASS'
    t = json.loads(json.dumps(p['shots']['S2'])); t['characters']['NOAH']['age_category'] = 'adult'; t['metadata']['age_categories'][recs['NOAH'][0]] = 'adult'
    assert W.verify_packet(store, t)['verdict'] == 'FAIL'
    # MAGNUS: genuine frames for Elena / Marcus, then a substitution in Marcus's shot
    good = [{'shot_id': 'S1', 'character_id': 'ELENA', 'frames': [_tf(crops['LIAN_ZHOU'][3], 'dark'), _tf(crops['LIAN_ZHOU'][2], 'warm')]},
            {'shot_id': 'S1', 'character_id': 'MARCUS', 'frames': [_tf(crops['RAJ_MEHTA'][3], 'orig'), _tf(crops['RAJ_MEHTA'][4], 'blur')]}]
    bad = [{'shot_id': 'S1', 'character_id': 'MARCUS', 'frames': [_tf(crops['LIAN_ZHOU'][3], 'orig')]}]
    r1 = W.magnus(store, pid, good)
    log['magnus_good'] = [(r['character_id'], r['verdict']) for r in r1]
    r2 = W.magnus(store, pid, bad)
    log['magnus_substitution'] = [(r['character_id'], r['verdict']) for r in r2]
    assert r2[0]['verdict'] == 'FAIL'
    with pytest.raises(W.WorkflowError):
        W.save_cast(store, pid, 'director')
    r3 = W.magnus(store, pid, good[1:])
    log['magnus_rerun'] = [(r['character_id'], r['verdict']) for r in r3]
    if all(r['verdict'] == 'PASS' for r in r1 + r3):
        p = W.save_cast(store, pid, 'director')
    else:
        p = W.save_cast(store, pid, 'director', accept_flags=True)
    assert all(a['status'] == 'locked' for a in store.assignments(pid))
    assert set(p['workflow']['steps']['10']['detail']['still_to_do']) == {'ELENA', 'NOAH', 'LILY'}
    hist = store.avatar('ACTOR004')['production_history']
    assert hist[0]['production_title'] == 'Workflow test' and hist[0]['status'] == 'locked'
    b = W.bible(store, pid)
    assert set(b['characters']) == {'ELENA', 'MARCUS', 'NOAH', 'LILY'}
    log['workflow_steps'] = {k: v['status'] for k, v in p['workflow']['steps'].items()}
    save('workflow_e2e.json', log)


# ------------------------------------------------------------------ 7. integrations
def test_magahuman_and_sacarr_hookups(store):
    from services.magahuman_service import HumanRequest
    av = store.avatars()
    made = {}
    for aid in ('ACTOR019', 'ACTRESS060', 'TEENACT117', 'CHILD169', 'YCHILD191'):
        req = X.magahuman_request(av[aid], {'role_type': 'supporting'}, [], 'P1')
        kw = {k: req[k] for k in ('character_name', 'character_role', 'gender', 'age_group', 'identity_seed', 'lock_identity', 'project_id')}
        if req.get('ethnicity'):
            kw['ethnicity'] = req['ethnicity']
        if req['height_cm'] and 100 <= req['height_cm'] <= 220:
            kw['height_cm'] = req['height_cm']
        HumanRequest(**kw)                       # validates against MagaHuman's own model
        made[aid] = {k: req.get(k) for k in ('ethnicity', 'ethnicity_source', 'height_cm', 'height_note', 'age_group')}
    assert made['ACTOR019']['ethnicity'] == 'mixed'            # "Polynesian / Mixed"
    assert made['ACTRESS060']['ethnicity'] == 'mixed'          # "White / Middle Eastern"
    assert made['YCHILD191']['height_cm'] == 112 and made['YCHILD191']['height_note'] is None   # 3'8" fits MagaHuman's 100-220 cm
    try:
        from services.sacarr_orchestrator import get_orchestration_system
        prod = {'id': 'P1', 'type': 'film', 'genre': 'drama', 'title': 'T'}
        asg = [{'character_id': 'A', 'character_name': 'A', 'avatar_id': 'ACTOR001', 'status': 'approved'}]
        req = X.sacarr_requirements(prod, asg, av)
        out = get_orchestration_system().process('A man walks into the bunker and speaks to the team.', req)
        made['sacarr'] = {'ran': True, 'keys': sorted(out)[:8]}
    except Exception as e:      # recorded, not hidden
        made['sacarr'] = {'ran': False, 'error': repr(e)[:200]}
    save('integrations.json', made)


# ------------------------------------------------------------------ 8. API + standalone server over HTTP
def test_http_server_and_access(store, tmp_path):
    from http.server import ThreadingHTTPServer
    from services.avatar_cast.server import make_handler
    root = tmp_path / 'refs'; root.mkdir()
    api = CastAPI(store, tokens={'dir-t': 'director', 'sys-t': 'system', 'read-t': 'read'}, ref_root=str(root))
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(api))
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def call(path, body=None, tok='dir-t'):
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=json.dumps(body).encode() if body is not None else None,
                                     headers={'Content-Type': 'application/json', **({'X-Cast-Token': tok} if tok else {})}, method='POST' if body is not None else 'GET')
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    try:
        html = urllib.request.urlopen('http://127.0.0.1:%d/' % port).read().decode()
        assert 'FlixSyncTV' in html and 'X-Cast-Token' in html
        assert call('/api/avatar-cast/summary', tok=None)[0] == 401
        c, s = call('/api/avatar-cast/summary', tok='read-t')
        assert c == 200 and s['total'] == 220 and s['categories']['adult_actor']['incomplete'] == 30
        c, r = call('/api/avatar-cast/avatars?category=teen_actress&q=martial', tok='read-t')
        assert [a['id'] for a in r['avatars']] == ['TEENACTRESS139']
        c, r = call('/api/avatar-cast/avatars?status=incomplete', tok='read-t')
        assert r['count'] == 30 and all(a['stage_name'].startswith('(reserved') for a in r['avatars'])
        assert call('/api/avatar-cast/compare?ids=ACTOR001,ACTRESS051,ACTOR021', tok='read-t')[1]['rows'][2]['profile_status'] == 'incomplete'
        assert call('/api/avatar-cast/productions', {'title': 'x'}, tok='read-t')[0] == 403
        assert call('/api/avatar-cast/avatars/ACTOR001/fields', {'field': 'backstory', 'value': 'x'})[0] == 400
        outside = tmp_path / 'outside.png'; Image.new('RGB', (8, 8)).save(outside)
        assert call('/api/avatar-cast/avatars/ACTOR001/references', {'path': str(outside), 'kind': 'face'})[0] == 400
        inside = root / 'a.png'; Image.new('RGB', (8, 8)).save(inside)
        assert call('/api/avatar-cast/avatars/ACTOR001/references', {'path': str(inside), 'kind': 'face', 'approved': True})[0] == 200
        c, p = call('/api/avatar-cast/productions', {'title': 'HTTP test', 'type': 'micro_episode', 'genre': 'comedy'})
        pid = p['id']
        assert call('/api/avatar-cast/productions/%s/identify' % pid, {'script': SCRIPT})[0] == 200
        assert call('/api/avatar-cast/productions/%s/analyze' % pid, {})[0] == 200
        c, p = call('/api/avatar-cast/productions/%s/recommend' % pid, {})
        assert c == 200 and p['recommendations']['LILY']['candidates']
        c, e = call('/api/avatar-cast/productions/%s/select' % pid, {'character_id': 'LILY', 'avatar_id': 'ACTOR001'})
        assert c == 409 and 'adult avatar' in e['error']
        assert call('/api/avatar-cast/productions/%s/select' % pid, {'character_id': 'MARCUS', 'avatar_id': 'ACTOR001'})[0] == 200
        assert call('/api/avatar-cast/productions/%s/credits' % pid, tok='read-t')[1]['cast'][0]['performer'] == 'Caleb Hart'
        c, r = call('/api/avatar-cast/recommend', {'character': {'name': 'x', 'age': 6, 'personality': ['curious']}, 'top': 3}, tok='read-t')
        assert c == 200 and all(x['age_category'] == 'young_child' for x in r['candidates'])
    finally:
        httpd.shutdown()


def test_ui_script_parses():
    import shutil
    import subprocess
    html = open(os.path.join(BACKEND, 'services', 'avatar_cast', 'ui', 'index.html')).read()
    js = html.split('<script>')[1].split('</script>')[0]
    assert 'innerHTML' not in js                     # all text goes through textContent / text nodes
    if not shutil.which('node'):
        pytest.skip('node not installed')
    f = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False); f.write(js); f.close()
    assert subprocess.run(['node', '--check', f.name]).returncode == 0
