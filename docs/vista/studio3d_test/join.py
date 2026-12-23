"""Joins the parts in order, then VISTA's animal judges score the whole film. python join.py <folder with partNN.mp4 and png/> <name>"""
import glob, json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../../../backend'))
d, name = sys.argv[1], sys.argv[2]; J = json.load(open(os.path.join(H, 'JOB.json'))); P = sorted(glob.glob(d + '/**/part*.mp4', recursive=True)); out = os.path.join(H, name); os.makedirs(out, exist_ok=True)
open(d + '/list.txt', 'w').write(''.join(f"file '{os.path.abspath(p)}'\n" for p in P)); full = d + '/full.mp4'
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', d + '/list.txt', '-c', 'copy', full], check=True)
png = d + '/png'; os.makedirs(png, exist_ok=True)
for p in glob.glob(d + '/**/png/*.png', recursive=True): os.replace(p, os.path.join(png, os.path.basename(p)))
r = subprocess.run([sys.executable, os.path.join(H, '../../../backend/studio3d/judge.py'), full, J['scene']['act'], str(J['scene'].get('start', 0)), png], capture_output=True, text=True); print(r.stderr[-2000:])
res = json.loads(r.stdout); res['job'] = J; json.dump(res, open(os.path.join(out, 'judge.json'), 'w'), indent=1); print(json.dumps(res, indent=1))
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', full, '-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(out, name + '.mp4')], check=True)
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', full, '-vf', 'fps=1/3,scale=480:-2,tile=5x2', '-frames:v', '1', os.path.join(out, 'sheet.jpg')], check=True)
