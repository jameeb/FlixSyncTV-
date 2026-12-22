"""
UltraVideo loader for the CreatorOne Video Model, CPU only (post-C4 stage; nothing here trains).

Dataset: UltraVideo (xzc-zju/UltraVideo @1095d65, paper arXiv 2506.13691): 4K/8K YouTube clips,
3-10 s (short set) and 10 s+ (long set), with 10 structured captions per clip:
brief, detailed, background, theme, style, shot type, camera movement, lighting, atmosphere, summary.

LICENCE (read before training): the dataset licence (license-april-lab.txt, "CC-BY-4.0 with
Additional Restrictions") allows NON-COMMERCIAL RESEARCH ONLY and lists "product integration or
service improvement" as prohibited commercial use. Every record this loader yields carries that
licence in its provenance, and the default policy is REPORT_ONLY (same as the CreatorOne
provenance manifest). policy="STRICT" refuses commercial runs unless a written licence grant
from the dataset owner is recorded with `licence_grant=`.

The upstream repo ships no loader code (only a Wan inference script), so this is written fresh:
- reads the metadata file whatever its columns are called (csv / json / jsonl),
- finds the video file and the caption fields by name,
- decodes with ffmpeg on the CPU: start time, frame count, frame stride, scale or native crop,
- drops near-static clips (mean frame difference), as in the earlier training-data audit,
- writes a provenance record per clip.
"""
from __future__ import annotations

import csv
import json
import os
import random
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence

import numpy as np

LICENCE = {
    "name": "UltraVideo Dataset License Agreement (CC-BY-4.0 with Additional Restrictions)",
    "file": "license-april-lab.txt",
    "commercial_use": False,
    "summary": "Non-commercial research only; commercial use incl. product integration or service improvement prohibited; "
               "follow YouTube ToS; no redistribution of raw videos; creator permission needed for derivative works beyond research.",
}
ORIGIN = "YouTube 4K/8K (via UltraVideo; Koala-36M candidate pool)"

