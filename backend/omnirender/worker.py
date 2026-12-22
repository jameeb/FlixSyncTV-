"""The program on a render machine:  python -m omnirender.worker --server https://site --key-file worker.key

It only calls out to the site (no open ports), holds one piece at a time, and can only ever see its own mode."""
import argparse
import os
import re
import socket
import subprocess
import tempfile
import threading
import time

import httpx

from . import engines as E


class Lost(Exception):
    pass


class Worker:
    def __init__(self, server, key, host=None, client=None, log=print):
        self.c = client or httpx.Client(base_url=server.rstrip('/') + '/api/omnirender/worker', timeout=120)
        self.h = {'X-Render-Key': key}; self.host = host or socket.gethostname(); self.log = log; self.engines = E.available()

    def _call(self, method, url, **kw):
        for k in range(5):                                       # a short network drop is not a lost piece
            try:
                r = self.c.request(method, url, headers=dict(self.h, **kw.pop('headers', {})), **kw)
            except httpx.TransportError:
                if k == 4:
                    raise
                time.sleep(min(8, 2 ** k)); continue
            if r.status_code == 409:
                raise Lost(r.text[:200])
            r.raise_for_status(); return r

    def once(self):
        """-> False when there was nothing to do."""
        job = self._call('POST', '/claim', json={'engines': self.engines, 'host': self.host}).json()
        if not job.get('task'):
            return False
        base = '/%s/' % job['task']; lease = {'X-Lease': job['lease']}; gone, over = threading.Event(), threading.Event()

        def beat():
            while not over.wait(job['lease_seconds'] / 3):
                try:
                    self._call('POST', base + 'heartbeat', headers=lease)
                except Lost:
                    gone.set(); return
                except Exception:
                    pass
        th = threading.Thread(target=beat, daemon=True); th.start()
        try:
            assets = {a: self._call('GET', base + 'asset/' + a, headers=lease).content for a in job['assets']}
            if job['kind'] == 'frames':
                import cv2

                def emit(i, rgb):
                    if gone.is_set():
                        raise Lost('stopped')
                    ok, png = cv2.imencode('.png', rgb[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1])
                    if not ok:
                        raise RuntimeError('could not save the frame')
                    self._call('PUT', base + 'frame/%d' % i, headers=lease, content=png.tobytes())
                if job['wanted']:
                    E.ENGINES[job['engine']].render(job['scene'], job['settings'], assets, job['wanted'], emit, gone.is_set)
                if gone.is_set():
                    raise Lost('stopped')
                self._call('POST', base + 'complete', headers=lease)
            else:
                self._call('POST', base + 'complete', headers=lease, content=self._finish(job, base, lease, assets, gone))
        except Lost as e:
            self.log('piece %s given up: %s' % (job['task'], e))
        except Exception as e:
            self.log('piece %s failed: %s' % (job['task'], e))
            try:
                self._call('POST', base + 'fail', headers=lease, json={'why': '%s: %s' % (type(e).__name__, e)})
            except Exception:
                pass                                             # the lease runs out and the piece is requeued
        finally:
            over.set(); th.join()
        return True

    def _finish(self, job, base, lease, assets, gone):
        """Seal one scene, or join the sealed scenes with the sound. The frame count is checked before anything is sent."""
        s = job['settings']; total = sum(x['frames'] for x in job['scenes']); one = job['kind'] == 'scene'
        with tempfile.TemporaryDirectory(prefix='omnirender_') as d:
            out = os.path.join(d, 'out.mp4'); cmd = [E.ffmpeg(), '-y', '-v', 'error']
            if one:
                p = subprocess.Popen(cmd + ['-f', 'image2pipe', '-c:v', 'png', '-r', str(s['fps']), '-i', '-', '-c:v', 'libx264', '-preset', 'ultrafast',
                                            '-crf', '6', '-pix_fmt', 'yuv420p', '-r', str(s['fps']), out], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
                try:
                    for i in range(total):
                        if gone.is_set():
                            raise Lost('stopped')
                        p.stdin.write(self._call('GET', base + 'source/%s/%d' % (job['scenes'][0]['id'], i), headers=lease).content)
                except BrokenPipeError:
                    pass
                except BaseException:
                    p.kill(); p.communicate(); raise
                err = p.communicate()[1]; code = p.returncode
            else:
                with open(os.path.join(d, 'list.txt'), 'w') as f:
                    for k, sc in enumerate(job['scenes']):
                        with open(os.path.join(d, 's%d.mp4' % k), 'wb') as g:
                            g.write(self._call('GET', base + 'scene/' + sc['id'], headers=lease).content)
                        f.write("file 's%d.mp4'\n" % k)
                snd = []
                if job['audio']:
                    with open(os.path.join(d, 'sound'), 'wb') as g:
                        g.write(assets[job['audio']])
                    snd = ['-i', os.path.join(d, 'sound')]
                grade = {'clean': 'eq=saturation=1.04', 'natural': 'eq=contrast=1.02'}.get(s.get('grade'), 'null')
                p = subprocess.Popen(cmd + ['-f', 'concat', '-safe', '0', '-i', os.path.join(d, 'list.txt')] + snd + ['-map', '0:v'] +
                                     (['-map', '1:a:0', '-af', 'apad', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000'] if snd else []) +
                                     ['-t', '%.6f' % (total / s['fps']), '-vf', grade, '-c:v', 'libx264', '-preset', s['encode'], '-crf', str(s['crf']),
                                      '-pix_fmt', 'yuv420p', '-r', str(s['fps']), '-movflags', '+faststart', out], stderr=subprocess.PIPE)
                while True:
                    try:
                        err = p.communicate(timeout=1)[1]; break
                    except subprocess.TimeoutExpired:
                        if gone.is_set():
                            p.kill(); p.communicate(); raise Lost('stopped')
                code = p.returncode
            if code:
                raise RuntimeError('encoding failed: ' + err.decode(errors='replace')[-300:])
            chk = subprocess.run([E.ffmpeg(), '-v', 'info', '-i', out, '-map', '0:v', '-f', 'null', '-'], capture_output=True, text=True)
            n = re.findall(r'frame=\s*(\d+)', chk.stderr)
            if chk.returncode or not n or int(n[-1]) != total:
                raise RuntimeError('the film has %s frames, expected %d' % (n[-1] if n else 'no', total))
            with open(out, 'rb') as f:
                return f.read()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(prog='omnirender.worker'); ap.add_argument('--server', required=True)
    ap.add_argument('--key-file', required=True, help='file holding the key shown when the machine was added'); ap.add_argument('--host')
    ap.add_argument('--until-idle', action='store_true')
    a = ap.parse_args(); w = Worker(a.server, open(a.key_file).read().strip(), a.host)
    print('engines on this machine:', ', '.join(w.engines) or 'none', flush=True)
    while True:
        try:
            busy = w.once()
        except httpx.HTTPStatusError as e:
            raise SystemExit('The site refused this machine (%d).' % e.response.status_code) if e.response.status_code in (401, 403) else e
        except httpx.TransportError:
            busy = False
        if not busy:
            if a.until_idle:
                break
            time.sleep(2)
