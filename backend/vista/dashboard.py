"""One page that shows whether VISTA is getting better, skill by skill, from its own records. No overall score."""
import html
from datetime import datetime

from .watch import MARK, area

CSS = """:root{--bg:#f6f7f9;--card:#fff;--ink:#161a22;--mute:#5b6473;--line:#dfe3ea;--good:#0f7a4d;--bad:#b3361e;--bar:#3b5bdb;--old:#aeb8cc}
@media (prefers-color-scheme:dark){:root{--bg:#11141a;--card:#1a1f28;--ink:#eceff4;--mute:#9aa5b8;--line:#2c3442;--good:#4fd18f;--bad:#ff8a70;--bar:#8aa2ff;--old:#4b566b;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif;padding:24px 16px 60px}main{max-width:820px;margin:auto}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 10px}p{margin:4px 0;color:var(--mute)}
.c{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0}.r{padding:10px 0;border-top:1px solid var(--line)}.r:first-child{border:0;padding-top:0}.t{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}.t b{font-weight:600}
.b{position:relative;height:9px;background:var(--line);border-radius:5px;margin:5px 0;overflow:visible}.b i{position:absolute;left:0;top:0;bottom:0;border-radius:5px;background:var(--bar)}.b.o{height:5px}.b.o i{background:var(--old)}.b u{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--ink)}
.good{color:var(--good)}.bad{color:var(--bad)}small{color:var(--mute);font-size:14px}ul{margin:6px 0;padding-left:20px}"""
NAMES = dict(lips='Lips follow the words', head_path='Head moves as directed', hand_path='Hands move as directed', blinks='Blinks can be seen', no_jumps='No jumps inside a shot', not_frozen='Nobody is frozen', face_steady='Face keeps its shape', cuts_as_planned='Cuts where they were planned',
             framing='Faces stay in frame', sharp_faces='Faces are sharp', identity='Same face as the portrait', background_kept='Real room kept behind them', clean_edges='No scraps around people', brows='Brows move as directed', hand_area='Little invented around moving hands', hands_planted='Resting hands stay put', ink='Ink appears where the pen goes', smooth_moves='Moves speed up and slow down like a person', camera_path='Camera moves as planned', light_same='Same light on the face', wardrobe_same='Same clothes', words_heard='Every word can be heard', loudness_ok='Sound level is right', edit_holds='Edit follows the rules')
KNOBS = dict(melt='width of wall repainted around the head', size='how far the mouth opens', travel='how far the writing hand travels', inset='how close to the corners the mouth opens', taper='how the opening narrows', lean='which side opens more')


def name(k): b, _, w = k.partition(':'); return NAMES.get(b, b) + (f' ({w.title()})' if w else '')


def page(ex, project, title):
    V = ex.videos(project); e = html.escape
    if not V: return '<p>Nothing on record yet.</p>'
    new, old = V[-1], V[-2] if len(V) > 1 else None; o = [f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} progress</title><style>{CSS}</style><main><h1>{e(title)}: is it getting better?</h1>']
    M, P = new['measures'], old['measures'] if old else {}; up = [k for k in M if k in P and M[k] > P[k] + .02]; down = [k for k in M if k in P and M[k] < P[k] - .02]; short = [k for k in M if M[k] < MARK[k.split(':')[0]]]
    o.append(f"<p>Take {new['take']}, watched {datetime.fromtimestamp(new['at']).strftime('%b %d, %Y')}. " + (f"Against take {old['take']}: {len(up)} better, {len(down)} worse, {len(M) - len(up) - len(down)} about the same. " if old else 'First take on record. ') + (f'{len(short)} below the pass mark.' if short else 'Nothing below the pass mark.') + '</p><p>Upper bar: this take. Thin bar: the one before. Upright line: pass mark.</p>')
    for a in dict.fromkeys(area(k) for k in M):
        o.append(f'<h2>{a.title()}</h2><div class="c">')
        for k in [k for k in M if area(k) == a]:
            m = MARK[k.split(':')[0]]; v = M[k]; d = v - P[k] if k in P else None; ch = '' if d is None else f' <span class="{"good" if d > .02 else "bad" if d < -.02 else ""}">{"up" if d > .02 else "down" if d < -.02 else "same"}{f" {abs(d) * 100:.0f}" if abs(d) > .02 else ""}</span>'; w = lambda x: max(0, min(100, x * 100))
            o.append(f'<div class="r"><div class="t"><b>{e(name(k))}</b><span class="{"good" if v >= m else "bad"}">{v * 100:.0f} of 100, {"passes" if v >= m else "short"}</span></div><div class="b"><i style="width:{w(v):.0f}%"></i><u style="left:min({w(m):.0f}%,calc(100% - 2px))"></u></div>' + (f'<div class="b o"><i style="width:{w(P[k]):.0f}%"></i></div>' if k in P else '') + f'<small>Pass mark {m * 100:.0f}.{ch} Confidence: {ex.confidence(project, k)}.</small></div>')
        o.append('</div>')
    T = ex.trials(project); kept = [t for t in T if t['kept']]; lost = [t for t in T if t['tune_after'] is not None and not t['kept'] and t['why'] != 'not the best option']
    say = lambda t: f"{e(name(t['measure']))}: changed {e(KNOBS.get(t['setting'].split('.')[-1], t['setting']))} from {t['old']} to {t['new']}"
    o.append(f'<h2>Fixes proven by a test</h2><div class="c"><ul>' + ''.join(f"<li>{say(t)}. On shots it was not tuned on: {t['held_before'] * 100:.0f} to {t['held_after'] * 100:.0f}.</li>" for t in kept) + ('' if kept else '<li>None yet.</li>') + '</ul></div>')
    o.append(f'<h2>Fixes tried and dropped</h2><div class="c"><ul>' + ''.join(f"<li>{say(t)}. Dropped: {e(t['why'])}{' (' + e(', '.join(t['slipped'])) + ')' if t['slipped'] else ''}.</li>" for t in lost) + ('' if lost else '<li>None.</li>') + f"</ul><small>{len(T) - len(kept) - len(lost)} other settings were tried and were not the best option.</small></div>")
    o.append('<h2>Still weak</h2><div class="c"><ul>' + ''.join(f"<li>{e(name(f['measure']))}: {f['value'] * 100:.0f}, needs {f['mark'] * 100:.0f}. {'Confirmed cause' if f['status'] == 'confirmed' else 'Ruled out so far' if f['status'] == 'not this' else 'Likely cause, not proven'}: {e(f['cause'])}.</li>" for f in ex.unresolved(project)) + ('' if ex.unresolved(project) else '<li>Nothing measured is below its mark.</li>') + '</ul></div>')
    rec = ex.recurring(project)
    if rec: o.append('<h2>Keeps coming back</h2><div class="c"><ul>' + ''.join(f"<li>{e(name(r['measure']))}: short in {r['times']} takes, worst {r['worst'] * 100:.0f}.</li>" for r in rec) + '</ul></div>')
    o.append('<h2>What VISTA cannot judge</h2><div class="c"><ul>' + ''.join(f'<li>{e(x)}</li>' for x in new['not_measured']) + '</ul><small>These need the director. No number here approves a video.</small></div></main></html>'); return ''.join(o)
