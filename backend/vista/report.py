"""The report VISTA writes after watching a video: twelve parts, seven scores kept apart, no overall score."""
from .dashboard import name
from .watch import AREAS, MARK

SEVEN = {'Acting': ('acting', 'interaction'), 'Motion': ('motion',), 'Identity': ('identity', 'wardrobe_same'), 'Continuity': ('background_kept', 'clean_edges', 'light_same'), 'Cinematography': ('camera',), 'Sound': ('sound',), 'Storytelling': ('story',)}


def scores(m):
    """{category: {'weakest': (measure, value, mark), 'passes': n, 'of': n}}. A category is shown by its weakest measure, never by an average."""
    out = {}
    for c, parts in SEVEN.items():
        keys = [k for k in m if any(k.split(':')[0] in AREAS.get(p, (p,)) for p in parts)]
        if keys: w = min(keys, key=lambda k: m[k] / MARK[k.split(':')[0]]); out[c] = dict(weakest=(w, m[w], MARK[w.split(':')[0]]), passes=sum(m[k] >= MARK[k.split(':')[0]] for k in keys), of=len(keys))
        else: out[c] = None
    return out


def write(ex, project):
    """-> (dict with the twelve parts, the same as Markdown)"""
    V = ex.videos(project)
    if not V: raise KeyError(f"nothing on record for {project}")
    v = V[-1]; m = v['measures']; ok = lambda k: m[k] >= MARK[k.split(':')[0]]; U = ex.unresolved(project); D = ex.explain(project); T = ex.trials(project); F = [f for f in ex.heard(project) if (f['video'], f['take']) == (v['video'], v['take'])]
    plan = [f"{x['start']:.1f}-{x['end']:.1f} s, {x['who'].title()}, {x['size']}: {x.get('why', '')}" for x in v['intended'] if 'start' in x] + [f"{x['who'].title()}: {', '.join(x['actions'])}. Says: \"{x['line']}\"" for x in v['intended'] if 'line' in x]
    saw = []
    for s in v['observed']:
        b = [f"head followed the plan {s['head_path']:.2f}" if s.get('head_path') is not None else 'head nearly still as planned']
        if s.get('lips') is not None: b.append(f"lips matched the words {s['lips']:.2f}")
        if s.get('hand_path') is not None: b.append(f"hand followed the plan {s['hand_path']:.2f}")
        if s.get('ink') is not None: b.append(f"ink where the pen went {s['ink']:.2f}")
        if s.get('blinks_planned'): b.append(f"{s['blinks_seen']} of {s['blinks_planned']} blinks seen")
        if s.get('frozen'): b.append('NOBODY MOVES')
        saw.append(f"Shot {s['shot']} ({s['who'].title()}): " + ', '.join(b))
    line = lambda k: f"{name(k)}: {m[k]:.2f} (needs {MARK[k.split(':')[0]]:.2f})"; tested = [t for t in T if t['held_after'] is not None]
    P = {'1. What it was supposed to show': plan or ['No plan was recorded.'], '2. What actually happened': saw, '3. What worked': [line(k) for k in m if ok(k)], '4. What failed': [line(k) for k in m if not ok(k)] or ['Nothing measured is below its mark.'],
         '5. Technically correct': [line(k) for k in m if ok(k) and k.split(':')[0] in ('cuts_as_planned', 'framing', 'no_jumps', 'not_frozen', 'loudness_ok', 'words_heard', 'edit_holds', 'camera_path')] + ['Being technically correct does not make a performance convincing. See parts 6 and 12.'],
         '6. What still looks unnatural': [f"Director: \"{f['words']}\"" + (f" (shot {f['shot']})" if f['shot'] is not None else '') for f in F if f['good'] == 0] or ['The director has not commented on this take. VISTA cannot judge this alone.'],
         '7. Likely causes': [f"{name(u['measure'])}: {u['source']}: {u['cause']}" for u in U] or ['None open.'], '8. Confirmed or guess': [f"{name(u['measure'])}: {dict(confirmed='CONFIRMED', hypothesis='GUESS').get(u['status'], 'RULED OUT, cause unknown')}{' by ' + u['evidence'] if u['evidence'] else ''}" for u in U] + [f"{name(t['measure'])}: CONFIRMED by test {t['id']} ({t['setting']} {t['old']} -> {t['new']})" for t in T if t['kept']],
         '9. Recommended corrections': [f"{name(a['measure']) if a['measure'] else 'Director'}: " + (f"try {a['suggestion']['setting']} = {a['suggestion']['value']}; {a['suggestion']['basis']}" if a['suggestion'] else a['note']) for a in ex.advise(project)] or ['None.'],
         '10. After corrections': ([f"{name(x['measure'])}: {x['was']:.2f} -> {x['now']:.2f}, {x['proof']}" for x in D['better']] + [f"WORSE {name(x['measure'])}: {x['was']:.2f} -> {x['now']:.2f}" for x in D['worse']] + [f"{len(D['same'])} about the same"]) if D else ['First take: nothing to compare with.'],
         '11. Lessons kept': [f"{t['setting']} = {t['new']} for {name(t['measure'])}: {t['held_before']:.2f} -> {t['held_after']:.2f} on shots it was not tuned on" for t in tested if t['kept']] + [f"Dropped: {t['setting']} = {t['new']}: {t['why']}" + (f" ({', '.join(t['slipped'])})" if t['slipped'] else '') for t in tested if not t['kept']],
         '12. What VISTA cannot say': v['not_measured'] + [f"{x['measure']} has disagreed with the director {x['disagreed']} of {x['agreed'] + x['disagreed']} times" for x in ex.doubted(project)] + ['Only the director approves a video.']}
    S = scores(m); md = [f"# {v['video']}, take {v['take']}", '', '| Score | Weakest part | Value | Needs | Passing |', '|---|---|---|---|---|'] + [f"| {c} | {name(x['weakest'][0])} | {x['weakest'][1]:.2f} | {x['weakest'][2]:.2f} | {x['passes']} of {x['of']} |" if x else f'| {c} | not measured | | | |' for c, x in S.items()] + ['', 'No overall score: a weak part must not hide behind a strong one.']
    for t, rows in P.items(): md += ['', f'## {t}'] + [f'- {r}' for r in rows]
    return dict(scores=S, parts=P), '\n'.join(md) + '\n'
