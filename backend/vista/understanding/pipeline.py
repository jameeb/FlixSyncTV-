"""
Stage A: video memory construction (CPU).

    from vista.understanding.pipeline import build_memory
    mem = build_memory("film.mp4", Config.for_mode("balanced"))

Stages (each is skipped if already done, so an interrupted run resumes):
  probe      ffprobe facts, stable video_id (sha1 of the file)
  temporal   one streaming pass: 2 s segments, shot cuts, caption per segment,
             CLIP visual embedding per segment            -> Segments, Shots, segment_clip.npy
  text       sentence embeddings of the captions         -> segment_text.npy
  objects    second streaming pass at track_fps: detect + ByteTrack, crop samples
  reid       CLIP + DINOv2 crop embeddings, re-identification, SQL object memory
Original order (main.py preprocess): captioning -> segment features -> tracking -> reid. Same here.
"""

import bisect
import hashlib
import os
import random
import time
from collections import defaultdict
from typing import Callable, Dict, List, Optional

import numpy as np

from vista.understanding.configuration.config import Config, apply_threads
from vista.understanding.decoding.decode import iter_frames, probe
from vista.understanding.embeddings import models
from vista.understanding.memory.store import Memory
from vista.understanding.reidentification.reid import ReIDParams, reidentify
from vista.understanding.segmentation.segments import assign_shots, detect_shots, exact_cuts, fixed_segments, hsv_hist, split_at
from vista.understanding.tracking.bytetrack import ByteTracker

REID_BUILTIN = (0.80, 0.86)      # for the built-in look (colours + CLIP); see tests/test_vista_understanding.py

Progress = Optional[Callable[[str, float, str], None]]


def file_sha1(path: str, limit_mb: int = 0) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        read = 0
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b); read += 1
            if limit_mb and read >= limit_mb:
                break
    return h.hexdigest()


def video_id_for(path: str) -> str:
    return "v_" + file_sha1(path)[:16]


def _say(progress: Progress, stage: str, frac: float, msg: str = ""):
    if progress:
        progress(stage, round(min(1.0, max(0.0, frac)), 4), msg)


def build_memory(path: str, cfg: Optional[Config] = None, progress: Progress = None,
                 project_id: str = "", scene_id: str = "", shot_id: str = "", video_id: Optional[str] = None) -> Memory:
    cfg = cfg or Config()
    apply_threads(cfg)
    info = probe(path)
    vid = video_id or video_id_for(path)
    mem = Memory(cfg.data_dir, vid)

    if not mem.stage_done("probe"):
        with mem.conn() as c:
            c.execute("INSERT OR REPLACE INTO Video VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (vid, os.path.abspath(path), file_sha1(path), info.duration, info.fps, info.width, info.height,
                       project_id, scene_id, shot_id, cfg.mode, time.time()))
        mem.mark("probe", 0, {"duration": info.duration})
    _say(progress, "probe", 1.0, f"{info.duration:.1f}s {info.width}x{info.height}")

    if not mem.stage_done("temporal"):
        _temporal(path, info, cfg, mem, progress)
    if not mem.stage_done("text"):
        t0 = time.time()
        caps = [s["caption"] or "" for s in mem.segments()]
        mem.save_array("segment_text", models.text_embed(caps, cfg).astype(np.float32))
        mem.mark("text", time.time() - t0, {"segments": len(caps)})
        models.release("text")
    _say(progress, "text", 1.0)
    if not mem.stage_done("objects"):
        _objects(path, info, cfg, mem, progress)
    if not mem.stage_done("reid"):
        _reid(cfg, mem, progress)
    models.release()
    return mem


