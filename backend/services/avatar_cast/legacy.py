"""Keep the older Perfect Casting System (services/casting_system_core.py + casting_engine.py, /api/casting) in step
with the master cast, so there is one avatar database and no duplicate avatars.

The older code held its own copy of the 220 avatars. Its names and heights for the 190 supplied slots match the
supplied list exactly, but its backstories are shortened rewrites, and it had invented names and backstories for
ACTOR021-050, which the supplied source does not contain. This module:
  * overwrites the older copy's name, height and backstory with the exact supplied text;
  * takes the 30 invented ACTOR021-050 entries out of the older engine's castable pool and keeps them, unchanged,
    as flagged legacy records (shown at /api/avatar-cast/legacy) - not deleted, not used, not merged into the master;
  * the older engine's own tags (archetypes, budget tiers) are left as they were and labelled as inferred by that code.
"""
import logging

from . import source as S

logger = logging.getLogger(__name__)
LEGACY_NOTE = ('Invented by earlier code (services/casting_system_core.py) for a slot whose profile was not in the '
               'supplied source. Kept for reference only; not castable; not part of the master cast.')
_removed = {}


def _old_height(h):
    return h.replace('’', "'").replace('”', '"') if h else h


def sync_old_engine(db):
    """db: the dict returned by casting_system_core.get_avatar_database(). Safe to call more than once."""
    slots, problems = S.parse()
    if problems:
        logger.error('master cast source problems: %s', problems)
        return {'synced': 0, 'removed': 0}
    synced = 0
    for sid, slot in slots.items():
        a = db.get(sid)
        if slot['profile_status'] == 'complete':
            if a is None:
                continue
            sup = slot['supplied']
            a.name = sup['stage_name']
            a.height = _old_height(sup['height'])
            a.backstory = sup['backstory']
            synced += 1
        elif a is not None:
            _removed[sid] = a.model_dump(mode='json') if hasattr(a, 'model_dump') else dict(a.__dict__)
            del db[sid]
    logger.info('older casting engine synced to master cast: %d updated, %d invented entries set aside', synced, len(_removed))
    return {'synced': synced, 'removed': len(_removed)}


def removed_records():
    return dict(_removed)


def record_in_store(store):
    """Save the set-aside invented entries into the cast store's legacy table (visible, flagged)."""
    if not _removed:
        try:
            from services.casting_system_core import get_avatar_database
            from services.casting_system_avatars import ensure_extended
            ensure_extended()
            sync_old_engine(get_avatar_database())
        except Exception as e:      # older engine not importable here: nothing to record
            logger.info('older casting engine not available: %s', e)
            return 0
    for sid, doc in _removed.items():
        store.save_legacy(sid, doc, LEGACY_NOTE)
    return len(_removed)