CAPTION_KEYS = {
    "brief": ["brief"], "detailed": ["detail"], "background": ["background"], "theme": ["theme"],
    "style": ["style"], "shot_type": ["shot"], "camera_movement": ["camera", "movement"],
    "lighting": ["light"], "atmosphere": ["atmosphere", "mood"], "summary": ["summar"],
}
PATH_KEYS = ["path", "file", "filename", "url", "video", "clip"]
ID_KEYS = ["id", "clip_id", "video_id", "key", "name"]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def read_metadata(path: str) -> List[Dict]:
    p = Path(path)
    if p.suffix.lower() == ".csv":
        with open(p, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    if p.suffix.lower() == ".jsonl":
        return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    d = json.load(open(p, encoding="utf-8"))
    if isinstance(d, dict):
        for k in ("data", "items", "clips", "videos"):
            if isinstance(d.get(k), list):
                return d[k]
        return [{"id": k, **v} if isinstance(v, dict) else {"id": k, "caption": v} for k, v in d.items()]
    return d


def _flatten(rec: Dict, prefix="") -> Dict[str, object]:
    out = {}
    for k, v in rec.items():
        if isinstance(v, dict):
            out.update(_flatten(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


def map_columns(columns: Sequence[str], override: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Find id / path / caption columns by name. `override` wins for any key."""
    m: Dict[str, str] = {}
    normed = {c: _norm(c) for c in columns}
    def pick(cands, skip_ids=False):
        for cand in cands:
            for c, n in normed.items():
                if cand in n and c not in m.values() and not (skip_ids and (n.endswith("id") or n == "key")):
                    return c
    for key, cands in CAPTION_KEYS.items():
        c = pick(cands)
        if c: m[key] = c
    c = pick(PATH_KEYS, skip_ids=True)          # "video_id" is an id, not a path
    if c: m["path"] = c
    exact = [c for c, n in normed.items() if n in ("id", "clipid", "videoid", "key") and c not in m.values()]
    c = exact[0] if exact else pick(ID_KEYS)
    if c: m["id"] = c
    m.update(override or {})
    return m


@dataclass
class ClipRecord:
    clip_id: str
    video_path: str
    captions: Dict[str, str]
    provenance: Dict = field(default_factory=dict)

    @property
    def training_caption(self) -> str:
        """Summary first, then camera movement and shot type: motion words help the model move."""
        c = self.captions
        parts = [c.get("summary") or c.get("detailed") or c.get("brief") or ""]
        for k in ("camera_movement", "shot_type"):
            if c.get(k):
                parts.append(f"{k.replace('_', ' ').title()}: {c[k]}")
        return " ".join(p for p in parts if p).strip()


class UltraVideoIndex:
    def __init__(self, metadata_path: str, video_root: str, column_map: Optional[Dict[str, str]] = None,
                 policy: str = "REPORT_ONLY", purpose: str = "research", licence_grant: Optional[str] = None):
        if policy not in ("REPORT_ONLY", "STRICT"):
            raise ValueError("policy must be REPORT_ONLY or STRICT")
        if policy == "STRICT" and purpose != "research" and not licence_grant:
            raise PermissionError("UltraVideo licence is non-commercial research only. "
                                  "Record a written licence grant from the dataset owner (licence_grant=...) to use it for "
                                  f"purpose={purpose!r}.")
        self.policy, self.purpose, self.licence_grant = policy, purpose, licence_grant
        self.video_root = Path(video_root)
        rows = [_flatten(r) for r in read_metadata(metadata_path)]
        cols = sorted({k for r in rows for k in r})
        self.columns = map_columns(cols, column_map)
        if "path" not in self.columns and "id" not in self.columns:
            raise ValueError(f"no video path or id column found in {cols[:20]}")
        self.records: List[ClipRecord] = []
        self.missing: List[str] = []
        for i, r in enumerate(rows):
            cid = str(r.get(self.columns.get("id", ""), "") or i)
            rel = str(r.get(self.columns.get("path", ""), "") or f"{cid}.mp4")
            vp = Path(rel) if Path(rel).is_absolute() else self.video_root / rel
            if not vp.exists():
                alt = self.video_root / f"{cid}.mp4"
                if alt.exists():
                    vp = alt
                else:
                    self.missing.append(str(vp)); continue
            caps = {k: str(r[c]) for k, c in self.columns.items() if k in CAPTION_KEYS and r.get(c) not in (None, "")}
            prov = {"source_id": f"ultravideo:{cid}", "dataset": "UltraVideo", "origin": ORIGIN, "license": LICENCE["name"],
                    "commercial_use_allowed": bool(licence_grant), "license_evidence": LICENCE["file"],
                    "licence_grant": licence_grant, "purpose": purpose, "policy": policy,
                    "provenance_status": "licence_known_non_commercial" if not licence_grant else "licence_grant_recorded"}
            self.records.append(ClipRecord(cid, str(vp), caps, prov))

    def __len__(self):
        return len(self.records)

    def warnings(self) -> List[str]:
        w = []
        if self.purpose != "research" and not self.licence_grant:
            w.append(f"UltraVideo is licensed for non-commercial research only; purpose={self.purpose!r} is outside that licence.")
        if self.missing:
            w.append(f"{len(self.missing)} metadata rows have no video file under {self.video_root}.")
        return w

    def provenance_manifest(self) -> Dict:
        return {"schema_version": 1, "dataset": "UltraVideo", "policy": self.policy, "n_sources": len(self.records),
                "licence": LICENCE, "warnings": self.warnings(), "records": [r.provenance for r in self.records]}


def probe(path: str) -> Dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True)
    d = json.loads(out.stdout); s = d["streams"][0]
    num, den = (s["r_frame_rate"].split("/") + ["1"])[:2]
    return {"width": int(s["width"]), "height": int(s["height"]), "fps": float(num) / float(den or 1),
            "duration": float(d["format"]["duration"])}


def decode_clip(path: str, num_frames: int, size: Optional[tuple] = (256, 448), stride: int = 2,
                start: Optional[float] = None, crop: Optional[tuple] = None, seed: Optional[int] = None,
                threads: int = 0) -> np.ndarray:
    """Decode num_frames frames (every `stride`-th source frame) on the CPU with ffmpeg.
    size=(H, W): scale to that size (keeps 4K->training resolution cheap).
    crop=(H, W): instead take a native-resolution crop (for the 4K stage), random position.
    Returns uint8 array (T, H, W, 3)."""
    info = probe(path)
    rng = random.Random(seed)
    need = num_frames * stride / info["fps"]
    if start is None:
        start = rng.uniform(0, max(0.0, info["duration"] - need - 0.05))
    vf = [f"select='not(mod(n\\,{stride}))'"]
    if crop:
        ch, cw = crop
        if ch > info["height"] or cw > info["width"]:
            raise ValueError(f"crop {crop} larger than video {info['height']}x{info['width']}")
        y, x = rng.randint(0, info["height"] - ch), rng.randint(0, info["width"] - cw)
        vf.append(f"crop={cw}:{ch}:{x}:{y}"); oh, ow = ch, cw
    else:
        oh, ow = size
        vf.append(f"scale={ow}:{oh}:flags=area")
    cmd = ["ffmpeg", "-v", "error", "-threads", str(threads), "-ss", f"{start:.3f}", "-i", path, "-vf", ",".join(vf),
           "-vsync", "0", "-frames:v", str(num_frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (oh * ow * 3)
    if n < num_frames:
        raise ValueError(f"{path}: got {n} of {num_frames} frames")
    return np.frombuffer(raw[: num_frames * oh * ow * 3], np.uint8).reshape(num_frames, oh, ow, 3)


def motion_score(frames: np.ndarray) -> float:
    """Mean absolute difference between consecutive frames, 0-255 scale."""
    if len(frames) < 2:
        return 0.0
    f = frames.astype(np.int16)
    return float(np.abs(f[1:] - f[:-1]).mean())


def iter_samples(index: UltraVideoIndex, num_frames=16, size=(256, 448), stride=2, crop=None,
                 min_motion=1.0, seed=0) -> Iterator[Dict]:
    rng = random.Random(seed)
    order = list(range(len(index)))
    rng.shuffle(order)
    for i in order:
        rec = index.records[i]
        try:
            frames = decode_clip(rec.video_path, num_frames, size, stride, crop=crop, seed=rng.randint(0, 2**31))
        except (subprocess.CalledProcessError, ValueError) as e:
            yield {"clip_id": rec.clip_id, "skipped": f"decode: {e}"}; continue
        m = motion_score(frames)
        if m < min_motion:
            yield {"clip_id": rec.clip_id, "skipped": f"static (motion {m:.2f} < {min_motion})"}; continue
        yield {"clip_id": rec.clip_id, "frames": frames, "caption": rec.training_caption, "captions": rec.captions,
               "motion": m, "provenance": rec.provenance}
