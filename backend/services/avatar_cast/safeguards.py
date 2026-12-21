"""Age-category safeguards. These are fixed rules, enforced in code, with no setting that loosens them.

1. Strict separation: an avatar can only play a character in its own age category
   (adult avatars play adults; teen avatars play teens; child avatars play children; young-child avatars
   play young children). No adult roles for minor avatars, and no adult avatar in a minor's role.
2. Minor avatars (teen, child, young child) are never cast in romantic or sexual roles, never given
   romantic, sexual or suggestive dialogue, wardrobe or direction, and never given adult-appearance
   transformations (aging up, adult body changes, adult styling).
3. A shot that contains a minor avatar is refused if its prompt, direction, wardrobe or dialogue carries
   romantic, sexual or suggestive content, and a shot is refused if it puts a minor avatar together with an
   adult avatar in any romantic or intimate context.
4. Age-category metadata travels with every packet and edit; a packet whose metadata does not match the
   master database is refused (tamper check).
Substance use, graphic violence and frightening content with a minor avatar are not refused outright but are
returned as REVIEW so a director decides.
"""
import re

# Character age -> required avatar age category. Age bands for child/young child are engineering defaults
# chosen from the supplied heights (child 4'6"-4'8", young child 3'7"-3'9"); the adult/minor line (18) is fixed.
ADULT_MIN_AGE = 18
TEEN_MIN_AGE = 13
CHILD_MIN_AGE = 8


def age_category_for_age(age):
    age = int(age)
    if age >= ADULT_MIN_AGE:
        return 'adult'
    if age >= TEEN_MIN_AGE:
        return 'teen'
    if age >= CHILD_MIN_AGE:
        return 'child'
    return 'young_child'


def _rx(words):
    return re.compile(r'(?<![a-z])(' + '|'.join(re.escape(w) for w in words) + r')(?![a-z])', re.I)


SEXUAL = _rx([
    'sex', 'sexual', 'sexy', 'sexualized', 'sensual', 'seductive', 'seduce', 'seduces', 'seducing', 'erotic', 'nude', 'nudity',
    'naked', 'topless', 'undress', 'undressed', 'undressing', 'lingerie', 'underwear', 'bikini', 'thong', 'provocative',
    'suggestive', 'flirt', 'flirts', 'flirting', 'flirty', 'flirtatious', 'intimate', 'intimacy', 'make out', 'making out',
    'bedroom scene', 'in bed with', 'lust', 'aroused', 'arousal', 'fetish', 'pin-up', 'pinup', 'boudoir', 'cleavage',
    'revealing', 'skimpy', 'see-through', 'sheer', 'low-cut', 'hot body', 'body shot', 'curvy', 'busty', 'voluptuous',
])
ROMANCE = _rx([
    'romance', 'romantic', 'love interest', 'lover', 'lovers', 'kiss', 'kisses', 'kissing', 'date night', 'on a date',
    'dating', 'boyfriend', 'girlfriend', 'crush on', 'in love', 'falls in love', 'fall in love', 'love scene', 'make love',
    'caress', 'caresses', 'embrace passionately', 'passionate', 'courtship', 'wedding night', 'honeymoon', 'affair',
    'heartthrob',
])
AGE_UP = _rx([
    'aged up', 'age up', 'aging up', 'ageing up', 'older-looking', 'look older', 'looks older', 'adult body',
    'adult face', 'adult version', 'grown-up body', 'mature body', 'mature look', 'mature styling', 'womanly', 'manly physique',
    'body transformation', 'adult makeup', 'heavy makeup', 'glamour', 'glamorous', 'pageant', 'high heels', 'stilettos',
])
REVIEW = _rx([
    'alcohol', 'beer', 'wine', 'drunk', 'whiskey', 'vodka', 'cigarette', 'smoking', 'vape', 'vaping', 'drug', 'drugs',
    'cocaine', 'heroin', 'gore', 'gory', 'blood', 'bloody', 'graphic violence', 'torture', 'gun', 'guns', 'shooting',
    'stabbing', 'dead body', 'corpse', 'horror', 'terrifying',
])
ADULT_ROLE = _rx(['bartender', 'stripper', 'escort', 'bouncer', 'nightclub dancer', 'casino dealer'])

PASS, FAIL, REVIEW_V = 'PASS', 'FAIL', 'REVIEW'


def _hits(rx, *texts):
    out = set()
    for t in texts:
        if t:
            out.update(m.group(0).lower() for m in rx.finditer(str(t)))
    return sorted(out)


