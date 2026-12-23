"""CVision learning store: every generation, its inspection, user feedback, comparisons, locks and memory.

One SQLite file (CVISION_SELF_DIR/learning.db) plus the image files beside it, so the same store works in the
API, the C1 service, on the laptop and in tests, and survives restarts and model versions.

Buckets (never "every image is good training data"):
  user_approved : the user approved it (or rated 4-5)
  successful    : passed inspection with a clear margin and the user didn't object
  failed        : the user rejected it (or rated 1-2), or inspection failed it clearly
  uncertain     : everything else (default). Uncertain pictures are never used as training targets.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
import uuid
from typing import Dict, List, Optional

from PIL import Image

SCHEMA = """
CREATE TABLE IF NOT EXISTS generations (
  id TEXT PRIMARY KEY, created REAL, owner TEXT, prompt TEXT, negative TEXT, style TEXT, category TEXT,
  settings TEXT, seed INTEGER, model_version TEXT, checkpoint_sha TEXT, parent_id TEXT, round INTEGER,
  action TEXT, image_path TEXT, image_sha TEXT, reference_ids TEXT, lock_id TEXT, library_image_id TEXT,
  bucket TEXT DEFAULT 'uncertain');
CREATE TABLE IF NOT EXISTS inspections (
  id INTEGER PRIMARY KEY AUTOINCREMENT, gen_id TEXT, created REAL, inspector TEXT, overall REAL, verdict TEXT,
  report TEXT);
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT, gen_id TEXT, created REAL, owner TEXT, rating INTEGER, label TEXT,
  text TEXT, tags TEXT, explanation TEXT);
CREATE TABLE IF NOT EXISTS comparisons (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL, a_id TEXT, b_id TEXT, winner TEXT, source TEXT,
  margin REAL, note TEXT);
