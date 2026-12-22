"""Build the permanent avatar profile (identity layer) from a parsed slot.

Three kinds of data, never mixed:
  supplied  - Jamee's text, character for character, pinned by sha256. Never edited by code or API.
  derived   - computed only from supplied text: height in inches, and searchable tags whose evidence is a
              phrase that literally appears in the supplied backstory (the evidence is stored with the tag).
  to_fill   - the profile fields Jamee listed that the source does not contain. Empty until a director
              enters them (source 'director_entered') or approved references are measured
              (source 'measured_from_references'). Nothing is ever invented to fill them.
Fictional roles live in production assignments, never on the avatar: an avatar keeps one identity.
"""
import hashlib
import json
import re

PROFILE_SCHEMA = 'flixsynctv.avatar_profile/1'

# Fields Jamee required that the source does not supply (section 2 of his spec).
TO_FILL_FIELDS = [
    ('appearance_spec', 'Character appearance specification'),
    ('body_proportions', 'Body proportions / build'),
    ('facial_identity', 'Facial identity'),
    ('distinguishing_features', 'Distinguishing features'),
    ('hair', 'Hair appearance'),
    ('eyes', 'Eye appearance'),
    ('voice_profile', 'Voice profile'),
    ('expression_range', 'Facial expression range'),
    ('emotional_range', 'Emotional performance range'),
    ('movement_capabilities', 'Movement and physical performance capabilities'),
]
INCOMPLETE_ONLY_FIELDS = [('stage_name', 'Stage name'), ('profile', 'Physical profile'),
                          ('height', 'Height'), ('backstory', 'Background and personality')]

# Tag vocabulary. A tag is attached only when one of its phrases occurs in the supplied backstory
# (case-insensitive, word-bounded). The matched words are kept as evidence.
TAGS = {
    'personality': {
        'calm': ['calm'], 'methodical': ['methodical'], 'charismatic': ['charismatic'], 'outgoing': ['outgoing'],
        'daring': ['daring', 'thrill-seeker', 'fearless'], 'quiet': ['quiet'], 'introspective': ['introspective', 'introverted'],
        'confident': ['confident'], 'mysterious': ['mysterious'], 'reliable': ['reliable', 'dependable'],
        'analytical': ['analytical', 'logic', 'precision'], 'curious': ['curious'], 'adventurous': ['adventurous', 'outdoorsy'],
        'athletic': ['athletic'], 'humorous': ['humorous', 'humor', 'witty', 'wit', 'sharp-witted'], 'laid-back': ['laid-back'],
        'leader': ['leader', 'leadership', 'commanding presence'], 'empathetic': ['empathetic', 'kind-hearted', 'kind'],
        'sensitive': ['sensitive'], 'energetic': ['energetic', 'high-energy'], 'stoic': ['stoic'], 'warm': ['warm'],
        'sarcastic': ['sarcastic'], 'competitive': ['competitive', 'competition'], 'poised': ['poised'],
        'quirky': ['quirky'], 'elegant': ['elegant', 'graceful'], 'disciplined': ['disciplined'], 'strategic': ['strategic', 'strategy', 'tactical'],
        'nurturing': ['nurturing'], 'enchanting': ['enchanting'], 'refined': ['refined', 'sophisticated'],
        'intellectual': ['intellectual', 'intelligent', 'smart', 'cerebral'], 'strong-willed': ['strong-willed', 'determined', 'driven'],
        'gentle': ['gentle'], 'creative': ['creative', 'imaginative', 'inventive'], 'bubbly': ['bubbly'], 'independent': ['independent'],
        'shy': ['shy'], 'friendly': ['friendly', 'approachable'], 'playful': ['playful', 'cheerful'], 'bold': ['bold', 'brave'],
        'charming': ['charming', 'charm'], 'stylish': ['stylish'], 'focused': ['focused'], 'serious': ['serious'],
        'thoughtful': ['thoughtful'], 'grounded': ['grounded'], 'polite': ['polite'], 'social': ['social'],
        'expressive': ['expressive'], 'artistic': ['artistic'], 'magnetic': ['magnetic'], 'smooth-talker': ['smooth-talker'],
        'street-smart': ['street-smart'], 'family-oriented': ['family-oriented'], 'sincere': ['sincerity'],
    },
    'skills': {
        'swimming': ['swimmer'], 'motorcycles': ['motorcycles'], 'extreme sports': ['extreme sports'],
        'painting': ['painting', 'painter'], 'music': ['music', 'musical', 'composing music'], 'improvisation': ['improvisation', 'improv'],
        'physical comedy': ['physical comedy'], 'puzzles': ['puzzles', 'riddles'], 'strategy': ['strategy', 'strategy games', 'mind games'],
        'cooking': ['cooking'], 'theater': ['theater', 'theatrical', 'stage presence'], 'fencing': ['fencing'],
        'historical reenactment': ['historical reenactments'], 'science': ['science', 'robotics'], 'climbing': ['climbing'],
        'martial arts': ['martial arts'], 'outdoor survival': ['outdoor survival'], 'monologues': ['monologues'],
        'dance': ['dance', 'ballet'], 'parkour': ['parkour'], 'woodworking': ['woodworking', 'craftsmanship'],
        'chess': ['chess'], 'languages': ['multiple languages'], 'sports': ['sports', 'soccer', 'basketball'],
        'skateboarding': ['skateboarding'], 'writing': ['writing', 'poet', 'poetry'], 'photography': ['photography'],
        'hiking': ['hiking'], 'debate': ['debate'], 'fashion': ['fashion'], 'stand-up comedy': ['stand-up comedy'],
        'classical training': ['classical training', 'classical arts', 'classical music'], 'video creation': ['video creation'],
        'storytelling': ['storytelling', 'stories'], 'reading': ['reading', 'literature', 'books'], 'drawing': ['drawing'],
        'building': ['building'], 'animals': ['animals'], 'mentoring': ['mentoring', 'mentorship'],
        'folklore': ['mythology', 'folklore'], 'history': ['history', 'historical literature'], 'crafts': ['crafting', 'arts and crafts'],
    },
    'role_fit': {
        'action': ['action roles', 'action-driven', 'action-oriented', 'high-intensity action', 'physically demanding', 'action and'],
        'comedy': ['comic relief', 'comedic', 'comedy', 'humorous roles'], 'drama': ['dramatic', 'emotionally intense', 'emotional depth'],
        'period': ['period', 'historical roles', 'aristocratic'], 'fantasy': ['fantasy', 'mystical', 'whimsical'],
        'romance': ['romantic roles', 'romantic'], 'mentor': ['mentor roles', 'authoritative'], 'hero': ['heroic', 'hero'],
        'leader': ['leadership roles', 'leading roles', 'leaders', 'leadership'], 'villain_scheming': ['scheming', 'manipulative', 'cunning'],
        'cerebral': ['cerebral', 'high-intellect', 'investigative', 'psychological depth', 'analytical characters', 'intelligent roles', 'smart roles'],
        'nurturing': ['nurturing', 'supportive'], 'rugged': ['rugged'], 'quiet_roles': ['quiet roles', 'introspective roles', 'subtle roles', 'nuanced roles', 'introspective characters', 'introspective or clever'],
        'lively': ['lively', 'vibrant', 'energetic roles', 'high-energy roles', 'cheerful roles'],
        'morally_complex': ['morally complex'], 'relatable': ['relatable', 'grounded', 'kind-hearted characters'],
        'global': ['global'], 'rival': ['rivals'], 'sophisticated': ['sophisticated', 'refined roles'],
        'adventure': ['adventurous roles', 'exploration-driven', 'adventure'],
    },
}


