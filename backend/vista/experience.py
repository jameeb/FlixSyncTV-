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
import time

from .watch import MARK, area

SCHEMA = """
CREATE TABLE IF NOT EXISTS Generations(id INTEGER PRIMARY KEY, project TEXT, video TEXT, scene TEXT, take INT, settings TEXT, models TEXT, refs TEXT, intended TEXT, observed TEXT, measures TEXT, not_measured TEXT, outcome TEXT, at REAL, UNIQUE(project, video, take));
CREATE TABLE IF NOT EXISTS Findings(id INTEGER PRIMARY KEY, gen INT, project TEXT, measure TEXT, area TEXT, value REAL, mark REAL, shots TEXT, source TEXT, cause TEXT, status TEXT, evidence TEXT);
CREATE TABLE IF NOT EXISTS Trials(id INTEGER PRIMARY KEY, project TEXT, measure TEXT, setting TEXT, old TEXT, new TEXT, tune_before REAL, tune_after REAL, held_before REAL, held_after REAL, slipped TEXT, kept INT, why TEXT, at REAL);
CREATE TABLE IF NOT EXISTS Learned(project TEXT, setting TEXT, value TEXT, trial INT, at REAL, PRIMARY KEY(project, setting));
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
                known = c.execute("SELECT kept, id FROM Trials WHERE project=? AND measure=? ORDER BY kept DESC, id DESC LIMIT 1", (project, f['measure'])).fetchone()
                c.execute("INSERT INTO Findings(gen, project, measure, area, value, mark, shots, source, cause, status, evidence) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (g, project, f['measure'], f['area'], f['value'], f['mark'], J(f['shots']), f['where'], f['cause'], 'confirmed' if known and known[0] else 'hypothesis', f'trial {known[1]}' if known else ''))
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
        T = ('Generations', 'Findings', 'Trials', 'Learned', 'Persons')
        with open(path, 'w', encoding='utf-8') as f: json.dump({t: self.m.rows(f"SELECT * FROM {t}") for t in T}, f, indent=1)

    def load(self, path):
        """Into an empty memory only: two histories are never blended."""
        if self.m.rows("SELECT 1 FROM Generations LIMIT 1"): return self
        with open(path, encoding='utf-8') as f: d = json.load(f)
        with self.m.db() as c:
            for t, rows in d.items():
                for r in rows: c.execute(f"INSERT OR REPLACE INTO {t}({','.join(r)}) VALUES({','.join('?' * len(r))})", tuple(r.values()))
        return self