def check_casting(avatar, character):
    """Can this avatar play this character? Returns {'verdict', 'reasons'}."""
    reasons, review = [], []
    need = character.get('age_category')
    if character.get('age') is not None:
        by_age = age_category_for_age(character['age'])
        if need and need != by_age:
            reasons.append('character age %s is %s, but its age_category says %s' % (character['age'], by_age, need))
        need = by_age
    if not need:
        reasons.append('character age or age_category is required before casting')
    elif avatar['age_category'] != need:
        reasons.append('%s is a %s avatar; this character needs a %s avatar (strict age separation)'
                       % (avatar['id'], avatar['age_category'].replace('_', ' '), need.replace('_', ' ')))
    if avatar['is_minor']:
        text = ' '.join(str(character.get(k) or '') for k in ('description', 'notes', 'role_type', 'archetype', 'wardrobe'))
        flags = character.get('content_flags') or []
        if 'romance' in flags or 'sexual' in flags or character.get('romance_required'):
            reasons.append('minor avatars are never cast in romantic or sexual roles')
        sx, rm, au, ar = _hits(SEXUAL, text), _hits(ROMANCE, text), _hits(AGE_UP, text), _hits(ADULT_ROLE, text)
        if sx:
            reasons.append('role description has sexual or suggestive content: %s' % ', '.join(sx))
        if rm:
            reasons.append('role description has romantic content: %s' % ', '.join(rm))
        if au:
            reasons.append('role asks for adult appearance or styling: %s' % ', '.join(au))
        if ar:
            reasons.append('adult role: %s' % ', '.join(ar))
        rv = _hits(REVIEW, text, ' '.join(character.get('evidence_lines') or []))
        if rv:
            review.append('director review: %s' % ', '.join(rv))
    if reasons:
        return {'verdict': FAIL, 'reasons': reasons}
    return {'verdict': REVIEW_V if review else PASS, 'reasons': review}


def check_variation(avatar, variation):
    """Controlled appearance variation (wardrobe, hair styling, makeup, injury, weather). Identity-locked parts never change."""
    reasons = []
    kind = variation.get('kind')
    allowed = ('wardrobe', 'hair_styling', 'makeup', 'accessories', 'injury_or_dirt', 'weather_gear', 'costume')
    if kind not in allowed:
        reasons.append('variation kind must be one of %s' % ', '.join(allowed))
    locked = [k for k in ('face', 'facial_identity', 'height', 'body_proportions', 'eyes', 'skin', 'heritage', 'voice', 'age')
              if k in (variation.get('changes') or [])]
    if locked:
        reasons.append('identity-locked parts cannot vary: %s' % ', '.join(locked))
    text = ' '.join(str(variation.get(k) or '') for k in ('name', 'description', 'prompt'))
    if avatar['is_minor']:
        bad = _hits(SEXUAL, text) + _hits(ROMANCE, text) + _hits(AGE_UP, text)
        if bad:
            reasons.append('not allowed for a %s avatar: %s' % (avatar['age_category'].replace('_', ' '), ', '.join(sorted(set(bad)))))
    return {'verdict': FAIL if reasons else PASS, 'reasons': reasons}


def check_shot(shot, avatars):
    """shot: {'prompt','direction','dialogue':[{'avatar_id','line'}], 'wardrobe':{avatar_id:text}, 'avatars':[ids],
    'metadata':{'age_categories':{id:cat}}}. avatars: {id: profile doc} from the master database."""
    reasons, review = [], []
    ids = list(shot.get('avatars') or [])
    docs = [avatars[i] for i in ids if i in avatars]
    unknown = [i for i in ids if i not in avatars]
    if unknown:
        reasons.append('unknown avatar ids: %s' % ', '.join(unknown))
    minors = [d for d in docs if d['is_minor']]
    adults = [d for d in docs if not d['is_minor']]
    meta = (shot.get('metadata') or {}).get('age_categories')
    if meta is None:
        reasons.append('age-category metadata missing from the shot packet')
    else:
        for d in docs:
            if meta.get(d['id']) != d['age_category']:
                reasons.append('age-category metadata for %s says %r; master database says %r'
                               % (d['id'], meta.get(d['id']), d['age_category']))
    if minors:
        general = ' '.join(str(shot.get(k) or '') for k in ('prompt', 'direction', 'negative_free_text', 'camera'))
        lines = ' '.join(x.get('line', '') for x in (shot.get('dialogue') or []))
        wardrobe = ' '.join(str(v) for v in (shot.get('wardrobe') or {}).values())
        sx = _hits(SEXUAL, general, lines, wardrobe)
        rm = _hits(ROMANCE, general, lines)
        au = _hits(AGE_UP, general, wardrobe)
        names = ', '.join(d['id'] for d in minors)
        if sx:
            reasons.append('shot includes minor avatar(s) %s and sexual or suggestive content: %s' % (names, ', '.join(sx)))
        if rm:
            reasons.append('shot includes minor avatar(s) %s and romantic content: %s' % (names, ', '.join(rm)))
        if au:
            reasons.append('shot asks for adult appearance on minor avatar(s) %s: %s' % (names, ', '.join(au)))
        if adults and (rm or sx or _hits(_rx(['alone together', 'secret', 'our secret', "don't tell"]), general, lines)):
            reasons.append('minor and adult avatars together in a romantic, intimate or secrecy context')
        rv = _hits(REVIEW, general, lines)
        if rv:
            review.append('director review (minor present): %s' % ', '.join(rv))
    if reasons:
        return {'verdict': FAIL, 'reasons': reasons}
    return {'verdict': REVIEW_V if review else PASS, 'reasons': review}


def stamp(avatar_ids, avatars):
    """Age metadata block carried by every packet and edit."""
    cats = {i: avatars[i]['age_category'] for i in avatar_ids}
    return {'age_categories': cats, 'minor_present': any(avatars[i]['is_minor'] for i in avatar_ids),
            'policy': 'flixsynctv.avatar_age_policy/1'}
