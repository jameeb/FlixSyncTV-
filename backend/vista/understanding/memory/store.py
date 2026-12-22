"""
Structured video memory: one SQLite database + .npy embedding files per video under
<data_dir>/<video_id>/.

Keeps the original VideoAgent tables (Objects, Segments, Objects_Segments) with the same
names and key columns, so the original object-memory SQL prompt still applies, and adds
timestamps, shots, tracks, boxes and confidence. The SQL tool opens the database
read-only, so a model-written query can never change memory.
"""

import json
import os
import sqlite3
import time
from typing import Dict, List, Optional

import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS Video(video_id TEXT PRIMARY KEY, path TEXT, sha1 TEXT, duration REAL, fps REAL,
    width INT, height INT, project_id TEXT, scene_id TEXT, shot_id TEXT, mode TEXT, created REAL);
CREATE TABLE IF NOT EXISTS Shots(shot_id INT PRIMARY KEY, start_sec REAL, end_sec REAL);
CREATE TABLE IF NOT EXISTS Segments(segment_id INT PRIMARY KEY, start_sec REAL, end_sec REAL, shot_id INT, caption TEXT);
CREATE TABLE IF NOT EXISTS Objects(object_id INT PRIMARY KEY, category VARCHAR(255), first_sec REAL, last_sec REAL,
    appearances INT, confidence REAL);
CREATE TABLE IF NOT EXISTS Objects_Segments(object_id INT, segment_id INT, PRIMARY KEY(object_id, segment_id),
    FOREIGN KEY(object_id) REFERENCES Objects(object_id), FOREIGN KEY(segment_id) REFERENCES Segments(segment_id));
CREATE TABLE IF NOT EXISTS Tracks(track_id INT PRIMARY KEY, object_id INT, category TEXT, frames INT, merge_confidence REAL);
CREATE TABLE IF NOT EXISTS Boxes(object_id INT, track_id INT, t REAL, x1 REAL, y1 REAL, x2 REAL, y2 REAL, score REAL);
CREATE INDEX IF NOT EXISTS boxes_obj ON Boxes(object_id, t);
CREATE TABLE IF NOT EXISTS Stages(stage TEXT PRIMARY KEY, done REAL, seconds REAL, info TEXT);
"""


class Memory:
    def __init__(self, root: str, video_id: str):
        self.dir = os.path.join(root, video_id)
        os.makedirs(self.dir, exist_ok=True)
        self.video_id = video_id
        self.db_path = os.path.join(self.dir, "memory.db")
        with self.conn() as c:
            c.executescript(SCHEMA)

    def conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.db_path, timeout=30)
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def read_only(self) -> sqlite3.Connection:
        return sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, timeout=30)

    # ---- resumable stages
    def stage_done(self, stage: str) -> bool:
        with self.conn() as c:
            return c.execute("SELECT 1 FROM Stages WHERE stage=?", (stage,)).fetchone() is not None

    def mark(self, stage: str, seconds: float, info: Optional[Dict] = None):
        with self.conn() as c:
            c.execute("INSERT OR REPLACE INTO Stages VALUES(?,?,?,?)", (stage, time.time(), round(seconds, 3), json.dumps(info or {})))

    def stages(self) -> Dict[str, Dict]:
        with self.conn() as c:
            return {s: {"seconds": sec, **json.loads(i)} for s, _, sec, i in c.execute("SELECT * FROM Stages")}

    # ---- arrays
    def save_array(self, name: str, arr: np.ndarray):
        tmp = os.path.join(self.dir, name + ".tmp.npy")
        np.save(tmp, arr)
        os.replace(tmp, os.path.join(self.dir, name + ".npy"))

    def load_array(self, name: str) -> Optional[np.ndarray]:
        p = os.path.join(self.dir, name + ".npy")
        return np.load(p) if os.path.isfile(p) else None

    def save_json(self, name: str, obj):
        tmp = os.path.join(self.dir, name + ".tmp.json")
        with open(tmp, "w") as f:
            json.dump(obj, f)
        os.replace(tmp, os.path.join(self.dir, name + ".json"))

    def load_json(self, name: str, default=None):
        p = os.path.join(self.dir, name + ".json")
        if not os.path.isfile(p):
            return default
        with open(p) as f:
            return json.load(f)

    # ---- reads used by tools
    def video(self) -> Dict:
        with self.conn() as c:
            c.row_factory = sqlite3.Row
            r = c.execute("SELECT * FROM Video").fetchone()
            return dict(r) if r else {}

    def segments(self) -> List[Dict]:
        with self.conn() as c:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute("SELECT * FROM Segments ORDER BY segment_id")]

    def objects(self) -> List[Dict]:
        with self.conn() as c:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute("SELECT * FROM Objects ORDER BY object_id")]

    def object_segments(self, object_id: int) -> List[int]:
        with self.conn() as c:
            return [r[0] for r in c.execute("SELECT segment_id FROM Objects_Segments WHERE object_id=? ORDER BY segment_id", (object_id,))]

    def query(self, sql: str, limit: int = 200):
        """Read-only SQL for the object-memory tool."""
        with self.read_only() as c:
            cur = c.execute(sql)
            return [tuple(r) for r in cur.fetchmany(limit)]
