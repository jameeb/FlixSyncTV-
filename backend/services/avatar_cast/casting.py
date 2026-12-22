"""Casting intelligence: rank avatars for a character.

Hard filters (an avatar that fails one is never recommended):
  castable profile (incomplete reserved slots are skipped until filled in), the age-category safeguard,
  gender presentation when the character asks for one, height range, supplied heritage text when asked for,
  and "not already cast in this production" unless the director allows one avatar in several roles.
Soft score (0..1, deterministic, explained): personality, acting style / genre, emotional range, dialogue,
physical performance, against the avatar's tags. Every point of score cites the words in the supplied
backstory (or the director-entered field) it came from, so a recommendation can always be checked.
Fields that have not been filled in yet (build, voice, ...) count as "unknown", never as a match.
"""
from . import profile as P
from . import safeguards as G

WEIGHTS = {'personality': 0.30, 'style': 0.25, 'emotion': 0.15, 'dialogue': 0.10, 'physical': 0.20}

# Requirement words -> avatar tags that satisfy them.
STYLE_TO_TAGS = {
    'action': ['role_fit:action', 'skills:martial arts', 'skills:parkour', 'skills:climbing', 'skills:extreme sports'],
    'comedy': ['role_fit:comedy', 'skills:physical comedy', 'skills:improvisation', 'skills:stand-up comedy', 'personality:humorous'],
    'drama': ['role_fit:drama', 'role_fit:quiet_roles', 'skills:monologues'],
    'period': ['role_fit:period', 'skills:fencing', 'skills:historical reenactment', 'skills:history'],
    'fantasy': ['role_fit:fantasy', 'skills:folklore'], 'romance': ['role_fit:romance'],
    'thriller': ['role_fit:cerebral', 'role_fit:villain_scheming', 'personality:strategic', 'personality:mysterious'],
    'mystery': ['role_fit:cerebral', 'personality:analytical', 'skills:puzzles'],
    'sci-fi': ['skills:science', 'role_fit:cerebral'], 'horror': ['role_fit:drama', 'personality:sensitive'],
    'adventure': ['role_fit:adventure', 'personality:adventurous', 'skills:hiking', 'skills:outdoor survival'],
    'family': ['role_fit:relatable', 'role_fit:nurturing', 'personality:warm'],
    'anime': [], 'animation': [], 'musical': ['skills:music', 'skills:dance'],
    'hero': ['role_fit:hero', 'role_fit:leader'], 'villain': ['role_fit:villain_scheming', 'role_fit:morally_complex'],
    'mentor': ['role_fit:mentor', 'skills:mentoring', 'personality:stoic'], 'leader': ['role_fit:leader', 'personality:leader'],
    'sidekick': ['role_fit:comedy', 'personality:friendly'], 'rival': ['role_fit:rival', 'personality:competitive'],
}
EMOTION_TO_TAGS = {
    'intense': ['role_fit:drama', 'skills:monologues', 'personality:magnetic'], 'subtle': ['role_fit:quiet_roles', 'personality:introspective'],
    'nurturing': ['role_fit:nurturing', 'personality:empathetic', 'personality:warm'], 'comic': ['role_fit:comedy', 'personality:humorous'],
    'cold': ['personality:stoic', 'personality:strategic'], 'warm': ['personality:warm', 'personality:friendly'],
    'mysterious': ['personality:mysterious', 'personality:enchanting'], 'energetic': ['personality:energetic', 'role_fit:lively'],
    'vulnerable': ['personality:sensitive', 'personality:shy'], 'confident': ['personality:confident', 'personality:bold'],
}
PHYSICAL_TO_TAGS = {
    'fighting': ['skills:martial arts', 'skills:fencing'], 'martial arts': ['skills:martial arts'], 'sword': ['skills:fencing'],
    'running': ['skills:parkour', 'personality:athletic', 'skills:sports'], 'climbing': ['skills:climbing', 'skills:parkour'],
    'stunts': ['skills:parkour', 'skills:extreme sports', 'role_fit:action'], 'dance': ['skills:dance'], 'swimming': ['skills:swimming'],
    'riding': ['skills:motorcycles'], 'sports': ['skills:sports', 'personality:athletic'], 'physical comedy': ['skills:physical comedy'],
    'survival': ['skills:outdoor survival', 'skills:hiking'], 'skateboarding': ['skills:skateboarding'],
}


def _tagset(doc):
    tags = {}
    for g, d in doc['derived']['tags'].items():
        for t, ev in d.items():
            tags['%s:%s' % (g, t)] = ev
    # Director-entered performance fields also count, with their own text as evidence.
    for f in ('emotional_range', 'movement_capabilities', 'expression_range'):
        v = (doc['to_fill'].get(f) or {}).get('value')
        if v:
            for word in str(v).lower().replace(',', ' ').split():
                tags['entered:%s' % word] = ['%s (director-entered %s)' % (word, f)]
    return tags


def _match_list(wants, mapping, tags):
    if not wants:
        return None, []
    hit, why = 0, []
    for w in wants:
        keys = mapping.get(w.lower(), []) + ['entered:%s' % w.lower()]
        found = [(k, tags[k]) for k in keys if k in tags]
        if found:
            hit += 1
            why.append('%s: "%s"' % (w, '", "'.join(found[0][1])))
    return hit / len(wants), why


def _personality(wants, tags):
    if not wants:
        return None, []
    hit, why = 0, []
    for w in wants:
        k = 'personality:%s' % w.lower()
        alt = [kk for kk in tags if kk.endswith(':' + w.lower())]
        if k in tags or alt:
            kk = k if k in tags else alt[0]
            hit += 1
            why.append('%s: "%s"' % (w, '", "'.join(tags[kk])))
    return hit / len(wants), why


