"""Hand-off packets from the cast database to the existing CreatorOne / FlixSyncTV systems.

No system is duplicated: each function turns a cast assignment into the input format the existing system already
defines, and every packet carries the avatar id, its age-category metadata and its pinned identity references.
  MagaHuman        -> services.magahuman_service.HumanRequest fields (identity seed locked per avatar)
  EmotionSync      -> creatorone_v4 'emotionsync' inputs (emotion range, human mesh / identity anchor)
  SyncMaster       -> creatorone_v4 'syncmaster' inputs (face output, identity lock: cannot override identity)
  Voice            -> services.voice_service.synthesize(text, voice=...) arguments
  Motion           -> services.motion_engine stage payload (movement capabilities, physical requirements)
  Video model      -> creatorone.shot_packet/1 'characters' entries (Cinema Studios long-form continuity format)
  S.A.C.A.R.R.     -> SACARROrchestrationSystem.process(requirements=...) cast block; creatorone_camera sacarr hook
  MAGNUS B.O.C.E.  -> identity.Gallery checks (identity_protection backend when installed)
  Cinema Studios   -> continuity bible 'characters' (creatorone_runtime.project bible format)
  FlixSyncTV       -> production catalog cast credits
"""
import hashlib

from . import profile as P
from . import safeguards as G

# Supplied heritage words -> MagaHuman HumanEthnicity values. Only used when the supplied profile contains the word.
HERITAGE_TO_MAGAHUMAN = [
    ('Polynesian', 'pacific_islander'), ('South Asian', 'south_asian'), ('East Asian', 'east_asian'),
    ('Middle Eastern', 'middle_eastern'), ('African-American', 'african_american'), ('Latina', 'latin'), ('Latino', 'latin'),
    ('Mixed', 'mixed'), ('Black', 'african_american'), ('White', 'european'),
]
AGE_TO_MAGAHUMAN = {'adult': 'adult', 'teen': 'teen', 'child': 'child', 'young_child': 'child'}


def identity_seed(avatar_id):
    """One fixed seed per avatar for every production (identity, not role)."""
    return int(hashlib.sha256(('flixsynctv-avatar|' + avatar_id).encode()).hexdigest()[:8], 16)


def _heritage(profile_text):
    if not profile_text:
        return None, []
    hits = [v for k, v in HERITAGE_TO_MAGAHUMAN if k.lower() in profile_text.lower()]
    uniq = list(dict.fromkeys(hits))
    if len(uniq) > 1:
        return 'mixed', uniq
    return (uniq[0] if uniq else None), uniq


def _filled(doc, f):
    return (doc['to_fill'].get(f) or {}).get('value')


def magahuman_request(doc, role, refs, project_id=None, scene_context=None):
    eth, all_eth = _heritage(doc['supplied'].get('profile') or _filled(doc, 'profile'))
    h_in = doc['derived'].get('height_in')
    req = {
        'character_name': P.display_name(doc),
        'character_role': role.get('role_type') or 'supporting',
        'gender': doc['gender_presentation'],
        'age_group': AGE_TO_MAGAHUMAN[doc['age_category']],
        'height_cm': int(round(h_in * 2.54)) if h_in else None,
        'facial_description': _filled(doc, 'facial_identity'),
        'hair_color_style': _filled(doc, 'hair'),
        'eye_color': _filled(doc, 'eyes'),
        'identity_seed': identity_seed(doc['id']),
        'lock_identity': True,
        'reference_image_paths': [r['path'] for r in refs if r['kind'] in ('face', 'body')],
        'project_id': project_id, 'scene_context': scene_context,
        'avatar_id': doc['id'], 'age_metadata': {'age_category': doc['age_category'], 'is_minor': doc['is_minor']},
        'unset_fields': [f for f in ('facial_identity', 'hair', 'eyes', 'body_proportions') if not _filled(doc, f)],
    }
    if eth:
        req['ethnicity'] = eth
        req['ethnicity_source'] = 'supplied profile text: %s' % (doc['supplied'].get('profile') or _filled(doc, 'profile'))
    # MagaHuman's HumanRequest requires height_cm between 100 and 220; young-child avatars are 109-114 cm.
    if req['height_cm'] is not None and not (100 <= req['height_cm'] <= 220):
        req['height_note'] = 'outside MagaHuman HumanRequest range 100-220 cm'
    return req


def emotionsync_input(doc, role):
    return {'engine': 'emotionsync', 'avatar_id': doc['id'], 'identity_anchor': 'AVATAR-%s' % doc['id'],
            'emotion_targets': role.get('emotional_range') or [],
            'avatar_expression_range': _filled(doc, 'expression_range'),
            'avatar_emotional_range': _filled(doc, 'emotional_range'),
            'age_metadata': {'age_category': doc['age_category'], 'is_minor': doc['is_minor']}}


def syncmaster_input(doc, voice_profile):
    return {'engine': 'syncmaster', 'avatar_id': doc['id'], 'identity_lock': 'AVATAR-%s' % doc['id'],
            'cannot_override': ['identity_lynx', 'avatar_identity'], 'voice_profile': voice_profile,
            'age_metadata': {'age_category': doc['age_category'], 'is_minor': doc['is_minor']}}


