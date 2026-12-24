"""python -m creatorone_memory --image start.png --depth depth.npz --seconds 10 --move push_in --out shot.mp4"""
import argparse
import json
import os
import subprocess

import cv2
import numpy as np

from . import depth as depth_mod
from .moves import Life, fit
from .scene import SceneMemory


def render(rgb, dep, focal, seconds, out, move='push_in', fps=24, seed=0, subject=None, life=1.0, invent=0.02, crf=16, shake=0., every=1):
    mem = SceneMemory(rgb, dep, focal); n = int(round(seconds * fps))
    P, zoom, rep = fit(mem, move, n, fps, seed, invent)
    lf = Life(mem, subject, seed, life) if subject else None
    tr = lf.track(n, fps) if lf else None
    if shake: j = np.random.default_rng(seed).normal(0, shake * mem.unit, (n, 3)) * [1, 1, .2]; P = [(R, t + j[i]) for i, (R, t) in enumerate(P)]       # a camera held by hand; 0 is a steady one
    part = os.path.splitext(out)[0] + '.part.mp4'
    ff = subprocess.Popen([os.environ.get('CREATORONE_FFMPEG', 'ffmpeg'), '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                           '-s', '%dx%d' % (mem.w, mem.h), '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'fast',
                           '-crf', str(crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', part], stdin=subprocess.PIPE)
    worst = 0
    for i, (R, t) in enumerate(P):
        if i % every == 0:
            im, info = mem.frame(R, t, zoom, lf.at(i, tr) if lf else None)
        worst = max(worst, info['invented']); ff.stdin.write(im.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise RuntimeError('encoding failed')
    os.replace(part, out)                                                      # a stopped render never looks finished
    rep.update(frames=n, worst_invented=round(worst, 4))
    return rep


if __name__ == '__main__':
    a = argparse.ArgumentParser(prog='creatorone_memory')
    a.add_argument('--image', required=True); a.add_argument('--depth'); a.add_argument('--out', required=True)
    a.add_argument('--seconds', type=float, default=5); a.add_argument('--fps', type=int, default=24)
    a.add_argument('--width', type=int, default=1280); a.add_argument('--height', type=int, default=720)
    a.add_argument('--move', default='push_in'); a.add_argument('--seed', type=int, default=0)
    a.add_argument('--subject', help='x0,y0,x1,y1 as fractions of the picture')
    v = a.parse_args()
    im = cv2.cvtColor(cv2.imread(v.image), cv2.COLOR_BGR2RGB)
    s = max(v.width / im.shape[1], v.height / im.shape[0])
    im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    y, x = (im.shape[0] - v.height) // 2, (im.shape[1] - v.width) // 2
    im = np.ascontiguousarray(im[y:y + v.height, x:x + v.width])
    if v.depth and os.path.exists(v.depth):
        z = np.load(v.depth); d, f = z['d'], float(z['f'])
    else:
        d, f = depth_mod.estimate(cv2.resize(im, (v.width * 7 // 10 // 14 * 14, v.height * 7 // 10 // 14 * 14), interpolation=cv2.INTER_AREA))
        if v.depth:
            np.savez_compressed(v.depth, d=d, f=f)
    print(json.dumps(render(im, d, f, v.seconds, v.out, v.move, v.fps, v.seed, [float(q) for q in v.subject.split(',')] if v.subject else None)))
