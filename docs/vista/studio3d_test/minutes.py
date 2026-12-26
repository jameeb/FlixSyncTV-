"""Jamee's rule (Dec 23 2026): the model's base piece is 1 minute and it must reach feature-film length. This test draws 1-minute films and one film of five 1-minute pieces
cut together, each from an AI picture made fresh by an open model (none of his pictures) -> 3D world -> drawn through VISTA's own link -> judged by VISTA.
A minute is split across several GitHub machines and joined in order.
  python minutes.py matrix            -> the drawing jobs, for GitHub
  python minutes.py prep <film> <out> -> picture, depth, 3D world
  python minutes.py draw <film> <part> <world folder> <out>
  python minutes.py join <film> <parts folder> <world folder> <out>"""
import json, os, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, '../../../backend'); sys.path.insert(0, B)
for k, v in dict(MONGO_URL='mongodb://localhost:1', DB_NAME='t', JWT_SECRET='x' * 40, SECRET_KEY='x' * 40).items(): os.environ.setdefault(k, v)
J = json.load(open(os.path.join(H, os.environ.get('STUDIO3D_JOB', 'MINUTES.json')))); F = J['piece_seconds'] * J['fps']; P = J['parts_per_piece']; a = sys.argv[1:]
if a[0] == 'matrix':
    print(json.dumps([dict(film=i, part=k) for i, f in enumerate(J['films']) for k in range(len(f['moves']) * P)]))
