"""What VISTA has lived through, and what it is allowed to conclude from it.

record()   one generation: what was asked, with which settings, models and references, what was then seen, and what fell short
learn()    a weakness -> change ONE thing -> measure on tuning shots -> measure again on shots it was not tuned on -> keep only if both got better and nothing slipped
settings() what the next video starts with for this project and person: only fixes that passed learn()
recurring() history() successes()   what keeps failing, whether a skill is really going up, what worked
person() recall()   who is known in a project: look, clothing, voice, facts of the story, and which videos they were in

Projects never mix: every call names one. Marks and gates are read, never written. Settings that touch a model, checkpoint or gate are refused here; that needs the
director's approval. Numbers never approve a video either: lessons.Lessons.approve() needs his words.
"""
import json
import re
import time

from .watch import MARK, area

SCHEMA = """
CREATE TABLE IF NOT EXISTS Generations(id INTEGER PRIMARY KEY, project TEXT, video TEXT, scene TEXT, take INT, settings TEXT, models TEXT, refs TEXT, intended TEXT, observed TEXT, measures TEXT, not_measured TEXT, outcome TEXT, at REAL, UNIQUE(project, video, take));
CREATE TABLE IF NOT EXISTS Findings(id INTEGER PRIMARY KEY, gen INT, project TEXT, measure TEXT, area TEXT, value REAL, mark REAL, shots TEXT, source TEXT, cause TEXT, status TEXT, evidence TEXT);
CREATE TABLE IF NOT EXISTS Trials(id INTEGER PRIMARY KEY, project TEXT, measure TEXT, setting TEXT, old TEXT, new TEXT, tune_before REAL, tune_after REAL, held_before REAL, held_after REAL, slipped TEXT, kept INT, why TEXT, at REAL);
CREATE TABLE IF NOT EXISTS Learned(project TEXT, setting TEXT, value TEXT, trial INT, at REAL, PRIMARY KEY(project, setting));
CREATE TABLE IF NOT EXISTS Feedback(id INTEGER PRIMARY KEY, project TEXT, video TEXT, take INT, scene TEXT, shot INT, who TEXT, at_second REAL, words TEXT, kind TEXT, good INT, area TEXT, measures TEXT, at REAL);
CREATE TABLE IF NOT EXISTS Persons(project TEXT, name TEXT, facts TEXT, at REAL, PRIMARY KEY(project, name));
"""
PROTECTED = ('checkpoint', 'weights', 'v3', 'v4', 'v5a', '24m', 'gate', 'mark', 'threshold', 'criteria')
GAIN, SLIP = .03, .03


