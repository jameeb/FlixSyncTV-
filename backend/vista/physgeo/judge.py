"""VISTA's physics judge: does each moving subject stay a solid thing that keeps existing and moves continuously?

Fails a take when a subject that was tracked
  - vanishes in the middle of the picture (not at an edge, nothing in front of it), or
  - teleports (reappears far away in one step), or
  - changes size by more than 2x in one step.
It also reports which physics the shot's words ask for (taxonomy.score_caption), so VISTA can tell the planner and the
data sampler. It cannot judge real-world gravity or speed without depth: it says so instead of guessing.
CPU only: LK + RANSAC camera compensation, 3-frame differencing, GrabCut, pyramidal LK tracks (perception.py)."""
import numpy as np, cv2
from . import perception as P, taxonomy as TX

MIN_AREA, EDGE, LOST, COLOR = 0.002, 0.08, 0.15, 0.18      # set before the exam in tests/test_vista_physgeo.py, not tuned on it


def _subjects(rgb, n_seed=3):
    inst = P.motion_segment(rgb[:max(3, n_seed + 1)])
    H, W = rgb.shape[1:3]; out = []
    for k in np.unique(inst[inst > 0]):
        f = int(np.argmax([(inst[i] == k).sum() for i in range(len(inst))])); m = inst[f] == k
        if m.sum() < MIN_AREA * H * W or m.sum() > 0.25 * H * W: continue
        ring = cv2.dilate(m.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool) & ~m
        if not ring.any() or np.linalg.norm(rgb[f][m].mean(0) - rgb[f][ring].mean(0)) < COLOR: continue   # not distinct from its surroundings
        out.append((f, m))
    return out


def _reappears(rgb, start, col, area0, x, y, r, look=2):
    """Short occlusions are not vanishing: the subject's colour comes back near where it was within `look` frames."""
    for t in range(start, min(len(rgb), start + look)):
        d = (np.linalg.norm(rgb[t] - col, axis=-1) < COLOR * 0.5).astype(np.uint8)
        n, lab, st, cc = cv2.connectedComponentsWithStats(d, connectivity=8)
        if any(st[j, cv2.CC_STAT_AREA] >= 0.3 * area0 and np.hypot(*(cc[j] - [x, y])) < 5 * r for j in range(1, n)): return True
    return False


def analyse(rgb, words=None):
    """rgb: (T,H,W,3) float in [0,1]. Returns (verdict_dict_or_None, evidence)."""
    T, H, W = rgb.shape[:3]; rng = np.random.default_rng(0); faults = []; subs = []
    for sid, (f0, m) in enumerate(_subjects(rgb)):
        p0 = P.sample_in_masks(m.astype(int), 60, rng)
        if len(p0) < 8: continue
        seg = rgb[f0:]; tr, vis = P.track_points_lk(seg, p0)
        col = rgb[f0][m].mean(0); area0 = m.sum()
        alive = vis.mean(1); cen = np.array([tr[i, vis[i]].mean(0) if vis[i].any() else [np.nan, np.nan] for i in range(len(seg))])
        ext = np.array([np.ptp(tr[i, vis[i]], 0).prod() if vis[i].sum() > 3 else np.nan for i in range(len(seg))])
        subs.append({'subject': sid, 'first_frame': f0, 'kept': [round(float(a), 2) for a in alive]})
        for i in range(len(seg) - 1):
            if alive[i] >= 0.5 and alive[i + 1] < LOST:
                x, y = cen[i]; at_edge = min(x, y, W - x, H - y) < EDGE * max(H, W)
                if at_edge: break
                r = int(np.sqrt(area0 / np.pi)) + 2; xi, yi = int(x), int(y)
                patch = rgb[f0 + i + 1][max(0, yi - r):yi + r, max(0, xi - r):xi + r].reshape(-1, 3)
                still_there = len(patch) and np.min(np.linalg.norm(patch - col, axis=1)) < COLOR * 0.5
                if still_there: break                               # tracker lost it, the subject is still drawn there
                # look for the subject's colour elsewhere: a teleport, otherwise a vanish
                d = (np.linalg.norm(rgb[f0 + i + 1] - col, axis=-1) < COLOR * 0.5).astype(np.uint8)
                n, lab, st, cc = cv2.connectedComponentsWithStats(d, connectivity=8)
                cand = [j for j in range(1, n) if 0.4 * area0 <= st[j, cv2.CC_STAT_AREA] <= 2.5 * area0]
                far = [j for j in cand if np.hypot(*(cc[j] - [x, y])) > 3 * r]
                if far:
                    j = min(far, key=lambda j: abs(st[j, cv2.CC_STAT_AREA] - area0))
                    faults.append(dict(kind='teleport', subject=sid, frame=f0 + i + 1, jump_px=float(np.hypot(*(cc[j] - [x, y])))))
                elif not cand and not _reappears(rgb, f0 + i + 2, col, area0, x, y, r):
                    faults.append(dict(kind='vanish', subject=sid, frame=f0 + i + 1, where=[round(float(x)), round(float(y))]))
                break
            if np.isfinite(ext[i]) and np.isfinite(ext[i + 1]) and ext[i] > 4 and alive[i + 1] > 0.5:
                g = ext[i + 1] / ext[i]
                if g > 4 or g < 0.25:                               # extent is an area: 4x area = 2x size
                    faults.append(dict(kind='size_jump', subject=sid, frame=f0 + i + 1, area_ratio=float(g))); break
    ev = {'subjects': subs, 'faults': faults, 'physics_asked': {p: s for p, s in TX.score_caption(words).items() if s >= 4} if words else {}}
    return ev


def verdict(q, fps=8, side=256):
    """VISTA judge interface: q = {video, prompt, ...} -> {choice, confidence, reason, evidence}. Raises Unavailable when
    nothing moves on its own."""
    from ..understanding.decoding.decode import iter_frames
    from ..reasoning import Unavailable
    F = [f for _, f in iter_frames(q['video'], fps, side)]
    if len(F) < 4: raise Unavailable('too short to judge')
    rgb = np.stack(F).astype(np.float32) / (255.0 if F[0].dtype == np.uint8 else 1.0)
    ev = analyse(rgb, q.get('prompt'))
    if not ev['subjects']: raise Unavailable('no subject moves on its own, nothing to check')
    f = ev['faults']
    reason = '; '.join(f"subject {x['subject']} {x['kind'].replace('_', ' ')} at frame {x['frame']}" for x in f) or f"{len(ev['subjects'])} moving subjects stay solid and continuous"
    # fail confidence .65 x default trust .5 = .325, under SURE (.35): with ~15% false alarms on its exam a physics objection
    # sends the take to a person instead of refusing it alone, until the director's verdicts raise this judge's trust
    return dict(choice='fail' if f else 'pass', confidence=0.65 if f else 0.6, reason=reason, evidence=ev)
