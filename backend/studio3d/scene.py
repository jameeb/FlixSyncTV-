"""A whole scene in one call, for VISTA: a picture becomes a 3D world (depth, ground, what lies behind), the world is checked along its camera moves,
life is found in it (fire, water, waves, sky, leaves, lights, streets; rain or snow over it), people and the tiger are cast into it, and it is filmed and judged.

    make_world(picture, out_npz, moves, live=None, depth=None, focal=None, detectors=False, anchors=None) -> log (anchors: things to find for the plans, from live.THINGS)
    film(world_npz, output, moves, seconds, live=None, must=None, cast=None, width=1920, samples=6, cast_samples=16) -> scores

Each part can also run on its own machine (that is how the GitHub test farm runs it: docs/vista/studio3d_test/minutes.py); this is the same route on one machine.
"""
import json, os, tempfile, time
import numpy as np


def make_world(picture, out_npz, moves, live=None, depth=None, focal=None, detectors=False, anchors=None):
    """picture: path of a picture. depth/focal: a depth map (H,W, 0 = no surface) and focal length in pixels of that map, or None to have MoGe make them.
    -> log of what was found and how long each step took."""
    import cv2
    from . import world as Wd
    from .studio import steady_world
    log = {}; t = time.time(); im = cv2.cvtColor(cv2.imread(picture), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    if depth is None:
        from creatorone_memory import depth as Dm
        depth, focal = Dm.estimate(cv2.resize(im, (w * 7 // 10 // 14 * 14, h * 7 // 10 // 14 * 14), interpolation=cv2.INTER_AREA)); log['depth_seconds'] = round(time.time() - t)
    t = time.time(); W = Wd.build(im, np.asarray(depth, np.float32), float(focal)); log['world_seconds'] = round(time.time() - t)
    if live:
        from . import live as Lv
        t = time.time(); M = Lv.masks(im, cv2.resize(np.asarray(depth, np.float32), (w, h), interpolation=cv2.INTER_NEAREST), list(live), detectors=detectors)
        log['live_found'] = {k: round(float((v > .3).mean()), 4) for k, v in M.items()}; log['live_seconds'] = round(time.time() - t)
        for k, v in M.items(): W['live_' + k] = v.astype(np.float16)
    if anchors:
        from . import live as Lv
        t = time.time(); An = Lv.anchors(im, W, list(anchors)); W.update(An); log['anchors'] = {k[7:]: [round(x, 2) for x in v] for k, v in An.items() if not k.endswith('_box')}; log['anchor_seconds'] = round(time.time() - t)
    Wd.save(W, out_npz); log['world'] = dict(ground_share=round(W['ground_share'], 2), fov_deg=round(float(np.degrees(W['hfov'])), 1), surfaces=int(len(W['faces'])), behind=int(len(W['back_faces'])))
    t = time.time(); log['world_check'] = steady_world(out_npz, list(moves)); log['world_check_seconds'] = round(time.time() - t)
    return log


def film(world_npz, output, moves, seconds=30, live=None, must=None, cast=None, width=1920, samples=6, cast_samples=16, fps=24, keep=None):
    """Films the scene: each camera move in turn for `seconds`, cut together, then VISTA's judges. -> scores (judge.world_film plus score, weakest, passed)."""
    import cv2, subprocess
    from . import studio, judge
    n = int(seconds * fps); tmp = tempfile.mkdtemp(); parts, holes, A, S, MKS = [], [], [], [], []
    for k, mv in enumerate(moves):
        kd = keep or os.path.join(tmp, f'keep{k}'); os.environ['STUDIO3D_KEEP'] = kd; sc = dict(world=world_npz, move=mv, frames=n, total=n, width=width, samples=samples)
        if live: sc['live'] = list(live)
        if cast: sc['cast'] = list(cast); sc['cast_samples'] = cast_samples
        why = studio.problem(sc) or studio.check()
        if why: raise RuntimeError(why)
        out = os.path.join(tmp, f'part{k}.mp4'); studio.draw(sc, out); parts.append(out); holes += judge.holes_of(kd)
        if cast:
            pk = judge.pack_people(os.path.join(kd, 'actors'), range(n)); A += list(pk['actor']); S += list(pk['shadow']); MKS.append(pk['marks'])
        os.environ.pop('STUDIO3D_KEEP', None)
    lst = os.path.join(tmp, 'list.txt'); open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', output], check=True)
    hj = os.path.join(tmp, 'holes.json'); json.dump(holes, open(hj, 'w')); env = {'JUDGE_LIVE': ','.join(live or []), 'JUDGE_MUST': ','.join(must or [])}
    if cast: pz = os.path.join(tmp, 'people.npz'); np.savez_compressed(pz, actor=np.array(A, np.uint8), shadow=np.array(S, np.uint8), **({'marks': np.concatenate(MKS)} if MKS and all(len(x) for x in MKS) and len({x.shape[1] for x in MKS}) == 1 else {})); env['JUDGE_PEOPLE'] = pz
    old = {k: os.environ.get(k) for k in env}; os.environ.update(env)
    try: m = judge.world_film(output, hj, world_npz, moves[0] if len(moves) == 1 else list(moves), n)
    finally:
        for k, v in old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
    s, w = judge.score(m); return dict(measures={k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()}, score=s, weakest=w, passed=s >= 80 and m.get('_seconds', 0) >= 30)
