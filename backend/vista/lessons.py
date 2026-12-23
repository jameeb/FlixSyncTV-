"""Each video starts from the best one so far.

  approve()     the director passed a video: its settings become the floor for that kind of work, its measurements become the marks to hold
  note()        something the director said was wrong becomes a standing rule, with a measurement where there is one
  start()       what the next video begins with: the floor's settings plus every rule learned, from any video of that kind
  compare()     holds a new video against the floor: what got better, what slipped, which rules were not checked
  save() load() one plain file that travels with the project, so any session or machine starts from the same floor
  reject()      a video that was not good enough stays on record and changes no settings

The director alone decides what is better. Numbers can stop a video that slipped; they can never pass one: a new floor needs his approval.
"""
import json
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS Videos(name TEXT PRIMARY KEY, kind TEXT, settings TEXT, marks TEXT, verdict TEXT, said TEXT, at REAL);
CREATE TABLE IF NOT EXISTS Lessons(id INTEGER PRIMARY KEY, kind TEXT, rule TEXT, measure TEXT, least REAL, most REAL, video TEXT, at REAL, UNIQUE(kind, rule));
"""


class Lessons:
    def __init__(self, memory):
        self.m = memory
        with memory.db() as c: c.executescript(SCHEMA)

    def _put(self, name, kind, settings, marks, verdict, said):
        with self.m.db() as c: c.execute("INSERT OR REPLACE INTO Videos VALUES(?,?,?,?,?,?,?)", (name, kind, json.dumps(settings), json.dumps(marks), verdict, said, time.time()))

    def tried(self, name, kind, settings, marks): self._put(name, kind, settings, marks, "waiting", "")

    def _judge(self, name, verdict, said):
        if not said.strip(): raise ValueError("a verdict needs the director's own words")
        r = self.m.rows("SELECT 1 FROM Videos WHERE name=?", (name,))
        if not r: raise KeyError(name)
        with self.m.db() as c: c.execute("UPDATE Videos SET verdict=?, said=?, at=? WHERE name=?", (verdict, said, time.time(), name))

    def approve(self, name, said): self._judge(name, "approved", said)
    def reject(self, name, said): self._judge(name, "rejected", said)

    def note(self, kind, rule, video="", measure=None, least=None, most=None):
        with self.m.db() as c: c.execute("INSERT OR REPLACE INTO Lessons(kind, rule, measure, least, most, video, at) VALUES(?,?,?,?,?,?,?)", (kind, rule, measure, least, most, video, time.time()))

    def best(self, kind):
        r = self.m.rows("SELECT * FROM Videos WHERE kind=? AND verdict='approved' ORDER BY at DESC LIMIT 1", (kind,))
        return dict(r[0], settings=json.loads(r[0]["settings"]), marks=json.loads(r[0]["marks"])) if r else None

    def rules(self, kind): return self.m.rows("SELECT rule, measure, least, most, video FROM Lessons WHERE kind IN (?, 'all') ORDER BY id", (kind,))

    def start(self, kind, **changes):
        b = self.best(kind); return {"from": b["name"] if b else None, "settings": {**(b["settings"] if b else {}), **changes}, "changed": sorted(changes), "rules": [r["rule"] for r in self.rules(kind)]}

    def compare(self, kind, marks, slack=.03):
        """marks: {measure: number}, higher is better. A measurement that is missing is reported, never counted as fine."""
        b = self.best(kind); better, slipped, missing = [], [], []
        for k, v in (b["marks"] if b else {}).items():
            if k not in marks: missing.append(k)
            elif marks[k] < v - slack * max(abs(v), 1e-9): slipped.append(dict(measure=k, was=v, now=marks[k]))
            elif marks[k] > v + slack * max(abs(v), 1e-9): better.append(dict(measure=k, was=v, now=marks[k]))
        by_eye = []
        for r in self.rules(kind):
            m = r["measure"]
            if not m: by_eye.append(r["rule"])
            elif m not in marks: missing.append(m)
            elif (r["least"] is not None and marks[m] < r["least"]) or (r["most"] is not None and marks[m] > r["most"]): slipped.append(dict(measure=m, rule=r["rule"], now=marks[m], least=r["least"], most=r["most"]))
        return {"floor": b["name"] if b else None, "holds": not slipped and not missing, "better": better, "slipped": slipped, "missing": sorted(set(missing)), "check_by_eye": by_eye}

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f: json.dump({"videos": [dict(r, settings=json.loads(r["settings"]), marks=json.loads(r["marks"])) for r in self.m.rows("SELECT * FROM Videos ORDER BY at")], "lessons": self.m.rows("SELECT kind, rule, measure, least, most, video, at FROM Lessons ORDER BY id")}, f, indent=1, ensure_ascii=False)

    def load(self, path):
        """Adds what the file knows. Something newer already here is kept."""
        with open(path, encoding="utf-8") as f: d = json.load(f)
        have = {r["name"]: r["at"] for r in self.m.rows("SELECT name, at FROM Videos")}; rules = {(r["kind"], r["rule"]): r["at"] for r in self.m.rows("SELECT kind, rule, at FROM Lessons")}
        with self.m.db() as c:
            for v in d["videos"]:
                if have.get(v["name"], -1) < v["at"]: c.execute("INSERT OR REPLACE INTO Videos VALUES(?,?,?,?,?,?,?)", (v["name"], v["kind"], json.dumps(v["settings"]), json.dumps(v["marks"]), v["verdict"], v["said"], v["at"]))
            for r in d["lessons"]:
                if rules.get((r["kind"], r["rule"]), -1) < r["at"]: c.execute("INSERT OR REPLACE INTO Lessons(kind, rule, measure, least, most, video, at) VALUES(?,?,?,?,?,?,?)", tuple(r[k] for k in ("kind", "rule", "measure", "least", "most", "video", "at")))
        return self