def _phrase_re(p):
    return re.compile(r'(?<![A-Za-z])' + re.escape(p) + r'(?![A-Za-z])', re.I)


_COMPILED = {g: {t: [(p, _phrase_re(p)) for p in ps] for t, ps in d.items()} for g, d in TAGS.items()}


def derive_tags(text):
    out = {g: {} for g in TAGS}
    if not text:
        return out
    for g, d in _COMPILED.items():
        for tag, pats in d.items():
            ev = sorted({m.group(0) for p, rx in pats for m in rx.finditer(text)})
            if ev:
                out[g][tag] = ev
    return out


def supplied_sha256(supplied):
    core = {k: supplied.get(k) for k in ('id', 'stage_name', 'profile', 'height', 'backstory')}
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def build_profile(slot, source_sha):
    sup = slot['supplied']
    complete = slot['profile_status'] == 'complete'
    fields = list(TO_FILL_FIELDS) + ([] if complete else INCOMPLETE_ONLY_FIELDS)
    doc = {
        'schema': PROFILE_SCHEMA,
        'id': slot['id'], 'number': slot['number'],
        'category': slot['category'], 'category_label': slot['category_label'],
        'age_category': slot['age_category'], 'is_minor': slot['is_minor'],
        'gender_presentation': slot['gender_presentation'], 'gender_presentation_source': slot['gender_presentation_source'],
        'profile_status': slot['profile_status'],
        'incomplete_reason': slot.get('incomplete_reason'),
        'supplied': sup,
        'supplied_sha256': supplied_sha256(sup),
        'source_sha256': source_sha,
        'derived': {
            'height_in': slot['derived'].get('height_in'),
            'tags': derive_tags(sup.get('backstory')),
            'tags_note': 'Each tag lists the words from the supplied backstory that it was taken from.',
        },
        'to_fill': {k: {'label': lbl, 'value': None, 'status': 'to_fill', 'source': None} for k, lbl in fields},
        'wardrobe_variations': [],      # controlled appearance variations, added by a director
        'continuity_references': [],    # approved reference files, pinned by sha256 (identity store)
    }
    return doc


def display_name(doc):
    sup = doc.get('supplied') or {}
    if sup.get('stage_name'):
        return sup['stage_name']
    filled = (doc.get('to_fill') or {}).get('stage_name') or {}
    return filled.get('value') or '(reserved - profile not supplied)'


def castable(doc):
    """An avatar can be cast once its identity basics exist: supplied, or entered later by a director."""
    if doc['profile_status'] == 'complete':
        return True, None
    tf = doc.get('to_fill', {})
    missing = [k for k in ('stage_name', 'profile', 'height', 'backstory') if not (tf.get(k) or {}).get('value')]
    if missing:
        return False, 'incomplete profile: %s not supplied yet' % ', '.join(missing)
    return True, None