def _temporal(path, info, cfg: Config, mem: Memory, progress: Progress):
    t0 = time.time()
    cuts = exact_cuts(path, info); segs = split_at(fixed_segments(info.duration, cfg.segment_seconds), cuts); starts = [s.start - 1e-3 for s in segs]
    fps = cfg.embed_frames / cfg.segment_seconds
    times, hists = [], []
    seg_frames: Dict[int, List[np.ndarray]] = defaultdict(list)
    seg_clip: Dict[int, np.ndarray] = {}
    cap_frames: Dict[int, List[np.ndarray]] = {}
    captions: Dict[int, List[str]] = defaultdict(list)
    pending: List = []

    def flush_captions(force=False):
        while pending and (force or len(pending) >= cfg.batch_size):
            batch, pending[:] = pending[:cfg.batch_size], pending[cfg.batch_size:]
            for (sid, _), cap in zip(batch, models.caption([f for _, f in batch], cfg)):
                captions[sid].append(cap)

    def close_segment(sid):
        frames = seg_frames.pop(sid, [])
        if not frames:
            return
        seg_clip[sid] = models.clip_images(frames, cfg).mean(0)
        k = cfg.caption_frames
        picks = [frames[int(round((i + 0.5) * len(frames) / k - 0.5))] for i in range(k)] if k < len(frames) else frames
        for f in picks:
            pending.append((sid, f))
        flush_captions()

    cur = 0
    for t, frame in iter_frames(path, fps, cfg.frame_short_side, info=info):
        times.append(t); hists.append(hsv_hist(frame))
        sid = max(0, bisect.bisect_right(starts, t) - 1)
        if sid != cur:
            for s in range(cur, sid):
                close_segment(s)
            cur = sid
        seg_frames[sid].append(frame)
        _say(progress, "temporal", t / max(info.duration, 1e-6), f"segment {sid + 1}/{len(segs)}")
    for s in list(seg_frames):
        close_segment(s)
    flush_captions(force=True)

    # hard cuts come from every frame; the slower colour comparison adds changes that are not one-frame jumps, such as dissolves
    soft = [x for x, _ in detect_shots(times, hists)[1:] if all(abs(x - c) > 2.0 / fps for c in cuts)]
    edges = [0.0] + sorted(cuts + soft) + [info.duration]; shots = list(zip(edges, edges[1:]))
    assign_shots(segs, shots)
    dim = next(iter(seg_clip.values())).shape[0] if seg_clip else 512
    clip_arr = np.stack([seg_clip.get(s.segment_id, np.zeros(dim, np.float32)) for s in segs]).astype(np.float32)
    with mem.conn() as c:
        c.execute("DELETE FROM Shots"); c.execute("DELETE FROM Segments")
        c.executemany("INSERT INTO Shots VALUES(?,?,?)", [(i, a, b) for i, (a, b) in enumerate(shots)])
        c.executemany("INSERT INTO Segments VALUES(?,?,?,?,?)",
                      [(s.segment_id, s.start, s.end, s.shot_id, " / ".join(dict.fromkeys(captions.get(s.segment_id, [])))) for s in segs])
    mem.save_array("segment_clip", clip_arr)
    mem.mark("temporal", time.time() - t0, {"segments": len(segs), "shots": len(shots), "frames_decoded": len(times)})
    models.release("captioner")


