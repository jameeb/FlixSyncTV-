"""Step 1-2 of the casting workflow: find the characters in a script and work out what each role needs.

Reads screenplay format (character cue lines in capitals, dialogue under them) and character introductions in
action lines such as "MAYA (34), a field medic". Everything it infers is kept with the script line it came from,
and the director can override any field before casting (character_overrides).
"""
import re

CUE = re.compile(r"^\s{0,40}([A-Z][A-Z0-9 .'\-]{1,30}?)(\s*\((?:V\.O\.|O\.S\.|O\.C\.|CONT'D|CONT’D)\))*\s*$")
INTRO = re.compile(r"\b([A-Z][A-Z'\-]+(?: [A-Z][A-Z'\-]+)?)\s*\((\d{1,3})\)")
NOT_NAMES = {'INT', 'EXT', 'CUT TO', 'FADE IN', 'FADE OUT', 'DISSOLVE TO', 'THE END', 'CONTINUED', 'SMASH CUT TO',
             'MATCH CUT TO', 'LATER', 'MOMENTS LATER', 'BACK TO SCENE', 'TITLE', 'SUPER', 'INTERCUT', 'MONTAGE', 'END'}
PHYSICAL = {
    'fighting': ['fight', 'fights', 'punch', 'punches', 'kick', 'kicks', 'brawl', 'grapple', 'spar'],
    'sword': ['sword', 'swords', 'blade', 'fencing'], 'running': ['run', 'runs', 'running', 'sprint', 'sprints', 'chase', 'chases', 'flee', 'flees'],
    'climbing': ['climb', 'climbs', 'climbing', 'scale', 'scales'], 'stunts': ['leap', 'leaps', 'jumps', 'flip', 'flips', 'dives', 'crash'],
    'dance': ['dance', 'dances', 'dancing'], 'swimming': ['swim', 'swims', 'swimming'], 'riding': ['rides', 'motorcycle', 'bike'],
    'sports': ['ball', 'soccer', 'basketball', 'game'],
}
EMOTION = {
    'intense': ['screams', 'shouts', 'rage', 'furious', 'sobs', 'breaks down', 'yells'], 'subtle': ['quietly', 'whispers', 'softly', 'barely'],
    'comic': ['laughs', 'jokes', 'grins', 'snorts'], 'warm': ['smiles', 'hugs', 'comforts'], 'cold': ['coldly', 'stares', 'flatly'],
    'vulnerable': ['trembles', 'tears', 'afraid', 'scared'], 'confident': ['smirks', 'strides', 'commands'],
}
FLAGS = {'romance': ['kiss', 'kisses', 'kissing', 'romance', 'romantic', 'lovers', 'in love', 'date', 'flirts'],
         'sexual': ['sex', 'naked', 'nude', 'undress', 'bed together', 'seduce', 'seduces']}


def _words(text, mapping):
    out = {}
    low = text.lower()
    for k, ws in mapping.items():
        ev = [w for w in ws if re.search(r'(?<![a-z])' + re.escape(w) + r'(?![a-z])', low)]
        if ev:
            out[k] = ev
    return out


def read(script_text):
    lines = script_text.replace('\r\n', '\n').split('\n')
    chars, order = {}, []

    def get(name):
        key = re.sub(r'\s+', ' ', name.strip()).upper()
        if key not in chars:
            chars[key] = {'name': key.title(), 'key': key, 'dialogue_lines': 0, 'dialogue_words': 0, 'scenes': set(),
                          'age': None, 'evidence': [], 'action_lines': []}
            order.append(key)
        return chars[key]

    scene = 0
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if re.match(r'^(INT|EXT|INT\./EXT|EXT\./INT)[\. ]', s):
            scene += 1
            i += 1
            continue
        m = CUE.match(ln)
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ''
        if m and s and s == s.upper() and m.group(1).strip() not in NOT_NAMES and nxt and not CUE.match(lines[i + 1]):
            c = get(m.group(1))
            c['scenes'].add(scene)
            j = i + 1
            while j < len(lines) and lines[j].strip():
                t = lines[j].strip()
                if not (t.startswith('(') and t.endswith(')')):
                    c['dialogue_lines'] += 1
                    c['dialogue_words'] += len(t.split())
                    c.setdefault('lines', []).append(t)
                j += 1
            i = j
            continue
        for im in INTRO.finditer(ln):
            nm = im.group(1)
            if nm in NOT_NAMES:
                continue
            c = get(nm)
            c['age'] = int(im.group(2))
            c['evidence'].append(s)
        i += 1

    # Action lines that mention a character feed physical / emotional / content needs.
    names = {k: re.compile(r'(?<![A-Za-z])' + re.escape(k) + r'(?![A-Za-z])', re.I) for k in chars}
    for ln in lines:
        if not ln.strip() or CUE.match(ln):
            continue
        for s in re.split(r'(?<=[.!?])\s+', ln.strip()):      # one sentence at a time, so "A fights. B smiles." stays apart
            for k, rx in names.items():
                if rx.search(s):
                    chars[k]['action_lines'].append(s)

    out = []
    for k in order:
        c = chars[k]
        text = ' '.join(c['action_lines'])
        phys, emo, flags = _words(text, PHYSICAL), _words(text, EMOTION), _words(text + ' ' + ' '.join(c.get('lines', [])), FLAGS)
        dw = c['dialogue_words']
        longest = max((len(t.split()) for t in c.get('lines', [])), default=0)
        dialogue = 'none' if dw == 0 else 'monologue' if longest >= 60 else 'heavy' if dw >= 120 else 'light' if dw < 30 else 'medium'
        out.append({
            'character_id': re.sub(r'[^A-Z0-9]+', '_', k).strip('_'),
            'name': c['name'], 'age': c['age'],
            'dialogue': dialogue, 'dialogue_words': dw, 'dialogue_lines': c['dialogue_lines'],
            'scene_count': len(c['scenes']),
            'role_type': None,
            'physical': sorted(phys), 'emotional_range': sorted(emo), 'content_flags': sorted(flags),
            'evidence': {'intro': c['evidence'][:3], 'physical': phys, 'emotion': emo, 'content': flags},
            'evidence_lines': c['action_lines'][:20] + c.get('lines', [])[:20],
        })
    if out:
        top = max(x['dialogue_words'] + 40 * x['scene_count'] for x in out)
        for x in out:
            w = x['dialogue_words'] + 40 * x['scene_count']
            x['role_type'] = 'lead' if w >= 0.6 * top else 'supporting' if w >= 0.2 * top else 'featured'
    return out