elif a[0] == 'prep':
    import cv2, numpy as np
    i, out = int(a[1]), a[2]; T = J['films'][i]; os.makedirs(out, exist_ok=True); log = dict(film=T, run=J['run']); t = time.time()
    if T.get('picture') and os.path.exists(os.path.join(H, T['picture'])): subprocess.run(['cp', os.path.join(H, T['picture']), os.path.join(out, 'picture.jpg')], check=True); log['picture_from'] = T['picture']   # the same AI picture as an earlier run
    else: subprocess.run([sys.executable, os.path.join(H, 'make_picture.py'), T['prompt'], str(T['seed']), os.path.join(out, 'picture.jpg')], check=True)
    log['picture_seconds'] = round(time.time() - t)
    im = cv2.cvtColor(cv2.imread(os.path.join(out, 'picture.jpg')), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    from creatorone_memory import depth as Dm
    t = time.time(); d, f = Dm.estimate(cv2.resize(im, (w * 7 // 10 // 14 * 14, h * 7 // 10 // 14 * 14), interpolation=cv2.INTER_AREA)); log['depth_seconds'] = round(time.time() - t)
    from studio3d import world as Wd
    print('depth done', log['depth_seconds'], flush=True); t = time.time(); wd = Wd.build(im, d, f); log['world_seconds'] = round(time.time() - t)
    if T.get('live'):                                                                    # where the life is: colour, depth, and the open detectors (OWLv2 + SAM)
        from studio3d import live
        t = time.time(); Mk = live.masks(im, cv2.resize(d, (w, h), interpolation=cv2.INTER_NEAREST), T['live'], detectors=True); log['live_found'] = {k: round(float((v > .3).mean()), 4) for k, v in Mk.items()}; log['live_seconds'] = round(time.time() - t)
        for k, v in Mk.items(): wd['live_' + k] = v.astype(np.float16)
    if T.get('anchors'):                                                                 # where the things the people's plans point at stand (the fireplace, the shore): OWLv2 boxes read off the 3D surface
        from studio3d import live
        t = time.time(); An = live.anchors(im, wd, T['anchors']); wd.update(An); log['anchors'] = {k[7:]: [round(x, 2) for x in v] for k, v in An.items() if not k.endswith('_box')}; log['anchor_seconds'] = round(time.time() - t)
    Wd.save(wd, os.path.join(out, 'world.npz')); log['world'] = dict(ground_share=round(wd['ground_share'], 2), fov_deg=round(float(np.degrees(wd['hfov'])), 1), surfaces=int(len(wd['faces'])), behind=int(len(wd['back_faces'])))
    from studio3d.studio import steady_world                                              # the 3D world is checked along its camera moves before any frame is drawn: no gaps, or a smaller move
    t = time.time(); log['world_check'] = steady_world(os.path.join(out, 'world.npz'), T['moves']); log['world_check_seconds'] = round(time.time() - t)
    json.dump(log, open(os.path.join(out, 'prep.json'), 'w'), indent=1); print(json.dumps(log))
elif a[0] == 'probe':                                                                     # a quick look before a long film: three frames, small, with where the people walk and their shadows shown
    import cv2, numpy as np, re
    i, wdir, out = int(a[1]), a[2], a[3]; T = J['films'][i]; os.makedirs(out, exist_ok=True)
    from vista.bridges import Studio3D
    rows, info = [], dict(film=T['name'], frames=[])
    for x in ([min(F - 1, int(q * J['fps'])) for q in J['probe_at']] if J.get('probe_at') else (0, F // 2, F - 1)):
        keep = os.path.join(out, f'k{x}'); os.environ['STUDIO3D_KEEP'] = keep; t = time.time()
        sc = dict(world=os.path.join(wdir, 'world.npz'), move=T['moves'][0], start=x, frames=1, total=F, width=960, samples=4, cast=T['cast'], cast_samples=8, **({'live': T['live']} if T.get('live') else {}))
        Studio3D().generate({'scene3d': sc}, os.path.join(out, f'p{x}.mp4')); im = cv2.imread(os.path.join(keep, f'{x:04d}.png'))
        ac = cv2.imread(os.path.join(keep, 'actors', f'actor_{x:04d}.png'), -1)[..., 3]; sh = cv2.imread(os.path.join(keep, 'actors', f'shadow_{x:04d}.png'), -1)[..., 3]
        ac, sh = [cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA) for m in (ac, sh)]
        ov = im.copy(); ov[..., 2] = np.maximum(ov[..., 2], (sh.astype(np.float32) * 3).clip(0, 255).astype(np.uint8)); ov[..., 1] = np.maximum(ov[..., 1], ac)
        rows.append(np.hstack([im, ov])); lg = open(os.path.join(keep, 'actors', 'alog.txt')).read(); m = re.search(r'lanes (\[.*\])', lg)
        a_s, s_s = [cv2.resize(q, (240, 135), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 for q in (ac, sh)]; mk = a_s > .5; gr = []   # the judge's own ground test, on this frame
        nl, lb = cv2.connectedComponents(mk.astype(np.uint8))
        for j in range(1, nl):
            ys, xs = np.nonzero(lb == j); y1 = ys.max()
            if len(ys) < 6 or y1 >= 133: continue
            xs_f = xs[ys > y1 - 3]; gr.append(round(float(s_s[max(0, y1 - 3):y1 + 5, max(0, xs_f.min() - 6):xs_f.max() + 7].mean()), 3))
        info['frames'].append(dict(frame=x, seconds=round(time.time() - t), people_area=round(float((ac > 127).mean()), 4), shadow_max=int(sh.max()), shadow_at_feet=gr, lanes=json.loads(m.group(1)) if m else None))
        subprocess.run(['rm', '-rf', keep, os.path.join(out, f'p{x}.mp4')])
    from studio3d import world as Wd                                                      # where the walks may go: green = walkable ground, blue = the water found, yellow = flat ground that is not walkable
    w = Wd.load(os.path.join(wdir, 'world.npz')); V = np.asarray(w['verts']); gw = len(np.unique(np.asarray(w['uv'])[:, 0])); gh = len(V) // gw; pic = cv2.imread(os.path.join(wdir, 'picture.jpg')); H_, W_ = pic.shape[:2]
    G = Wd.walkable(w); flat = np.abs(V[:, 2]) < .12; mp = (pic * .5).astype(np.uint8)
    if gw * gh == len(V):
        fl = cv2.resize(flat.reshape(gh, gw).astype(np.uint8), (W_, H_), interpolation=cv2.INTER_NEAREST) > 0; mp[fl] = (mp[fl] * .5 + np.array([0, 160, 200]) * .5).astype(np.uint8)
        P_ = V.reshape(gh, gw, 3)[..., :2].reshape(-1, 2); from scipy.spatial import cKDTree; d_, _ = cKDTree(G).query(P_, distance_upper_bound=1e-4) if len(G) else (np.full(len(P_), np.inf), 0)
        wk = cv2.resize((np.isfinite(d_) & flat).reshape(gh, gw).astype(np.uint8), (W_, H_), interpolation=cv2.INTER_NEAREST) > 0; mp[wk] = (mp[wk] * .4 + np.array([0, 255, 0]) * .6).astype(np.uint8)
    if 'live_water' in w: wm = cv2.resize(np.asarray(w['live_water'], np.float32), (W_, H_)) > .3; mp[wm] = (mp[wm] * .4 + np.array([255, 80, 0]) * .6).astype(np.uint8); info['water_share'] = round(float(wm.mean()), 3)
    for k_ in [k_ for k_ in w if str(k_).startswith('anchor_') and str(k_).endswith('_box')]:   # the things the plans point at, boxed and named
        x0_, y0_, x1_, y1_ = [int(v_) for v_ in w[k_]]; cv2.rectangle(mp, (x0_, y0_), (x1_, y1_), (0, 0, 255), 3); cv2.putText(mp, k_[7:-4], (x0_ + 4, y0_ + 30), 0, 1.2, (0, 0, 255), 3)
    info['anchors'] = {str(k_)[7:]: [round(float(v_), 2) for v_ in w[k_]] for k_ in w if str(k_).startswith('anchor_') and not str(k_).endswith('_box')}
    info['walkable_points'] = int(len(G)); cv2.imwrite(os.path.join(out, 'walkable.jpg'), cv2.resize(mp, (960, 960 * H_ // W_)), [cv2.IMWRITE_JPEG_QUALITY, 85])
    cv2.imwrite(os.path.join(out, 'probe.jpg'), cv2.resize(np.vstack(rows), None, fx=.6, fy=.6, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 85])
    json.dump(info, open(os.path.join(out, 'probe.json'), 'w'), indent=1); print(json.dumps(info))
elif a[0] == 'draw':
    i, k, wdir, out = int(a[1]), int(a[2]), a[3], a[4]; T = J['films'][i]; piece, n = k // P, F // P; start = (k % P) * n; os.makedirs(out, exist_ok=True)
    from vista.bridges import Studio3D
    from studio3d import judge
    keep = os.path.join(out, 'png'); os.environ['STUDIO3D_KEEP'] = keep; sc = dict(world=os.path.join(wdir, 'world.npz'), move=T['moves'][piece], start=start, frames=n, total=F, width=J['width'], samples=J['samples'], **({'live': T['live']} if T.get('live') else {}), **({'cast': T['cast'], 'cast_samples': J.get('cast_samples', 16)} if T.get('cast') else {})); e = Studio3D(); why = e.can({'scene3d': sc})
    if why: sys.exit(f"VISTA refused the shot: {why}")
    t = time.time(); r = e.generate({'scene3d': sc}, os.path.join(out, f'part{k:03d}.mp4')); json.dump(dict(part=k, vista=r, seconds=round(time.time() - t), holes=judge.holes_of(keep)), open(os.path.join(out, f'part{k:03d}.json'), 'w'))
    if T.get('cast'):                                                                    # where the people were drawn, small, for the judge
        import cv2, numpy as np
        np.savez_compressed(os.path.join(out, f'part{k:03d}_people.npz'), **judge.pack_people(os.path.join(keep, 'actors'), range(start, start + n)))
    subprocess.run(['rm', '-rf', keep])
elif a[0] == 'join':
    import glob
    i, pdir, wdir, out = int(a[1]), a[2], a[3], a[4]; T = J['films'][i]; os.makedirs(out, exist_ok=True); n = len(T['moves']) * P
    M = [os.path.join(pdir, f'part{k:03d}.mp4') for k in range(n)]; miss = [m for m in M if not os.path.exists(m)]
    if miss: sys.exit(f"{len(miss)} of {n} parts are missing; a film with missing parts is never joined")
    open(os.path.join(out, 'list.txt'), 'w').write(''.join(f"file '{os.path.abspath(m)}'\n" for m in M)); full = os.path.join(out, 'full.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', os.path.join(out, 'list.txt'), '-c', 'copy', full], check=True)
    D = [json.load(open(os.path.join(pdir, f'part{k:03d}.json'))) for k in range(n)]; json.dump(sum((d['holes'] for d in D), []), open(os.path.join(out, 'holes.json'), 'w'))
    if T.get('cast'):
        import numpy as np
        Z = [np.load(os.path.join(pdir, f'part{k:03d}_people.npz')) for k in range(n)]; np.savez_compressed(os.path.join(out, 'people.npz'), actor=np.concatenate([z['actor'] for z in Z]), shadow=np.concatenate([z['shadow'] for z in Z]), **({'marks': np.concatenate([z['marks'] for z in Z])} if all('marks' in z for z in Z) and len({z['marks'].shape[1] for z in Z}) == 1 else {})); os.environ['JUDGE_PEOPLE'] = os.path.join(out, 'people.npz')
    env = dict(os.environ, JUDGE_MIN_SECONDS=str(J['piece_seconds'] * len(T['moves'])), JUDGE_LIVE=','.join(T.get('live', [])), JUDGE_MUST=','.join(T.get('must', [])))
    r = subprocess.run([sys.executable, os.path.join(B, 'studio3d/judge.py'), 'world', full, os.path.join(out, 'holes.json'), os.path.join(wdir, 'world.npz'), ','.join(T['moves']) if len(T['moves']) > 1 else T['moves'][0], str(F)], capture_output=True, text=True, env=env); print(r.stderr[-3000:])
    log = json.load(open(os.path.join(wdir, 'prep.json'))); log['draw_machine_minutes'] = round(sum(d['seconds'] for d in D) / 60); log.update(json.loads(r.stdout)); json.dump(log, open(os.path.join(out, 'judge.json'), 'w'), indent=1); print(json.dumps(log, indent=1))
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', full, '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(out, f"{i + 1:02d}_{T['name']}.mp4")], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', full, '-vf', f"fps=1/{J['piece_seconds'] / 5 * len(T['moves'])},scale=384:-2,tile=5x1", '-frames:v', '1', os.path.join(out, 'sheet.jpg')], check=True)
    for x in ('full.mp4', 'list.txt'): os.remove(os.path.join(out, x))
    subprocess.run(['cp', os.path.join(wdir, 'picture.jpg'), out])
