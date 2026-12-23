"""One world test on a GitHub CPU machine: AI picture (SDXL-Turbo) -> depth (MoGe, the rig's own depth.estimate) -> 3D world (studio3d/world.py)
-> 30-second full-size film drawn through VISTA's own link (vista.bridges.Studio3D) -> VISTA's judges. python world_film.py <test number> <out folder>
None of Jamee's pictures: every picture here is made fresh by the open model from the words in WORLDS.json."""
import json, os, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, '../../../backend'); sys.path.insert(0, B)
for k, v in dict(MONGO_URL='mongodb://localhost:1', DB_NAME='t', JWT_SECRET='x' * 40, SECRET_KEY='x' * 40).items(): os.environ.setdefault(k, v)
import cv2, numpy as np, torch
J = json.load(open(os.path.join(H, 'WORLDS.json'))); i, out = int(sys.argv[1]), sys.argv[2]; T = J['tests'][i]
if i not in J.get('only', range(len(J['tests']))): sys.exit(0)                    # this run repeats only some tests
os.makedirs(out, exist_ok=True); log = dict(test=T, run=J['run'])
t = time.time()                                                                       # the picture is made in its own process, so all its memory is handed back before depth and drawing
MAKE = """
import sys, torch, numpy as np, cv2
if not hasattr(torch.jit, 'script'): torch.jit.script = lambda f=None, *a, **k: f      # this torch dropped torch.jit.script; the picture maker still names it
from diffusers import StableDiffusionXLPipeline
p = StableDiffusionXLPipeline.from_pretrained('stabilityai/sdxl-turbo', variant='fp16', torch_dtype=torch.bfloat16, low_cpu_mem_usage=True); p.enable_attention_slicing(); p.vae.enable_tiling()
im = np.array(p(prompt=sys.argv[1], num_inference_steps=4, guidance_scale=0.0, width=1344, height=768, generator=torch.Generator().manual_seed(int(sys.argv[2]))).images[0])
cv2.imwrite(sys.argv[3], cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
"""
subprocess.run([sys.executable, '-c', MAKE, T['prompt'], str(J['seed'] + i), os.path.join(out, 'picture.jpg')], check=True); log['picture_seconds'] = round(time.time() - t)
im = cv2.cvtColor(cv2.imread(os.path.join(out, 'picture.jpg')), cv2.COLOR_BGR2RGB)
from creatorone_memory import depth as Dm
h, w = im.shape[:2]; t = time.time(); k = J.get('depth_scale', 7) ; print('depth', k, flush=True); d, f = Dm.estimate(cv2.resize(im, (w * k // 10 // 14 * 14, h * k // 10 // 14 * 14), interpolation=cv2.INTER_AREA), level=J.get('depth_level', 9)); print('depth done', flush=True); log['depth_scale'] = k / 10; log['depth_seconds'] = round(time.time() - t)
from studio3d import world as Wd
print('world', flush=True); t = time.time(); wd = Wd.build(im, d, f); Wd.save(wd, os.path.join(out, 'world.npz')); log['world'] = dict(seconds=round(time.time() - t), camera_height_m=round(float(wd['cam_loc'][2]), 2), ground_share=round(wd['ground_share'], 2), fov_deg=round(float(np.degrees(wd['hfov'])), 1), surfaces=int(len(wd['faces'])), behind=int(len(wd['back_faces'])))
from vista.bridges import Studio3D
os.environ['STUDIO3D_KEEP'] = os.path.join(out, 'png'); sc = dict(world=os.path.join(out, 'world.npz'), move=T['move'], frames=J['frames'], width=J['width'], samples=J['samples']); e = Studio3D(); why = e.can({'scene3d': sc})
if why: sys.exit(f"VISTA refused the shot: {why}")
t = time.time(); log['vista'] = e.generate({'scene3d': sc}, os.path.join(out, 'full.mp4')); log['film_seconds'] = round(time.time() - t)
r = subprocess.run([sys.executable, os.path.join(B, 'studio3d/judge.py'), 'world', os.path.join(out, 'full.mp4'), os.path.join(out, 'png'), sc['world'], T['move']], capture_output=True, text=True); print(r.stderr[-3000:])
log.update(json.loads(r.stdout)); json.dump(log, open(os.path.join(out, 'judge.json'), 'w'), indent=1); print(json.dumps(log, indent=1))
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', os.path.join(out, 'full.mp4'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(out, f"{i + 1:02d}_{T['name']}.mp4")], check=True)
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', os.path.join(out, 'full.mp4'), '-vf', 'fps=1/6,scale=384:-2,tile=5x1', '-frames:v', '1', os.path.join(out, 'sheet.jpg')], check=True)