def voice_args(doc, line=None):
    vp = _filled(doc, 'voice_profile')
    if not vp:
        return {'ready': False, 'reason': 'voice profile not set for %s yet (to_fill)' % doc['id']}
    voice = vp.get('voice_id') if isinstance(vp, dict) else str(vp)
    return {'ready': True, 'call': 'services.voice_service.synthesize', 'text': line, 'voice': voice,
            'language': (vp.get('language') if isinstance(vp, dict) else None) or 'en', 'avatar_id': doc['id']}


def motion_payload(doc, role):
    return {'stage': 'motion', 'avatar_id': doc['id'], 'physical_requirements': role.get('physical') or [],
            'avatar_movement': _filled(doc, 'movement_capabilities'),
            'height_in': doc['derived'].get('height_in'), 'age_metadata': {'age_category': doc['age_category'], 'is_minor': doc['is_minor']}}


def continuity_character(doc, role, refs, voice_ref=None, costume_default=None):
    """Entry for the Cinema Studios / CreatorOne Video Model continuity bible (creatorone_runtime format)."""
    return {
        'name': role.get('name'), 'avatar_id': doc['id'], 'actor': P.display_name(doc),
        'identity_refs': [r['path'] for r in refs if r['kind'] in ('face', 'body')],
        'identity_ref_sha256': [r['sha256'] for r in refs if r['kind'] in ('face', 'body')],
        'voice_ref': voice_ref, 'seed': identity_seed(doc['id']), 'costume_default': costume_default,
        'age_category': doc['age_category'], 'is_minor': doc['is_minor'],
    }


def sacarr_requirements(production, assignments, avatars):
    return {'cast': [{'character': a['character_name'], 'character_id': a['character_id'], 'avatar_id': a['avatar_id'],
                      'actor': P.display_name(avatars[a['avatar_id']]), 'age_category': avatars[a['avatar_id']]['age_category'],
                      'role_type': a.get('role_type'), 'direction_notes': a.get('performance_profile', {})}
                     for a in assignments],
            'production_type': production.get('type'), 'genre': production.get('genre'),
            'age_metadata': G.stamp([a['avatar_id'] for a in assignments], avatars)}


def catalog_credits(production, assignments, avatars):
    """FlixSyncTV catalog: who plays whom. AI cast is labelled as AI avatars."""
    return {'production_id': production['id'], 'title': production.get('title'),
            'cast': [{'character': a['character_name'], 'performer': P.display_name(avatars[a['avatar_id']]),
                      'avatar_id': a['avatar_id'], 'performer_type': 'AI avatar (FlixSyncTV master cast)'}
                     for a in assignments if a['status'] in ('approved', 'locked')]}


def shot_packet(production, shot, assignments, avatars, refs_by_avatar):
    """creatorone.shot_packet/1-compatible packet for one shot, with the cast identity block and age metadata."""
    by_char = {a['character_id']: a for a in assignments}
    chars, ids = {}, []
    for cid in shot.get('characters', []):
        a = by_char.get(cid)
        if not a:
            raise ValueError('character %s in shot %s has no approved cast' % (cid, shot.get('shot_id')))
        doc = avatars[a['avatar_id']]
        refs = refs_by_avatar.get(a['avatar_id'], [])
        voice = [r['path'] for r in refs if r['kind'] == 'voice']
        wardrobe = (shot.get('wardrobe') or {}).get(cid)
        chars[cid] = continuity_character(doc, {'name': a['character_name']}, refs, voice[0] if voice else None, wardrobe)
        ids.append(a['avatar_id'])
    meta = G.stamp(ids, avatars)
    return {
        'schema': 'creatorone.shot_packet/1', 'cast_schema': 'flixsynctv.cast_block/1',
        'project': production.get('title'), 'production_id': production['id'], 'shot': shot.get('shot_id'),
        'prompt': shot.get('prompt', ''), 'characters': chars,
        'speaking': [d['character_id'] for d in (shot.get('dialogue') or [])],
        'dialogue': shot.get('dialogue') or [],
        'metadata': meta,
        'stages': {
            'magahuman': [magahuman_request(avatars[by_char[c]['avatar_id']], by_char[c], refs_by_avatar.get(by_char[c]['avatar_id'], []),
                                            production['id'], shot.get('prompt')) for c in chars],
            'emotionsync': [emotionsync_input(avatars[by_char[c]['avatar_id']], by_char[c]) for c in chars],
            'syncmaster': [syncmaster_input(avatars[by_char[c]['avatar_id']], by_char[c].get('voice_profile')) for c in chars],
            'motion': [motion_payload(avatars[by_char[c]['avatar_id']], by_char[c]) for c in chars],
            'voice': [dict(voice_args(avatars[by_char[d['character_id']]['avatar_id']], d.get('line')), character_id=d['character_id'])
                      for d in (shot.get('dialogue') or []) if d.get('character_id') in by_char],
        },
    }
