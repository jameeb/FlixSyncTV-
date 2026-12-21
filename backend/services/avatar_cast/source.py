"""Parse Jamee's supplied 220-slot cast list (data/master_cast_source.txt) into slot records.

The source file is the source of truth. Every supplied field is copied character for character:
the parser never rewrites, shortens or normalises supplied text. Only *derived* values (height in
inches, a lowercase search key) are computed, and they are stored under `derived`, never over
the supplied text.
"""
import hashlib
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE_PATH = os.path.join(HERE, 'data', 'master_cast_source.txt')

# Category table exactly as Jamee gave it (ID prefix, first, last).
CATEGORIES = [
    # key, label, prefix, first, last, age_category, gender_presentation
    ('adult_actor', 'Adult actors', 'ACTOR', 1, 50, 'adult', 'male'),
    ('adult_actress', 'Adult actresses', 'ACTRESS', 51, 100, 'adult', 'female'),
    ('teen_actor', 'Teen actors', 'TEENACT', 101, 125, 'teen', 'male'),
    ('teen_actress', 'Teen actresses', 'TEENACTRESS', 126, 150, 'teen', 'female'),
    ('child_actor', 'Child actors', 'CHILD', 151, 170, 'child', 'male'),
    ('child_actress', 'Child actresses', 'CHILDACTRESS', 171, 190, 'child', 'female'),
    ('young_child_actor', 'Young child actors', 'YCHILD', 191, 205, 'young_child', 'male'),
    ('young_child_actress', 'Young child actresses', 'YCHILDACTRESS', 206, 220, 'young_child', 'female'),
]
AGE_CATEGORIES = ('adult', 'teen', 'child', 'young_child')
MINOR_CATEGORIES = ('teen', 'child', 'young_child')

_HEAD = re.compile(r'^(ACTOR|ACTRESS|TEENACT|TEENACTRESS|CHILD|CHILDACTRESS|YCHILD|YCHILDACTRESS)(\d{3}) – (.+)$')
_PROFILE = re.compile(r'^Profile: (.+) — (\d)’(\d{1,2})”$')
_BACK = re.compile(r'^Backstory: (.+)$')
_RESERVED = re.compile(r'^ACTOR(\d{3})–(\d{3}): (.+)$')


def slot_id(prefix, n):
    return '%s%03d' % (prefix, n)


def category_for(prefix, n):
    for c in CATEGORIES:
        if c[2] == prefix and c[3] <= n <= c[4]:
            return c
    return None


def all_ids():
    return [slot_id(c[2], n) for c in CATEGORIES for n in range(c[3], c[4] + 1)]


def source_sha256(path=SOURCE_PATH):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def parse(path=SOURCE_PATH):
    """Return (slots_by_id, problems). slots_by_id has all 220 IDs; problems lists anything that did not parse."""
    lines = open(path, encoding='utf-8').read().split('\n')
    found, reserved_note, problems = {}, {}, []
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        m = _HEAD.match(ln)
        r = _RESERVED.match(ln)
        if r:
            a, b = int(r.group(1)), int(r.group(2))
            for n in range(a, b + 1):
                reserved_note[slot_id('ACTOR', n)] = {'source_line': ln, 'line_no': i + 1}
        elif m:
            prefix, n, name = m.group(1), int(m.group(2)), m.group(3)
            sid = slot_id(prefix, n)
            prof = lines[i + 1].rstrip() if i + 1 < len(lines) else ''
            back = lines[i + 2].rstrip() if i + 2 < len(lines) else ''
            pm, bm = _PROFILE.match(prof), _BACK.match(back)
            if not pm or not bm:
                problems.append('%s: profile/backstory lines did not parse (line %d)' % (sid, i + 1))
            if sid in found:
                problems.append('%s appears twice in the source' % sid)
            cat = category_for(prefix, n)
            if not cat:
                problems.append('%s is outside its category range' % sid)
            found[sid] = {
                'supplied': {
                    'id': sid,
                    'stage_name': name,
                    'profile': pm.group(1) if pm else None,          # heritage / appearance text as supplied
                    'height': ('%s’%s”' % (pm.group(2), pm.group(3))) if pm else None,
                    'backstory': bm.group(1) if bm else None,      # personality, interests, performance notes as supplied
                    'source_lines': [ln, prof, back],
                    'line_no': i + 1,
                },
                'derived': {
                    'height_in': (int(pm.group(2)) * 12 + int(pm.group(3))) if pm else None,
                },
            }
            i += 3
            continue
        i += 1

    slots = {}
    for c in CATEGORIES:
        key, label, prefix, first, last, age, gender = c
        for n in range(first, last + 1):
            sid = slot_id(prefix, n)
            base = {
                'id': sid, 'number': n, 'category': key, 'category_label': label,
                'age_category': age,
                # From the category name Jamee gave (actor / actress); not a statement about the avatar beyond that.
                'gender_presentation': gender, 'gender_presentation_source': 'category',
                'is_minor': age in MINOR_CATEGORIES,
            }
            if sid in found:
                rec = found[sid]
                base.update(profile_status='complete', supplied=rec['supplied'], derived=rec['derived'])
            elif sid in reserved_note:
                base.update(profile_status='incomplete', supplied={'id': sid, 'stage_name': None, 'profile': None,
                                                                  'height': None, 'backstory': None,
                                                                  'source_lines': [reserved_note[sid]['source_line']],
                                                                  'line_no': reserved_note[sid]['line_no']},
                            derived={'height_in': None},
                            incomplete_reason='Profile not included in the supplied source. ID reserved for completion.')
            else:
                problems.append('%s missing from source' % sid)
                base.update(profile_status='incomplete', supplied={'id': sid}, derived={},
                            incomplete_reason='Not found in the supplied source.')
            slots[sid] = base
    extra = set(found) - set(slots)
    for e in sorted(extra):
        problems.append('%s parsed but not in any category range' % e)
    return slots, problems
