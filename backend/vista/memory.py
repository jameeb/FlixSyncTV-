"""One database per production. Everything VISTA has seen, decided and corrected, kept between runs."""
import json
import os
import sqlite3
import time

import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS Footage(video_id TEXT PRIMARY KEY, path TEXT, label TEXT, shot TEXT, take INT, duration REAL, added REAL);
CREATE TABLE IF NOT EXISTS Moments(video_id TEXT, start REAL, end REAL, words TEXT, vec BLOB, PRIMARY KEY(video_id, start));
CREATE TABLE IF NOT EXISTS People(name TEXT, source TEXT, vec BLOB, added REAL, PRIMARY KEY(name, source));
CREATE TABLE IF NOT EXISTS Sightings(video_id TEXT, object_id INT, name TEXT, score REAL, start REAL, end REAL, PRIMARY KEY(video_id, object_id, start));
CREATE TABLE IF NOT EXISTS Reviews(id INTEGER PRIMARY KEY, shot TEXT, take INT, verdict TEXT, detail TEXT, at REAL);
CREATE TABLE IF NOT EXISTS Records(kind TEXT, name TEXT, context TEXT, good INT, bad INT, PRIMARY KEY(kind, name, context));
CREATE TABLE IF NOT EXISTS Events(id INTEGER PRIMARY KEY, kind TEXT, detail TEXT, at REAL);
"""
SAME_PERSON = 0.86      # same scale as the built-in look; measured in tests/test_vista_footage.py


class ProductionMemory:
    def __init__(self, root):
        os.makedirs(root, exist_ok=True); self.path = os.path.join(root, "vista.db")
        with self.db() as c: c.executescript(SCHEMA)

    def db(self):
        c = sqlite3.connect(self.path, timeout=30); c.row_factory = sqlite3.Row; return c

    def rows(self, sql, a=()):
        with self.db() as c: return [dict(r) for r in c.execute(sql, a)]

    def note(self, kind, **detail):
        with self.db() as c: c.execute("INSERT INTO Events(kind, detail, at) VALUES(?,?,?)", (kind, json.dumps(detail, default=str), time.time()))

    def events(self, kind=None):
        return [dict(r, detail=json.loads(r["detail"])) for r in self.rows("SELECT * FROM Events" + (" WHERE kind=?" if kind else "") + " ORDER BY id", (kind,) if kind else ())]

    # ---- people
    def person(self, name, vec, source="reference"):
        with self.db() as c: c.execute("INSERT OR REPLACE INTO People VALUES(?,?,?,?)", (name, source, np.asarray(vec, np.float32).tobytes(), time.time()))

    def who(self, vec):
        """-> (name or None, likeness of the best match, likeness of the runner-up with another name)."""
        best = {}
        for r in self.rows("SELECT name, vec FROM People"):
            v = np.frombuffer(r["vec"], np.float32)
            if len(v) == len(vec): best[r["name"]] = max(best.get(r["name"], -1), float(v @ vec))
        o = sorted(best.items(), key=lambda x: -x[1]); second = o[1][1] if len(o) > 1 else 0.0
        if not o: return None, 0.0, 0.0
        return (o[0][0] if o[0][1] >= SAME_PERSON else None), o[0][1], second

    # ---- footage
    def add(self, mem, label="", shot=None, take=None):
        """Take in what understanding/ wrote about one film."""
        v = mem.video(); segs = mem.segments(); vec = mem.load_array("segment_clip"); vid = mem.video_id
        raw = mem.load_json("tracks_raw", {}); looks = {int(k): np.array(x, np.float32) for k, x in raw.get("dino", {}).items()}
        with mem.conn() as c:
            tracks = c.execute("SELECT object_id, track_id FROM Tracks").fetchall()
            spans = c.execute("SELECT b.object_id, MIN(b.t), MAX(b.t) FROM Boxes b GROUP BY b.object_id, b.track_id").fetchall()
        named = {}
        for oid in {o for o, _ in tracks}:
            m = [looks[t] for o, t in tracks if o == oid and t in looks]
            if m:
                x = np.mean(m, 0); named[oid] = self.who(x / max(np.linalg.norm(x), 1e-9))
        with self.db() as c:
            for t in ("Moments", "Sightings", "Footage"): c.execute(f"DELETE FROM {t} WHERE video_id=?", (vid,))
            c.execute("INSERT INTO Footage VALUES(?,?,?,?,?,?,?)", (vid, v["path"], label or os.path.basename(v["path"]), shot, take, v["duration"], time.time()))
            c.executemany("INSERT INTO Moments VALUES(?,?,?,?,?)", [(vid, s["start_sec"], s["end_sec"], s["caption"], vec[i].astype(np.float32).tobytes()) for i, s in enumerate(segs)])
            c.executemany("INSERT OR REPLACE INTO Sightings VALUES(?,?,?,?,?,?)", [(vid, o, *(named.get(o, (None, 0, 0))[:2]), a, b) for o, a, b in spans])
        return vid

    def search(self, vec, k=5, label=None):
        out = []
        for r in self.rows("SELECT m.*, f.label, f.path, f.shot FROM Moments m JOIN Footage f USING(video_id)" + (" WHERE f.label=?" if label else ""), (label,) if label else ()):
            out.append({"film": r["label"], "shot": r["shot"], "start": r["start"], "end": r["end"], "words": r["words"], "score": round(float(np.frombuffer(r["vec"], np.float32) @ vec), 3)})
        return sorted(out, key=lambda r: -r["score"])[:k]

    def seen(self, name):
        return self.rows("SELECT f.label film, f.shot, s.start, s.end, ROUND(s.score, 2) likeness FROM Sightings s JOIN Footage f USING(video_id) WHERE s.name=? ORDER BY f.added, s.start", (name,))

    # ---- reviews and track records
    def review(self, shot, take, verdict, detail):
        with self.db() as c: c.execute("INSERT INTO Reviews(shot, take, verdict, detail, at) VALUES(?,?,?,?,?)", (shot, take, verdict, json.dumps(detail, default=str), time.time()))

    def reviews(self, shot=None):
        return [dict(r, detail=json.loads(r["detail"])) for r in self.rows("SELECT * FROM Reviews" + (" WHERE shot=?" if shot else "") + " ORDER BY id", (shot,) if shot else ())]

    def record(self, kind, name, good, context=""):
        with self.db() as c:
            c.execute("INSERT OR IGNORE INTO Records VALUES(?,?,?,0,0)", (kind, name, context)); c.execute(f"UPDATE Records SET {'good' if good else 'bad'}={'good' if good else 'bad'}+1 WHERE kind=? AND name=? AND context=?", (kind, name, context))

    def trust(self, kind, name, context=""):
        """0..1, starts at one half and moves with results."""
        r = self.rows("SELECT good, bad FROM Records WHERE kind=? AND name=? AND context=?", (kind, name, context)); g, b = (r[0]["good"], r[0]["bad"]) if r else (0, 0); return (g + 1) / (g + b + 2)