CREATE TABLE IF NOT EXISTS locks (
  id TEXT PRIMARY KEY, created REAL, owner TEXT, kind TEXT, name TEXT, gen_ids TEXT, prompt_fragment TEXT,
  style TEXT, settings TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS memory (
  category TEXT, arm TEXT, n REAL, reward_sum REAL, reward_sq REAL, user_n REAL, updated REAL,
  PRIMARY KEY (category, arm));
CREATE TABLE IF NOT EXISTS weights (owner TEXT, category TEXT, weight REAL, PRIMARY KEY (owner, category));
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL, kind TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS gen_bucket ON generations(bucket);
CREATE INDEX IF NOT EXISTS gen_parent ON generations(parent_id);
CREATE INDEX IF NOT EXISTS insp_gen ON inspections(gen_id);
CREATE INDEX IF NOT EXISTS fb_gen ON feedback(gen_id);
"""


def self_dir() -> str:
    return os.environ.get("CVISION_SELF_DIR") or os.path.join(
        os.environ.get("CVISION_STORAGE_DIR", "/tmp/cvision"), "self_eval")


class Store:
    def __init__(self, folder: Optional[str] = None):
        self.dir = folder or self_dir()
        os.makedirs(os.path.join(self.dir, "images"), exist_ok=True)
        self.path = os.path.join(self.dir, "learning.db")
        self._lock = threading.Lock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ---------------------------------------------------------------------------------------------- writes
    def _x(self, sql, args=()):
        with self._lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur

    def add_generation(self, img: Image.Image, *, prompt: str, style: str = "any", negative: str = "",
                       category: str = "general", settings: Optional[Dict] = None, seed: int = 0,
                       model_version: str = "", checkpoint_sha: str = "", parent_id: Optional[str] = None,
                       round_: int = 0, action: str = "generate", owner: str = "", reference_ids=None,
                       lock_id: Optional[str] = None, library_image_id: Optional[str] = None) -> str:
        gid = uuid.uuid4().hex[:16]
        path = os.path.join(self.dir, "images", f"{gid}.png")
        img.save(path)
        sha = hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
        self._x("INSERT INTO generations (id, created, owner, prompt, negative, style, category, settings, seed, "
                "model_version, checkpoint_sha, parent_id, round, action, image_path, image_sha, reference_ids, "
                "lock_id, library_image_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (gid, time.time(), owner, prompt, negative, style, category, json.dumps(settings or {}), int(seed),
                 model_version, checkpoint_sha, parent_id, round_, action, path, sha,
                 json.dumps(reference_ids or []), lock_id, library_image_id))
        return gid

    def add_inspection(self, gen_id: str, report: Dict):
        self._x("INSERT INTO inspections (gen_id, created, inspector, overall, verdict, report) VALUES (?,?,?,?,?,?)",
                (gen_id, time.time(), report.get("inspector"), report.get("overall"), report.get("verdict"),
                 json.dumps(report)))
        self.rebucket(gen_id)

    def add_feedback(self, gen_id: str, *, rating: Optional[int] = None, label: Optional[str] = None,
                     text: str = "", tags: Optional[List[str]] = None, explanation: Optional[Dict] = None,
                     owner: str = ""):
        self._x("INSERT INTO feedback (gen_id, created, owner, rating, label, text, tags, explanation) "
                "VALUES (?,?,?,?,?,?,?,?)", (gen_id, time.time(), owner, rating, label, text,
                                             json.dumps(tags or []), json.dumps(explanation or {})))
        self.rebucket(gen_id)

    def add_comparison(self, a_id: str, b_id: str, winner: str, source: str, margin: float = 0.0, note: str = ""):
        """source: 'user' (validated), 'inspector' (automatic), 'loop' (fix-and-compare inside a cycle)."""
        self._x("INSERT INTO comparisons (created, a_id, b_id, winner, source, margin, note) VALUES (?,?,?,?,?,?,?)",
                (time.time(), a_id, b_id, winner, source, float(margin), note))

    def event(self, kind: str, data: Dict):
        self._x("INSERT INTO events (created, kind, data) VALUES (?,?,?)", (time.time(), kind, json.dumps(data)))

    # ----------------------------------------------------------------------------------------------- buckets
    def rebucket(self, gen_id: str) -> str:
        fb = self.db.execute("SELECT rating, label FROM feedback WHERE gen_id=? ORDER BY id DESC LIMIT 1",
                             (gen_id,)).fetchone()
        ins = self.db.execute("SELECT overall, verdict, report FROM inspections WHERE gen_id=? ORDER BY id DESC LIMIT 1",
                              (gen_id,)).fetchone()
        b = "uncertain"
        if fb is not None and (fb["label"] == "approved" or (fb["rating"] or 0) >= 4):
            b = "user_approved"
        elif fb is not None and (fb["label"] in ("rejected", "correction") or (fb["rating"] or 5) <= 2):
            b = "failed"
        elif ins is not None:
            rep = json.loads(ins["report"])
            n_measured = rep.get("measured_categories", 0)
            if ins["verdict"] == "pass" and (ins["overall"] or 0) >= 0.6 and n_measured >= 6:
                b = "successful"
            elif ins["verdict"] == "fail" and n_measured >= 6:
                b = "failed"
        self._x("UPDATE generations SET bucket=? WHERE id=?", (b, gen_id))
        return b

    # ------------------------------------------------------------------------------------------------- reads
    def get(self, gen_id: str) -> Optional[Dict]:
        r = self.db.execute("SELECT * FROM generations WHERE id=?", (gen_id,)).fetchone()
        if r is None:
            return None
        d = dict(r)
        d["settings"] = json.loads(d["settings"] or "{}")
        d["reference_ids"] = json.loads(d["reference_ids"] or "[]")
        ins = self.db.execute("SELECT report FROM inspections WHERE gen_id=? ORDER BY id DESC LIMIT 1",
                              (gen_id,)).fetchone()
        d["inspection"] = json.loads(ins["report"]) if ins else None
        d["feedback"] = [dict(x, tags=json.loads(x["tags"] or "[]"), explanation=json.loads(x["explanation"] or "{}"))
                         for x in self.db.execute("SELECT * FROM feedback WHERE gen_id=? ORDER BY id", (gen_id,))]
        return d

    def image(self, gen_id: str) -> Image.Image:
        return Image.open(self.get(gen_id)["image_path"]).convert("RGB")

    def history(self, owner: Optional[str] = None, limit: int = 50, bucket: Optional[str] = None) -> List[Dict]:
        q, args = "SELECT g.*, (SELECT overall FROM inspections i WHERE i.gen_id=g.id ORDER BY i.id DESC LIMIT 1) " \
                  "AS overall, (SELECT verdict FROM inspections i WHERE i.gen_id=g.id ORDER BY i.id DESC LIMIT 1) " \
                  "AS verdict FROM generations g WHERE 1=1", []
        if owner:
            q += " AND g.owner=?"
            args.append(owner)
        if bucket:
            q += " AND g.bucket=?"
            args.append(bucket)
        q += " ORDER BY g.created DESC LIMIT ?"
        args.append(int(limit))
        return [dict(r, settings=json.loads(r["settings"] or "{}")) for r in self.db.execute(q, args)]

    def lineage(self, gen_id: str) -> List[Dict]:
        """The picture, what it was fixed from, and every attempt made from it (before/after record)."""
        root = gen_id
        while True:
            p = self.db.execute("SELECT parent_id FROM generations WHERE id=?", (root,)).fetchone()
            if not p or not p["parent_id"]:
                break
            root = p["parent_id"]
        out, todo = [], [root]
        while todo:
            g = todo.pop(0)
            out.append(self.get(g))
            todo += [r["id"] for r in self.db.execute("SELECT id FROM generations WHERE parent_id=? ORDER BY created", (g,))]
        return out

    def bucket_counts(self) -> Dict[str, int]:
        return {r["bucket"]: r["n"] for r in self.db.execute("SELECT bucket, COUNT(*) n FROM generations GROUP BY bucket")}

    def comparisons(self, sources: Optional[List[str]] = None) -> List[Dict]:
        q = "SELECT * FROM comparisons"
        if sources:
            q += " WHERE source IN (%s)" % ",".join("?" * len(sources))
        return [dict(r) for r in self.db.execute(q, sources or [])]

    def feedback_all(self) -> List[Dict]:
        return [dict(r, tags=json.loads(r["tags"] or "[]")) for r in self.db.execute("SELECT * FROM feedback")]

    def inspections_for(self, ids: List[str]) -> Dict[str, Dict]:
        out = {}
        for i in ids:
            r = self.db.execute("SELECT report FROM inspections WHERE gen_id=? ORDER BY id DESC LIMIT 1", (i,)).fetchone()
            if r:
                out[i] = json.loads(r["report"])
        return out

    # ------------------------------------------------------------------------------------------------ locks
    def add_lock(self, *, owner: str, kind: str, name: str, gen_ids: List[str], prompt_fragment: str = "",
                 style: str = "", settings: Optional[Dict] = None) -> str:
        lid = uuid.uuid4().hex[:12]
        self._x("INSERT INTO locks (id, created, owner, kind, name, gen_ids, prompt_fragment, style, settings) "
                "VALUES (?,?,?,?,?,?,?,?,?)", (lid, time.time(), owner, kind, name, json.dumps(gen_ids),
                                               prompt_fragment, style, json.dumps(settings or {})))
        return lid

    def locks(self, owner: Optional[str] = None) -> List[Dict]:
        q, args = "SELECT * FROM locks WHERE active=1", []
        if owner:
            q += " AND owner=?"
            args.append(owner)
        return [dict(r, gen_ids=json.loads(r["gen_ids"]), settings=json.loads(r["settings"] or "{}"))
                for r in self.db.execute(q, args)]

    def get_lock(self, lid: str) -> Optional[Dict]:
        r = self.db.execute("SELECT * FROM locks WHERE id=?", (lid,)).fetchone()
        return dict(r, gen_ids=json.loads(r["gen_ids"]), settings=json.loads(r["settings"] or "{}")) if r else None

    # ------------------------------------------------------------------------------------- strategy memory
    def memory_update(self, category: str, arm: str, reward: float, user: bool = False, weight: float = 1.0):
        r = self.db.execute("SELECT * FROM memory WHERE category=? AND arm=?", (category, arm)).fetchone()
        if r is None:
            self._x("INSERT INTO memory VALUES (?,?,?,?,?,?,?)",
                    (category, arm, weight, reward * weight, reward * reward * weight, weight if user else 0,
                     time.time()))
        else:
            self._x("UPDATE memory SET n=n+?, reward_sum=reward_sum+?, reward_sq=reward_sq+?, user_n=user_n+?, "
                    "updated=? WHERE category=? AND arm=?", (weight, reward * weight, reward * reward * weight,
                                                            weight if user else 0, time.time(), category, arm))

    def memory(self, category: Optional[str] = None) -> List[Dict]:
        q, args = "SELECT * FROM memory", []
        if category:
            q += " WHERE category=?"
            args.append(category)
        return [dict(r) for r in self.db.execute(q + " ORDER BY category, reward_sum/n DESC", args)]

    def set_weight(self, owner: str, category: str, weight: float):
        self._x("INSERT OR REPLACE INTO weights VALUES (?,?,?)", (owner, category, float(weight)))

    def weights(self, owner: str) -> Dict[str, float]:
        return {r["category"]: r["weight"] for r in self.db.execute("SELECT * FROM weights WHERE owner=?", (owner,))}