def _objects(path, info, cfg: Config, mem: Memory, progress: Progress):
    t0 = time.time()
    tracker = ByteTracker()
    with mem.conn() as c:
        cut_times = [r[0] for r in c.execute('SELECT start_sec FROM Shots WHERE start_sec > 0 ORDER BY start_sec')]
    rng = random.Random(0)
    boxes = []                                    # (track_id, t, x1, y1, x2, y2, score)
    track_frames: Dict[int, set] = defaultdict(set)
    track_cat: Dict[int, List[str]] = defaultdict(list)
    seen: Dict[int, int] = defaultdict(int)
    crops: Dict[int, List[np.ndarray]] = defaultdict(list)   # reservoir sample per track
    frame_i = 0
    batch_t, batch_f = [], []

    def run_batch():
        nonlocal frame_i, tracker
        if not batch_f:
            return
        for (t, frame), det in zip(zip(batch_t, batch_f), models.detect(batch_f, cfg)):
            while cut_times and t >= cut_times[0]:                                   # nobody is followed through a cut; re-identification joins them again
                cut_times.pop(0); base = tracker.next_id; tracker = ByteTracker(); tracker.next_id = base
            live = tracker.update(det[0], det[1], det[2])
            for tid, (cat, b, sc) in live.items():
                boxes.append((tid, t, *map(float, b), sc))
                track_frames[tid].add(frame_i)
                track_cat[tid].append(cat)
                seen[tid] += 1
                x1, y1, x2, y2 = [int(v) for v in b]
                crop = frame[max(0, y1):max(y1 + 1, y2), max(0, x1):max(x1 + 1, x2)]
                if crop.size == 0:
                    continue
                if len(crops[tid]) < cfg.reid_samples:
                    crops[tid].append(crop.copy())
                else:
                    j = rng.randrange(seen[tid])
                    if j < cfg.reid_samples:
                        crops[tid][j] = crop.copy()
            frame_i += 1
        batch_t.clear(); batch_f.clear()

    for t, frame in iter_frames(path, cfg.track_fps, cfg.frame_short_side, info=info):
        batch_t.append(t); batch_f.append(frame)
        if len(batch_f) >= max(1, cfg.batch_size // 2):
            run_batch()
        _say(progress, "objects", t / max(info.duration, 1e-6), f"{len(track_frames)} tracks")
    run_batch()
    models.release("detector")

    # embeddings per track (averaged over sampled crops) for re-ID and open-vocabulary retrieval
    tids = sorted(crops)
    clip_e, dino_e = {}, {}
    for tid in tids:
        clip_e[tid] = models.clip_images(crops[tid], cfg).mean(0)
        dino_e[tid] = models.dino_images(crops[tid], cfg).mean(0)
    norm = lambda v: v / max(1e-9, float(np.linalg.norm(v)))
    mem.save_json("tracks_raw", {
        "boxes": boxes,
        "track_frames": {str(k): sorted(v) for k, v in track_frames.items()},
        "track_cat": {str(k): max(set(v), key=v.count) for k, v in track_cat.items()},
        "clip": {str(k): norm(v).tolist() for k, v in clip_e.items()},
        "dino": {str(k): norm(v).tolist() for k, v in dino_e.items()},
    })
    mem.mark("objects", time.time() - t0, {"frames": frame_i, "tracks": len(track_frames), "boxes": len(boxes)})
    models.release("dino")


def _min_conf(vals):
    """Lowest merge score in an object; NULL when it is a single unmerged track."""
    v = [x for x in vals if x is not None]
    return round(min(v), 3) if v else None


def _reid(cfg: Config, mem: Memory, progress: Progress, params: Optional[ReIDParams] = None):
    t0 = time.time()
    params = params or (ReIDParams() if models.on_disk("dino", cfg) else ReIDParams(w_clip=0.0, w_dino=1.0, join_min=REID_BUILTIN[0], join_strong=REID_BUILTIN[1]))
    raw = mem.load_json("tracks_raw", {})
    tf = {int(k): set(v) for k, v in raw.get("track_frames", {}).items()}
    clip_e = {int(k): np.array(v, np.float32) for k, v in raw.get("clip", {}).items()}
    dino_e = {int(k): np.array(v, np.float32) for k, v in raw.get("dino", {}).items()}
    cats = {int(k): v for k, v in raw.get("track_cat", {}).items()}
    first = {t: min(f) for t, f in tf.items() if f}
    # tracks seen only once are usually false positives: keep them out of re-ID merges
    tf_r = {t: f for t, f in tf.items() if len(f) >= 2}
    tid2uid, uid2tids, conf = reidentify(tf_r, clip_e, dino_e, first, params)
    segs = mem.segments()
    seg_of = lambda t: next((s["segment_id"] for s in segs if s["start_sec"] <= t < s["end_sec"]), segs[-1]["segment_id"] if segs else 0)

    obj_rows, obj_seg, track_rows, box_rows, uid_clip = [], set(), [], [], {}
    times = defaultdict(list)
    for tid, uid, t, x1, y1, x2, y2, sc in [(b[0], tid2uid.get(b[0]), *b[1:]) for b in raw.get("boxes", [])]:
        if uid is None:
            continue
        times[uid].append(t)
        obj_seg.add((uid, seg_of(t)))
        box_rows.append((uid, tid, t, x1, y1, x2, y2, sc))
    for uid, members in uid2tids.items():
        if uid not in times:
            continue
        cat_votes = [cats.get(t, "object") for t in members]
        obj_rows.append((uid, max(set(cat_votes), key=cat_votes.count), min(times[uid]), max(times[uid]), len(times[uid]),
                         _min_conf([conf.get(t) for t in members])))
        ce = [clip_e[t] for t in members if t in clip_e]
        if ce:
            v = np.mean(ce, 0); uid_clip[uid] = v / max(1e-9, float(np.linalg.norm(v)))
        for t in members:
            track_rows.append((t, uid, cats.get(t, "object"), len(tf.get(t, ())), conf.get(t)))
    with mem.conn() as c:
        for tbl in ("Objects", "Objects_Segments", "Tracks", "Boxes"):
            c.execute(f"DELETE FROM {tbl}")
        c.executemany("INSERT INTO Objects VALUES(?,?,?,?,?,?)", obj_rows)
        c.executemany("INSERT INTO Objects_Segments VALUES(?,?)", sorted(obj_seg))
        c.executemany("INSERT INTO Tracks VALUES(?,?,?,?,?)", track_rows)
        c.executemany("INSERT INTO Boxes VALUES(?,?,?,?,?,?,?,?)", box_rows)
    ids = sorted(uid_clip)
    mem.save_json("object_ids", ids)
    mem.save_array("object_clip", np.stack([uid_clip[u] for u in ids]).astype(np.float32) if ids else np.zeros((0, 512), np.float32))
    mem.mark("reid", time.time() - t0, {"objects": len(obj_rows), "tracks": len(track_rows), "params": params.__dict__})
    _say(progress, "reid", 1.0, f"{len(obj_rows)} objects")