def _dialogue(level, doc, tags):
    if not level or level in ('none', 'light'):
        return None, []
    if level in ('heavy', 'monologue'):
        keys = ['skills:monologues', 'skills:theater', 'skills:improvisation', 'skills:debate', 'personality:smooth-talker', 'personality:charismatic']
        found = [k for k in keys if k in tags]
        return (1.0 if found else 0.0), (['dialogue: "%s"' % '", "'.join(tags[found[0]])] if found else [])
    return None, []


def hard_filter(doc, character, cast_in_production, allow_multi_roles):
    ok, why = P.castable(doc)
    if not ok:
        return why
    sg = G.check_casting(doc, character)
    if sg['verdict'] == G.FAIL:
        return '; '.join(sg['reasons'])
    g = (character.get('gender_presentation') or 'any').lower()
    if g not in ('any', '') and doc['gender_presentation'] != g:
        return 'gender presentation is %s' % doc['gender_presentation']
    h = doc['derived'].get('height_in')
    lo, hi = character.get('height_min_in'), character.get('height_max_in')
    if (lo or hi) and h is None:
        return 'height unknown'
    if lo and h < lo:
        return 'height %s in is under %s in' % (h, lo)
    if hi and h > hi:
        return 'height %s in is over %s in' % (h, hi)
    her = character.get('heritage')
    if her:
        prof = (doc['supplied'].get('profile') or (doc['to_fill'].get('profile') or {}).get('value') or '')
        if her.lower() not in prof.lower():
            return 'supplied profile "%s" does not include "%s"' % (prof, her)
    if doc['id'] in cast_in_production and not allow_multi_roles:
        return 'already cast in this production as %s' % cast_in_production[doc['id']]
    for k in ('build', 'hair', 'eyes'):
        if character.get(k):
            fld = {'build': 'body_proportions'}.get(k, k)
            val = (doc['to_fill'].get(fld) or {}).get('value')
            if val and character[k].lower() not in str(val).lower():
                return '%s is "%s"' % (k, val)
    return None


def score(doc, character):
    tags = _tagset(doc)
    parts = {
        'personality': _personality(character.get('personality') or [], tags),
        'style': _match_list(([character['genre']] if character.get('genre') else []) + list(character.get('acting_style') or []), STYLE_TO_TAGS, tags),
        'emotion': _match_list(character.get('emotional_range') or [], EMOTION_TO_TAGS, tags),
        'dialogue': _dialogue(character.get('dialogue'), doc, tags),
        'physical': _match_list(character.get('physical') or [], PHYSICAL_TO_TAGS, tags),
    }
    used = {k: v for k, v in parts.items() if v[0] is not None}
    wsum = sum(WEIGHTS[k] for k in used)
    total = sum(WEIGHTS[k] * v[0] for k, v in used.items()) / wsum if wsum else 0.0
    unknown = [k for k in ('build', 'hair', 'eyes') if character.get(k) and not (doc['to_fill'].get({'build': 'body_proportions'}.get(k, k)) or {}).get('value')]
    if character.get('voice'):
        unknown.append('voice')
    return {
        'score': round(total, 4),
        'components': {k: (round(v[0], 3) if v[0] is not None else None) for k, v in parts.items()},
        'evidence': [e for v in parts.values() for e in v[1]],
        'unknown': unknown,
    }


def recommend(avatars, character, cast_in_production=None, allow_multi_roles=False, top=5, include_rejected=False):
    cast_in_production = cast_in_production or {}
    ranked, rejected = [], []
    for sid, doc in avatars.items():
        why = hard_filter(doc, character, cast_in_production, allow_multi_roles)
        if why:
            rejected.append({'avatar_id': sid, 'reason': why})
            continue
        s = score(doc, character)
        sg = G.check_casting(doc, character)
        ranked.append(dict(s, avatar_id=sid, stage_name=P.display_name(doc), category=doc['category'],
                           age_category=doc['age_category'], height=doc['supplied'].get('height'),
                           safeguard=sg['verdict'], safeguard_notes=sg['reasons']))
    ranked.sort(key=lambda r: (-r['score'], r['avatar_id']))
    out = {'character': character.get('name'), 'candidates': ranked[:top], 'eligible': len(ranked)}
    if include_rejected:
        out['rejected'] = rejected
    return out


def manual_check(avatars, avatar_id, character, cast_in_production=None, allow_multi_roles=False):
    doc = avatars.get(avatar_id)
    if not doc:
        return {'ok': False, 'reason': 'unknown avatar %s' % avatar_id}
    why = hard_filter(doc, character, cast_in_production or {}, allow_multi_roles)
    if why:
        return {'ok': False, 'reason': why}
    return dict(score(doc, character), ok=True, avatar_id=avatar_id, stage_name=P.display_name(doc))


def compare(avatars, ids):
    rows = []
    for i in ids:
        d = avatars.get(i)
        if not d:
            continue
        rows.append({'id': i, 'stage_name': P.display_name(d), 'category': d['category_label'],
                     'age_category': d['age_category'], 'profile_status': d['profile_status'],
                     'profile': d['supplied'].get('profile'), 'height': d['supplied'].get('height'),
                     'height_in': d['derived'].get('height_in'), 'backstory': d['supplied'].get('backstory'),
                     'tags': {g: sorted(t) for g, t in d['derived']['tags'].items()},
                     'filled_fields': sorted(k for k, v in d['to_fill'].items() if v.get('value')),
                     'references': len(d.get('continuity_references') or []),
                     'productions': len(d.get('production_history') or [])})
    return rows
