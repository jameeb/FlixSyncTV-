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
J = json.load(open(os.path.join(H, 'MINUTES.json'))); F = J['piece_seconds'] * J['fps']; P = J['parts_per_piece']; a = sys.argv[1:]
MAKE = """
import sys, torch, numpy as np, cv2
if not hasattr(torch.jit, 'script'): torch.jit.script = lambda f=None, *a, **k: f      # this torch dropped torch.jit.script; the picture maker still names it
from diffusers import StableDiffusionXLPipeline
p = StableDiffusionXLPipeline.from_pretrained('stabilityai/sdxl-turbo', variant='fp16', torch_dtype=torch.bfloat16, low_cpu_mem_usage=True); p.enable_attention_slicing(); p.vae.enable_tiling()
im = np.array(p(prompt=sys.argv[1], num_inference_steps=4, guidance_scale=0.0, width=1344, height=768, generator=torch.Generator().manual_seed(int(sys.argv[2]))).images[0])
cv2.imwrite(sys.argv[3], cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
"""
if a[0] == 'matrix':
    print(json.dumps([dict(film=i, part=k) for i, f in enumerate(J['films']) for k in range(len(f['moves']) * P)]))
elif a[0] == 'prep':
    import cv2, numpy as np
    i, out = int(a[1]), a[2]; T = J['films'][i]; os.makedirs(out, exist_ok=True); log = dict(film=T, run=J['run']); t = time.time()
    subprocess.run([sys.executable, '-c', MAKE, T['prompt'], str(T['seed']), os.path.join(out, 'picture.jpg')], check=True); log['picture_seconds'] = round(time.time() - t)
    im = cv2.cvtColor(cv2.imread(os.path.join(out, 'picture.jpg')), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    from creatorone_memory import depth as Dm
    t = time.time(); d, f = Dm.estimate(cv2.resize(im, (w * 7 // 10 // 14 * 14, h * 7 // 10 // 14 * 14), interpolation=cv2.INTER_AREA)); log['depth_seconds'] = round(time.time() - t)
    from studio3d import world as Wd
    wd = Wd.build(im, d, f); Wd.save(wd, os.path.join(out, 'world.npz')); log['world'] = dict(ground_share=round(wd['ground_share'], 2), fov_deg=round(float(np.degrees(wd['hfov'])), 1), surfaces=int(len(wd['faces'])), behind=int(len(wd['back_faces'])))
    json.dump(log, open(os.path.join(out, 'prep.json'), 'w'), indent=1); print(json.dumps(log))
elif a[0] == 'draw':
    i, k, wdir, out = int(a[1]), int(a[2]), a[3], a[4]; T = J['films'][i]; piece, n = k // P, F // P; start = (k % P) * n; os.makedirs(out, exist_ok=True)
    from vista.bridges import Studio3D
    from studio3d import judge
    keep = os.path.join(out, 'png'); os.environ['STUDIO3D_KEEP'] = keep; sc = dict(world=os.path.join(wdir, 'world.npz'), move=T['moves'][piece], start=start, frames=n, total=F, width=J['width'], samples=J['samples']); e = Studio3D(); why = e.can({'scene3d': sc})
    if why: sys.exit(f"VISTA refused the shot: {why}")
    t = time.time(); r = e.generate({'scene3d': sc}, os.path.join(out, f'part{k:03d}.mp4')); json.dump(dict(part=k, vista=r, seconds=round(time.time() - t), holes=judge.holes_of(keep)), open(os.path.join(out, f'part{k:03d}.json'), 'w'))
    subprocess.run(['rm', '-rf', keep])
elif a[0] == 'join':
    import glob
    i, pdir, wdir, out = int(a[1]), a[2], a[3], a[4]; T = J['films'][i]; os.makedirs(out, exist_ok=True); n = len(T['moves']) * P
    M = [os.path.join(pdir, f'part{k:03d}.mp4') for k in range(n)]; miss = [m for m in M if not os.path.exists(m)]
    if miss: sys.exit(f"{len(miss)} of {n} parts are missing; a film with missing parts is never joined")
    open(os.path.join(out, 'list.txt'), 'w').write(''.join(f"file '{os.path.abspath(m)}'\n" for m in M)); full = os.path.join(out, 'full.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', os.path.join(out, 'list.txt'), '-c', 'copy', full], check=True)
    D = [json.load(open(os.path.join(pdir, f'part{k:03d}.json'))) for k in range(n)]; json.dump(sum((d['holes'] for d in D), []), open(os.path.join(out, 'holes.json'), 'w'))
    env = dict(os.environ, JUDGE_MIN_SECONDS=str(J['piece_seconds'] * len(T['moves'])))
    r = subprocess.run([sys.executable, os.path.join(B, 'studio3d/judge.py'), 'world', full, os.path.join(out, 'holes.json'), os.path.join(wdir, 'world.npz'), ','.join(T['moves']) if len(T['moves']) > 1 else T['moves'][0], str(F)], capture_output=True, text=True, env=env); print(r.stderr[-3000:])
    log = json.load(open(os.path.join(wdir, 'prep.json'))); log['draw_machine_minutes'] = round(sum(d['seconds'] for d in D) / 60); log.update(json.loads(r.stdout)); json.dump(log, open(os.path.join(out, 'judge.json'), 'w'), indent=1); print(json.dumps(log, indent=1))
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', full, '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(out, f"{i + 1:02d}_{T['name']}.mp4")], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', full, '-vf', f"fps=1/{12 * len(T['moves'])},scale=384:-2,tile=5x1", '-frames:v', '1', os.path.join(out, 'sheet.jpg')], check=True)
    for x in ('full.mp4', 'list.txt'): os.remove(os.path.join(out, x))
    subprocess.run(['cp', os.path.join(wdir, 'picture.jpg'), out])
