"""VISTA's private learning record. It holds numbers and words, not footage, and refuses to live inside a code repository."""
import hashlib
import json
import os
import sqlite3
import time

import numpy as np

ROLES = ("reference", "generated", "approved", "rejected")      # reference = real footage; approved and rejected are the director's own verdicts on made footage
GOOD = ("reference", "approved")
SCHEMA = """
CREATE TABLE IF NOT EXISTS Clips(id TEXT PRIMARY KEY, role TEXT CHECK(role IN ('reference','generated','approved','rejected')), film TEXT, split TEXT, kind TEXT, engine TEXT, source TEXT, licence TEXT, seconds REAL, measures TEXT, signal BLOB, sight BLOB, facts TEXT, at REAL);
CREATE TABLE IF NOT EXISTS Runs(id INTEGER PRIMARY KEY, what TEXT, data TEXT, result TEXT, accepted INT, why TEXT, file TEXT, sha TEXT, at REAL);
CREATE TABLE IF NOT EXISTS Reviews(id INTEGER PRIMARY KEY, video TEXT, score REAL, words TEXT, verdict TEXT, at REAL, UNIQUE(video, words));
CREATE TABLE IF NOT EXISTS Points(id INTEGER PRIMARY KEY, review INT, video TEXT, area TEXT, good INT, words TEXT, measure TEXT, severity INT, status TEXT);
CREATE TABLE IF NOT EXISTS Pairs(id INTEGER PRIMARY KEY, area TEXT, problem TEXT, correction TEXT, before TEXT, after TEXT, measure TEXT, was REAL, now REAL, better INT, director INT, words TEXT, at REAL, UNIQUE(before, after, area, correction));
CREATE TABLE IF NOT EXISTS Fixes(engine TEXT, fault TEXT, knob TEXT, value TEXT, old TEXT, helped TEXT, failed TEXT, at REAL, PRIMARY KEY(engine, fault, knob, value));
CREATE TABLE IF NOT EXISTS Evaluations(id INTEGER PRIMARY KEY, video TEXT, model INT, report TEXT, at REAL);
"""


def in_repository(path):
    p = os.path.abspath(path)
    while True:
        if os.path.exists(os.path.join(p, ".git")): return p
        if os.path.dirname(p) == p: return None
        p = os.path.dirname(p)


def pack(a): return None if a is None else np.asarray(a, np.float16).tobytes()
def unpack(b, w):
    if b is None: return None
    a = np.frombuffer(b, np.float16).astype(np.float32); return a.reshape(10, -1) if w == 10 else a.reshape(-1, w)


class Store:
    def __init__(self, root=None):
        root = root or os.environ.get("VISTA_PRIVATE")
        if not root: raise RuntimeError("set VISTA_PRIVATE to a private folder outside the code: VISTA's learning is never kept with the code")
        r = in_repository(root)
        if r: raise PermissionError(f"{root} is inside the code repository {r}; private learning data must live outside it")
        os.makedirs(root, exist_ok=True); self.root = os.path.abspath(root); self.path = os.path.join(self.root, "learning.db")
        with self.db() as c: c.executescript(SCHEMA)

    def db(self): c = sqlite3.connect(self.path, timeout=60); c.row_factory = sqlite3.Row; return c

    def rows(self, sql, a=()):
        with self.db() as c: return [dict(r) for r in c.execute(sql, a)]

    # ---- clips
    def clip(self, id, role, film, split, measures, kind="", engine="", source="", licence="", seconds=0., signal=None, sight=None, facts=None):
        """signal: how the measurements run from frame to frame. sight: what CLIP sees in three frames, as numbers. facts: what the library says about the clip (genre, how much moves, shot length)."""
        # A made clip can only ever enter as 'generated'. 'approved' and 'rejected' need a review: see judge().
        if role not in ("reference", "generated"): raise PermissionError(f"a clip cannot be stored as '{role}'; only the director's review can do that")
        if role == "reference" and engine: raise PermissionError("footage made by a model is not real reference footage")
        old = self.rows("SELECT role FROM Clips WHERE id=?", (id,))
        if old and old[0]["role"] != role: raise PermissionError(f"{id} is already on record as {old[0]['role']}")
        with self.db() as c: c.execute("INSERT OR REPLACE INTO Clips VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (id, role, film, split, kind, engine, source, licence, seconds, json.dumps(measures), pack(signal), pack(sight), json.dumps(facts or {}), time.time()))

    def judge(self, id, good, review):
        """The director's verdict moves a made clip out of 'generated'. It needs the review it came from."""
        r = self.rows("SELECT * FROM Reviews WHERE id=?", (review,)); q = self.rows("SELECT role FROM Clips WHERE id=?", (id,))
        if not r or not r[0]["words"].strip(): raise PermissionError("needs a review with the director's own words")
        if not q: raise KeyError(id)
        if q[0]["role"] == "reference": raise PermissionError("real footage is not judged here")
        with self.db() as c: c.execute("UPDATE Clips SET role=? WHERE id=?", ("approved" if good else "rejected", id))

    def clips(self, role=None, split=None):
        w, a = [], []
        for k, v in (("role", role), ("split", split)):
            if v is not None: v = (v,) if isinstance(v, str) else tuple(v); w.append(f"{k} IN ({','.join('?' * len(v))})"); a += v
        return [dict(r, measures=json.loads(r["measures"]), facts=json.loads(r["facts"]), signal=unpack(r["signal"], 10), sight=unpack(r["sight"], 512)) for r in self.rows("SELECT * FROM Clips" + (" WHERE " + " AND ".join(w) if w else "") + " ORDER BY id", a)]

    # ---- training runs: the only proof that something was learned
    def run(self, what, data, result, accepted, why, blob=None):
        f = sha = None
        if blob is not None:
            raw = blob if isinstance(blob, bytes) else json.dumps(blob, sort_keys=True).encode(); sha = hashlib.sha256(raw).hexdigest(); f = f"{what}_{sha[:12]}." + ("npz" if isinstance(blob, bytes) else "json")
            with open(os.path.join(self.root, f), "wb") as h: h.write(raw)
        with self.db() as c: return c.execute("INSERT INTO Runs(what, data, result, accepted, why, file, sha, at) VALUES(?,?,?,?,?,?,?,?)", (what, json.dumps(data), json.dumps(result), int(accepted), why, f, sha, time.time())).lastrowid

    def runs(self, what=None, accepted=None):
        r = self.rows("SELECT * FROM Runs WHERE (? IS NULL OR what=?) ORDER BY id", (what, what)); return [dict(x, data=json.loads(x["data"]), result=json.loads(x["result"])) for x in r if accepted is None or bool(x["accepted"]) == accepted]

    def model(self, what):
        """The newest accepted model of a kind, checked against its fingerprint. -> (run, model) or (None, None)"""
        r = self.runs(what, True)
        if not r: return None, None
        with open(os.path.join(self.root, r[-1]["file"]), "rb") as h: raw = h.read()
        if hashlib.sha256(raw).hexdigest() != r[-1]["sha"]: raise RuntimeError(f"{r[-1]['file']} was changed after it was trained")
        return r[-1], raw if r[-1]["file"].endswith(".npz") else json.loads(raw)
