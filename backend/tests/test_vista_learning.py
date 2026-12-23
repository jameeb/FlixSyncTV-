"""Does VISTA remember, explain, advise, notice a step back and listen to the director? Uses the real record of The Pitch. Run: python tests/test_vista_learning.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from vista import report, watch as V
from vista.experience import Experience
from vista.memory import ProductionMemory
res = []; P = 'the_pitch'; HERE = os.path.join(os.path.dirname(__file__), '..', 'vista', 'experience_the_pitch.json')
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" - {d}"), flush=True)
with tempfile.TemporaryDirectory() as d:
    E = Experience(ProductionMemory(d)).load(HERE); vs = E.videos(P); one, two = vs[0], vs[1]
    check("it remembers take 1 and take 2 of The Pitch, with plan, settings and what was seen", [v['take'] for v in vs[:2]] == [1, 2] and two['observed'] and two['intended'] and two['settings'])
    x = E.explain(P, one, two); by = {q['measure']: q for q in x['better']}
    check("it can say what got better between them and why", 'lips:marcus' in by and by['lips:marcus']['because'] == ['marcus.size 1.0 -> 1.5'] and 'other shots' in by['lips:marcus']['proof'], x['better']); check("and that nothing got worse", x['worse'] == [], x['worse'])
    check("a gain no test explains is called not proven", all(q['proof'] == 'not proven' for q in x['better'] if not q['because']))
    bad = json.loads(json.dumps(two)); bad['measures']['lips:marcus'] = .55; bad['settings']['marcus.size'] = 1.0; y = E.explain(P, two, bad); check("a step back is caught, and that it fell below its mark", [q['measure'] for q in y['worse']] == ['lips:marcus'] and y['back_below_mark'] == ['lips:marcus'], y)
    m = {'background_kept:nora': .70, 'lips:nora': .60, 'blinks': 1.}; obs = [dict(shot=0, who='nora', start=0., end=3., head_path=.99, lips=.60, identity=.95), dict(shot=1, who='marcus', start=3., end=6., head_path=.99, identity=.70, lips=.90)]
    E.record(P, 'New Scene', dict(measures={**m, 'identity': .95}, by_shot=obs, findings=V.findings({**m, 'identity': .95}, obs), not_measured=['acting: emotional truth']), take=1); a = {q['measure']: q for q in E.advise(P)}
    check("on a new shot with a new person it suggests what worked before, and says it is untested there", a['background_kept:nora']['suggestion']['setting'] == 'nora.melt' and 'not tested on nora' in a['background_kept:nora']['suggestion']['basis'], a)
    E.learn(P, 'background_kept:nora', 'nora.melt', .115, [a['background_kept:nora']['suggestion']['value']], lambda v, s: {'background_kept:nora': .7}); a = {q['measure']: q for q in E.advise(P)}; g = a['background_kept:nora']['suggestion']; check("a fix that failed on her is not suggested again", g is None or g['value'] != E.trials(P)[-1]['new'], g)
    f = E.feedback(P, 'New Scene', 1, "The character does not look like the reference at 0:04"); check("the director's note lands on the right shot, person and measure", f['shot'] == 1 and f['who'] == 'marcus' and f['kind'] == 'likeness' and f['good'] is False and 'identity' in f['measures'], f)
    f = E.feedback(P, 'New Scene', 1, "This acting looks fake, shot 0"); check("a fake performance is a problem even where the numbers pass", f['good'] is False and f['who'] == 'nora' and f['kind'] == 'acting', f)
    for words, good in (("This movement looks natural", True), ("The camera movement is wrong", False), ("This version is worse than the previous version", False), ("This correction improved the shot", True), ("The character should be doing something different", False), ("the hand does not look natural", False)): q = E.feedback(P, 'New Scene', 1, words, shot=0); check(f"'{words}' is understood", q['good'] is good, q)
    q = E.feedback(P, 'New Scene', 1, "hmm"); check("what it does not understand it says, it does not guess", len(q['unclear']) == 2, q)
    check("where he and a number disagree, the number is doubted", any(x['measure'] == 'blinks' for x in E.doubted(P)), E.doubted(P)); check("his objections come first in the advice", E.advise(P)[0]['from_director'])
    r, md = report.write(E, P); check("the report has all twelve parts and seven separate scores", len(r['parts']) == 12 and len(r['scores']) == 7 and all(r['parts'].values()), {k: len(v) for k, v in r['parts'].items()}); check("one weak part is shown even if the rest is perfect", r['scores']['Acting']['weakest'][0] == 'lips:nora', r['scores']['Acting']); check("there is no overall score", 'No overall score' in md)
    t = E.techniques('another_film'); check("a new production is told what to test, with no names, looks or values", t and not any(w in json.dumps(t) for w in ('marcus', 'victor', 'daniel')) and all('value' not in q for q in t), t); check("and starts with none of this project's settings, people or notes", E.settings('another_film') == {} and E.recall('another_film', 'marcus') is None and E.heard('another_film') == [])
    E.save(d + '/s.json'); N = Experience(ProductionMemory(d + '/n')).load(d + '/s.json'); check("notes and lessons are still there in a later session", len(N.heard(P)) == len(E.heard(P)) and N.settings(P) == E.settings(P))
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
