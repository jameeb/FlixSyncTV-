"""
The original VideoAgent tools, over the CPU memory (tools.py ToolKit + database.py):

  caption_retrieval(start, end)            captions of segments start..end (max 15)
  segment_localization(description, k=5)   top-k segments; ensemble 18*visual + 11*textual
                                           (the original's weights), CLIP + MiniLM on CPU
  visual_question_answering(q, segment)    looks at segments segment-1..segment+1: 4 frames,
                                           BLIP captions + BLIP-VQA answers (replaces Video-LLaVA)
  object_memory_querying:
      database_querying(sql)               read-only SQL over Objects / Segments / Objects_Segments
      open_vocabulary_object_retrieval(d)  CLIP text 'a photo of a {d}.' vs object crops,
                                           threshold 0.26 (original value, same CLIP family)
Plus timestamp helpers the CreatorOne API needs.
"""

from collections import Counter
from typing import Dict, List, Optional

import numpy as np

from vista.understanding.configuration.config import Config
from vista.understanding.decoding.decode import frames_at
from vista.understanding.embeddings import models
from vista.understanding.memory.store import Memory


class ToolKit:
    def __init__(self, mem: Memory, cfg: Config):
        self.mem, self.cfg = mem, cfg
        self.segs = mem.segments()
        self.n = len(self.segs)
        self.video = mem.video()

    def _head(self) -> str:
        return f"There are {self.n} segments in total, ranging from 0 to {self.n - 1}. "

    def caption_retrieval(self, start: int, end: int) -> Dict:
        start, end = max(0, int(start)), min(self.n - 1, int(end), int(start) + 14)
        if start > end:
            return {"error": self._head() + "Invalid start and end segment IDs!"}
        return {s["segment_id"]: s["caption"] for s in self.segs[start:end + 1]}

    def segment_localization(self, description: str, k: int = 5) -> List[Dict]:
        vis = self.mem.load_array("segment_clip"); txt = self.mem.load_array("segment_text")
        score = np.zeros(self.n)
        if vis is not None and len(vis) == self.n:
            score += 18 * (vis @ models.clip_texts([description], self.cfg)[0])
        if txt is not None and len(txt) == self.n:
            score += 11 * (txt @ models.text_embed([description], self.cfg)[0])
        top = np.argsort(-score)[:k]
        return [{"segment_id": int(i), "start_sec": self.segs[i]["start_sec"], "end_sec": self.segs[i]["end_sec"],
                 "shot_id": self.segs[i]["shot_id"], "caption": self.segs[i]["caption"], "score": round(float(score[i]), 3)}
                for i in top]

    def visual_question_answering(self, question: str, segment_id: int) -> Dict:
        segment_id = int(segment_id)
        if not 0 <= segment_id < self.n:
            return {"error": f"Segment ID {segment_id} not in range 0-{self.n - 1}."}
        ids = [i for i in (segment_id - 1, segment_id, segment_id + 1) if 0 <= i < self.n]
        a, b = self.segs[ids[0]]["start_sec"], self.segs[ids[-1]]["end_sec"]
        times = [a + (b - a) * (i + 0.5) / 4 for i in range(4)]
        frames = frames_at(self.video["path"], times, self.cfg.frame_short_side)
        answers = models.vqa(frames, question, self.cfg)
        caps = models.caption(frames, self.cfg)
        vote = Counter(answers).most_common(1)[0]
        return {"segments": ids, "time": [round(a, 2), round(b, 2)], "description": " / ".join(dict.fromkeys(caps)),
                "answer": vote[0], "agreement": f"{vote[1]}/{len(answers)} frames", "per_frame": list(zip([round(t, 2) for t in times], answers))}

    def database_querying(self, sql: str):
        try:
            return self.mem.query(sql)
        except Exception as e:  # sqlite3 errors, and any write attempt on the read-only connection
            return f"SQL error: {e}"

    def open_vocabulary_object_retrieval(self, description: str, threshold: float = 0.26) -> List[Dict]:
        ids = self.mem.load_json("object_ids", []); emb = self.mem.load_array("object_clip")
        if not ids or emb is None or not len(emb):
            return []
        s = emb @ models.clip_texts([f"a photo of a {description}."], self.cfg)[0]
        objs = {o["object_id"]: o for o in self.mem.objects()}
        out = [{"object_id": int(ids[i]), "score": round(float(s[i]), 3), **{k: objs[ids[i]][k] for k in ("category", "first_sec", "last_sec", "appearances", "confidence")}}
               for i in np.argsort(-s) if s[i] >= threshold and ids[i] in objs]
        return out

    def object_appearances(self, object_id: int) -> Dict:
        segs = self.mem.object_segments(object_id)
        spans = []
        for sid in segs:
            a, b = self.segs[sid]["start_sec"], self.segs[sid]["end_sec"]
            if spans and abs(spans[-1][1] - a) < 1e-6:
                spans[-1][1] = b
            else:
                spans.append([a, b])
        return {"object_id": object_id, "segments": segs, "time_spans": spans}

    def segment_times(self, segment_id: int) -> Optional[Dict]:
        return self.segs[segment_id] if 0 <= segment_id < self.n else None