class Experience:
    def __init__(self, memory):
        self.m = memory
        with memory.db() as c: c.executescript(SCHEMA)

    # ---- every generation
    def record(self, project, video, seen, take=1, scene='', settings=None, models=None, refs=None, intended=None, outcome='waiting'):
        """seen: what watch.watch() returned."""
        J = json.dumps
        with self.m.db() as c:
            old = c.execute("SELECT id FROM Generations WHERE project=? AND video=? AND take=?", (project, video, take)).fetchone()
            if old: raise ValueError(f"{video} take {take} is already on record; history is not rewritten")
            g = c.execute("INSERT INTO Generations(project, video, scene, take, settings, models, refs, intended, observed, measures, not_measured, outcome, at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (project, video, scene, take, J(settings or {}), J(models or {}), J(refs or []), J(intended or []), J(seen['by_shot']), J(seen['measures']), J(seen['not_measured']), outcome, time.time())).lastrowid
            for f in seen['findings']:
                known = c.execute("SELECT kept, id, setting, new FROM Trials WHERE project=? AND measure=? ORDER BY kept DESC, id DESC LIMIT 1", (project, f['measure'])).fetchone()
                fixed = bool(known and known[0] and (settings or {}).get(known[2]) is not None and str((settings or {})[known[2]]) == str(json.loads(known[3]) if isinstance(known[3], str) else known[3]))    # the fix is already in this take
                c.execute("INSERT INTO Findings(gen, project, measure, area, value, mark, shots, source, cause, status, evidence) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (g, project, f['measure'], f['area'], f['value'], f['mark'], J(f['shots']), f['where'], f['cause'], 'confirmed' if known and known[0] and not fixed else 'hypothesis', (f'trial {known[1]} fixed one cause; what is left is not explained' if fixed else f'trial {known[1]}') if known else ''))
        return g

    def outcome(self, project, video, take, words):
        with self.m.db() as c: c.execute("UPDATE Generations SET outcome=? WHERE project=? AND video=? AND take=?", (words, project, video, take))

    def videos(self, project):
        return [dict(r, **{k: json.loads(r[k]) for k in ('settings', 'models', 'refs', 'intended', 'observed', 'measures', 'not_measured')}) for r in self.m.rows("SELECT * FROM Generations WHERE project=? ORDER BY id", (project,))]

    # ---- learning
    def learn(self, project, measure, setting, old, options, test):
        """options: values to try for one setting. test(value, 'tune' | 'held') -> {measure: number} on shots of that split; the two must not share footage.
        -> the trial that decided it. The best option on the tuning shots gets one look at the held-out ones; if it fails there it is dropped, not swapped for the next."""
        if any(w in setting.lower() for w in PROTECTED): raise PermissionError(f"'{setting}' is protected: changing it needs the director's approval")
        who = measure.split(':')[-1]; base = test(old, 'tune'); tried = [(v, test(v, 'tune')) for v in options]; best, got = max(tried, key=lambda q: q[1][measure]); held0 = held1 = None; slipped = []
        for v, q in tried:
            if v != best: self._trial(project, measure, setting, old, v, base[measure], q[measure], None, None, [], 0, 'not the best option')
        if got[measure] < base[measure] + GAIN: return self._trial(project, measure, setting, old, best, base[measure], got[measure], None, None, [], 0, 'no real gain on the tuning shots')
        h0, h1 = test(old, 'held'), test(best, 'held'); held0, held1 = h0[measure], h1[measure]
        slipped = sorted({k for a, b in ((base, got), (h0, h1)) for k in a if k != measure and k in b and b[k] < a[k] - SLIP})
        kept = held1 >= held0 + GAIN / 2 and not slipped
        t = self._trial(project, measure, setting, old, best, base[measure], got[measure], held0, held1, slipped, int(kept), 'better on shots it was not tuned on' if kept else ('something else slipped' if slipped else 'the gain did not carry over to other shots'))
        with self.m.db() as c:
            c.execute("INSERT OR IGNORE INTO Records VALUES('knob',?,?,0,0)", (setting.split('.')[-1], project)); c.execute(f"UPDATE Records SET {'good' if kept else 'bad'}={'good' if kept else 'bad'}+1 WHERE kind='knob' AND name=? AND context=?", (setting.split('.')[-1], project))
            if kept: c.execute("INSERT OR REPLACE INTO Learned VALUES(?,?,?,?,?)", (project, setting, json.dumps(best), t['id'], time.time()))
            c.execute("UPDATE Findings SET status=?, evidence=? WHERE project=? AND measure=? AND status!='confirmed'", ('confirmed' if kept else 'not this', f"trial {t['id']}: {setting} {old} -> {best}", project, measure))
        return t

    def _trial(self, *a):
        project, measure, setting, old, new, tb, ta, hb, ha, slipped, kept, why = a
        with self.m.db() as c: i = c.execute("INSERT INTO Trials(project, measure, setting, old, new, tune_before, tune_after, held_before, held_after, slipped, kept, why, at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (project, measure, setting, json.dumps(old), json.dumps(new), tb, ta, hb, ha, json.dumps(slipped), kept, why, time.time())).lastrowid
        return dict(id=i, measure=measure, setting=setting, old=old, new=new, tune=(tb, ta), held=(hb, ha), slipped=slipped, kept=bool(kept), why=why)

    def settings(self, project): return {r['setting']: json.loads(r['value']) for r in self.m.rows("SELECT setting, value FROM Learned WHERE project=?", (project,))}
    def trials(self, project): return [dict(r, old=json.loads(r['old']), new=json.loads(r['new']), slipped=json.loads(r['slipped'])) for r in self.m.rows("SELECT * FROM Trials WHERE project=? ORDER BY id", (project,))]

    # ---- looking back
    def history(self, project, measure): return [(v['video'], v['take'], v['measures'][measure]) for v in self.videos(project) if measure in v['measures']]
    def recurring(self, project, least=2): return self.m.rows("SELECT measure, COUNT(DISTINCT gen) times, MIN(value) worst FROM Findings WHERE project=? GROUP BY measure HAVING times>=? ORDER BY times DESC", (project, least))
    def unresolved(self, project):
        v = self.videos(project)
        return self.m.rows("SELECT measure, area, value, mark, source, cause, status, evidence FROM Findings WHERE gen=? ORDER BY value/mark", (v[-1]['id'],)) if v else []

    def successes(self, project):
        """What held its mark in the newest video, with the settings that were on."""
        v = self.videos(project)
        return [dict(measure=k, value=x, area=area(k)) for k, x in v[-1]['measures'].items() if x >= MARK[k.split(':')[0]]] if v else []

    def confidence(self, project, measure):
        """How far a finding can be trusted: seen once, seen again, or proven by a kept trial."""
        if self.m.rows("SELECT 1 FROM Trials WHERE project=? AND measure=? AND kept=1", (project, measure)): return 'proven by a test'
        n = len(self.history(project, measure)); return 'seen in %d videos' % n if n > 1 else 'seen once'

    # ---- the director
    def feedback(self, project, video, take, words, second=None, shot=None, who=None):
        """Keep the director's words with the exact shot and person they are about, next to what was measured there. -> what VISTA understood; `unclear` lists what it could not place.
        His word outranks every number: where they disagree, the number is the one that is doubted (see doubted())."""
        v = next((x for x in self.videos(project) if x['video'] == video and x['take'] == take), None)
        if not v: raise KeyError(f"{video} take {take} is not on record")
        if not words.strip(): raise ValueError("feedback needs the director's own words")
        w = words.lower(); shots = v['observed']; unclear = []; t = re.search(r"(?:at |around )?(\d+):(\d\d)|(?:at|around) (\d+(?:\.\d+)?) ?s", w)
        if second is None and t: second = int(t[1]) * 60 + int(t[2]) if t[1] else float(t[3])
        if shot is None and (m := re.search(r"shot (\d+)", w)): shot = int(m[1])
        names = {s['who'].lower() for s in shots}; who = who or next((n for n in names if re.search(rf"\b{n}\b", w)), None)
        if shot is None and second is not None: shot = next((s['shot'] for s in shots if s['start'] <= second < s['end']), None)
        if shot is not None and not any(s['shot'] == shot for s in shots): unclear.append(f'there is no shot {shot}'); shot = None
        if who is None and shot is not None: who = next(s['who'] for s in shots if s['shot'] == shot)
        good = 1 if re.search(r"\b(natural|good|great|better|improved|pass|approved|perfect|love|right|convincing|best)\b", w) else 0 if re.search(r"\b(fake|wrong|worse|bad|stiff|off|weird|unnatural|issue|problem|not|doesn'?t|isn'?t|should|needs?|too)\b", w) else None
        if re.search(r"\b(not|isn'?t|doesn'?t|don'?t|never|no longer) (\w+ ){0,3}(natural|good|great|better|right|convincing|like)\b|unnatural|\bworse\b|should be", w): good = 0
        kind = next((k for k, p in (('worse than before', r"\bworse\b"), ('better than before', r"\bbetter\b|improved"), ('should do something else', r"should be|supposed to|instead"), ('likeness', r"look like|looks like|likeness|same (person|face)|reference"), ('camera', r"camera|framing|zoom|angle|cut\b"), ('voice', r"lips?|mouth|voice|sound|word"), ('acting', r"acting|fake|emotion|expression|eyes?|brow|blink|stare"), ('hands', r"hands?|arm|writ|draw|hold|grip|pick"), ('movement', r"mov|walk|stiff|slid|shift|natural|speed|fast|slow")) if re.search(p, w)), 'general')
        group = {'likeness': ('identity', 'wardrobe_same'), 'camera': ('camera_path', 'framing', 'cuts_as_planned'), 'voice': ('lips',), 'acting': ('brows', 'blinks', 'lips', 'head_path'), 'hands': ('hand_path', 'hand_area', 'hands_planted', 'ink'), 'movement': ('head_path', 'smooth_moves', 'face_steady')}
        ms = [k for k in group.get(kind, next((g for q, g in group.items() if re.search({'likeness': 'face', 'camera': 'camera', 'voice': r'lip|mouth|voice', 'acting': r'acting|eye', 'hands': r'hand|arm|writ', 'movement': 'mov'}[q], w)), ())) if any(x.split(':')[0] == k for x in v['measures'])]
        if good is None: unclear.append('whether this is praise or a problem')
        if shot is None and who is None: unclear.append('which shot or person')
        with self.m.db() as c:
            i = c.execute("INSERT INTO Feedback(project, video, take, scene, shot, who, at_second, words, kind, good, area, measures, at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (project, video, take, v['scene'], shot, who, second, words, kind, good, area(ms[0]) if ms else '', json.dumps(ms), time.time())).lastrowid
        here = [s for s in shots if (shot is None or s['shot'] == shot) and (who is None or s['who'].lower() == who)]
        for k in ms:                                                                     # each measure earns or loses trust by whether it agreed with him
            x = [s[k] for s in here if isinstance(s.get(k), (int, float))] or [q for n, q in v['measures'].items() if n.split(':')[0] == k and (':' not in n or n.split(':')[1] == who)]
            if x and good is not None: self.m.record('measure', k, (min(x) >= MARK[k]) == bool(good), project)
        return dict(id=i, shot=shot, who=who, kind=kind, good=None if good is None else bool(good), measures=ms, unclear=unclear)

    def heard(self, project): return [dict(r, measures=json.loads(r['measures'])) for r in self.m.rows("SELECT * FROM Feedback WHERE project=? ORDER BY id", (project,))]

    def doubted(self, project):
        """Measures that said 'fine' where the director saw a problem, or the reverse, more often than they agreed with him."""
        return [dict(measure=r['name'], agreed=r['good'], disagreed=r['bad']) for r in self.m.rows("SELECT name, good, bad FROM Records WHERE kind='measure' AND context=? AND bad>good", (project,))]

    # ---- comparing and advising
    def explain(self, project, a=None, b=None, slack=.02):
        """What changed between two takes and why, with proof where there is any."""
        V = self.videos(project)
        if len(V) < 2: return None
        old, new = a or V[-2], b or V[-1]; T = [t for t in self.trials(project) if t['kept']]; out = dict(better=[], worse=[], same=[], changed={k: [old['settings'].get(k), v] for k, v in new['settings'].items() if old['settings'].get(k) != v})
        for k, v in new['measures'].items():
            if k not in old['measures']: continue
            d = v - old['measures'][k]; why = [t for t in T if (t['measure'] == k or t['measure'].split(':')[0] == k) and t['setting'] in out['changed'] and out['changed'][t['setting']][1] == t['new']]
            out['better' if d > slack else 'worse' if d < -slack else 'same'].append(dict(measure=k, was=old['measures'][k], now=v, because=[f"{t['setting']} {t['old']} -> {t['new']}" for t in why] if d > slack else [], proof='tested on other shots too' if why and d > slack else 'not proven' if abs(d) > slack else ''))
        out['back_below_mark'] = [x['measure'] for x in out['worse'] if x['now'] < MARK[x['measure'].split(':')[0]] <= x['was']]; return out

    def advise(self, project):
        """One suggestion for each thing the newest video still gets wrong, or the director objected to. Built from what was tried before, here and on other people; a dropped fix is never suggested again."""
        T, S, out = self.trials(project), self.settings(project), []; V = self.videos(project); last = V[-1] if V else None; people = {s['who'] for s in last['observed']} if last else set()
        said = [f for f in self.heard(project) if f['good'] == 0 and last and (f['video'], f['take']) == (last['video'], last['take'])]
        todo = [(u['measure'], u['cause'], u['status'], False) for u in self.unresolved(project)] + [(m, f['words'], 'director', True) for f in said for m in f['measures'] or ['']]
        for m, cause, status, his in todo:
            b, _, who = m.partition(':'); done = {(t['setting'], json.dumps(t['new'])) for t in T if not t['kept'] and t['tune_after'] is not None}; tips = []
            for t in T:
                if t['kept'] and t['measure'].split(':')[0] == b:
                    src, _, knob = t['setting'].partition('.')
                    for p in ([who] if who else sorted(people)):
                        if p != src and f'{p}.{knob}' not in S and (f'{p}.{knob}', json.dumps(t['new'])) not in done: tips.append(dict(setting=f'{p}.{knob}', value=t['new'], basis=f"it worked on {src} ({t['held_before']:.2f} -> {t['held_after']:.2f}); not tested on {p}"))
            tips.sort(key=lambda q: self.m.trust('knob', q['setting'].split('.')[-1], project), reverse=True)
            out.append(dict(measure=m, why=cause, status=status, from_director=his, suggestion=tips[0] if tips else None, note='' if tips else 'nothing that worked before applies: look at the shot by eye and find the cause first'))
        return sorted(out, key=lambda x: not x['from_director'])

    def techniques(self, project=None):
        """What has been proven, for a NEW production: the knob and how often it helped, without any project's people, looks or values taken over. Things to test there, not settings to copy."""
        g = {}
        for t in self.m.rows("SELECT project, measure, setting, kept FROM Trials WHERE held_after IS NOT NULL AND project!=?", (project or '',)): k = (t['setting'].split('.')[-1], t['measure'].split(':')[0]); g.setdefault(k, []).append(t['kept'])
        return [dict(knob=k, helps=m, worked=sum(v), tried=len(v), universal=False) for (k, m), v in sorted(g.items(), key=lambda q: -sum(q[1])) if sum(v)]

    # ---- who is who
    def person(self, project, name, **facts):
        have = self.recall(project, name) or {}; have.update(facts)
        with self.m.db() as c: c.execute("INSERT OR REPLACE INTO Persons VALUES(?,?,?,?)", (project, name.lower(), json.dumps(have), time.time()))

    def recall(self, project, name):
        r = self.m.rows("SELECT facts FROM Persons WHERE project=? AND name=?", (project, name.lower())); f = json.loads(r[0]['facts']) if r else None
        if f is not None: f['videos'] = [f"{v['video']} take {v['take']}" for v in self.videos(project) if any(s['who'].lower() == name.lower() for s in v['observed'])]
        return f

    # ---- travels with the project
    def save(self, path):
        T = ('Generations', 'Findings', 'Trials', 'Learned', 'Persons', 'Feedback')
        with open(path, 'w', encoding='utf-8') as f: json.dump({t: self.m.rows(f"SELECT * FROM {t}") for t in T}, f, indent=1)

    def load(self, path):
        """Into an empty memory only: two histories are never blended."""
        if self.m.rows("SELECT 1 FROM Generations LIMIT 1"): return self
        with open(path, encoding='utf-8') as f: d = json.load(f)
        with self.m.db() as c:
            for t, rows in d.items():
                for r in rows: c.execute(f"INSERT OR REPLACE INTO {t}({','.join(r)}) VALUES({','.join('?' * len(r))})", tuple(r.values()))
        return self
