"""Video generator adapters. The CreatorOne Video Model plugs in here; nothing in this file is the model.

  CommandGenerator  runs CREATORONE_GENERATOR_CMD, e.g. the model's own sampling script on the user's PC.
                    Placeholders: {packet} {output} {seconds} {frames} {width} {height} {fps} {prompt} {seed} {acting}
                    The packet JSON path is also in the CREATORONE_PACKET environment variable, so the same
                    command Cinema Studios already uses ({output} {seconds} {width} {height} {prompt}) still works.
  HttpGenerator     POSTs the packet JSON to CREATORONE_GENERATOR_URL; the reply is the video bytes or {"url"}.
  CharacterGenerator  2D animated characters that act the shot (animator.py). For whole projects or single shots.
  StandInGenerator  TEST ONLY. Draws placeholder footage with ffmpeg (no AI) that follows the packet: environment
                    colour, lighting, character boxes in their costume colour moving on from where the previous
                    shot left them, and each speaker's voice reference as the audio. It exists to test long-form
                    planning, continuity checks, joining, replacement and export at full runtime.
"""
import hashlib
import json
import os
import shlex
import subprocess
import urllib.request

from . import media


def get_generator(name=None):
    name = name or os.environ.get('CREATORONE_RUNTIME_GENERATOR')
    if name == 'standin':
        return StandInGenerator()
    if name == 'character':
        from .animator import CharacterGenerator
        return CharacterGenerator()
    if name in (None, 'command') and os.environ.get('CREATORONE_GENERATOR_CMD'):
        return CommandGenerator(os.environ['CREATORONE_GENERATOR_CMD'])
    if name in (None, 'http') and os.environ.get('CREATORONE_GENERATOR_URL'):
        return HttpGenerator(os.environ['CREATORONE_GENERATOR_URL'])
    raise RuntimeError('No CreatorOne generator configured: set CREATORONE_GENERATOR_CMD or CREATORONE_GENERATOR_URL '
                       '(or CREATORONE_RUNTIME_GENERATOR=standin for tests).')


def _write_packet(packet, output):
    p = os.path.splitext(output)[0] + '.packet.json'
    with open(p, 'w') as f:
        json.dump(packet, f, indent=1)
    return p


class CommandGenerator:
    name = 'command'

    def __init__(self, cmd):
        self.cmd = cmd

    def generate(self, packet, output):
        pk = _write_packet(packet, output)
        fill = {'packet': pk, 'output': output, 'seconds': packet['seconds'], 'frames': packet['frames'],
                'width': packet['width'], 'height': packet['height'], 'fps': packet['fps'],
                'prompt': packet['prompt'], 'seed': packet['seed'], 'acting': packet.get('acting_prompt', '')}
        args = [a.format(**fill) for a in shlex.split(self.cmd)]
        subprocess.run(args, check=True, timeout=6 * 3600, env=dict(os.environ, CREATORONE_PACKET=pk))
        if not os.path.isfile(output):
            raise RuntimeError('Generator finished without writing ' + output)
        return {}


class HttpGenerator:
    name = 'http'

    def __init__(self, url):
        self.url = url

    def generate(self, packet, output):
        _write_packet(packet, output)
        req = urllib.request.Request(self.url, method='POST', data=json.dumps(packet).encode(),
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=6 * 3600) as r:
            body = r.read()
            if r.headers.get('Content-Type', '').startswith('application/json'):
                urllib.request.urlretrieve(json.loads(body)['url'], output)
            else:
                with open(output, 'wb') as f:
                    f.write(body)
        return {}


def _hash_rgb(key, lo=40, hi=200):
    h = hashlib.sha256(str(key).encode()).digest()
    return [lo + h[i] * (hi - lo) // 255 for i in range(3)]


def _hex(rgb):
    return '0x%02x%02x%02x' % tuple(int(max(0, min(255, c))) for c in rgb)


class StandInGenerator:
    """TEST ONLY placeholder footage; see module docstring."""
    name = 'standin'

    def generate(self, packet, output):
        W, H, fps, secs = packet['width'], packet['height'], packet['fps'], packet['seconds']
        fault = packet.get('fault')
        if fault == 'fps':
            fps = 30
        if fault == 'size':
            W, H = W * 2 // 3, H * 2 // 3
        env = packet.get('environment') or {}
        bg = env.get('standin_rgb') or _hash_rgb(env.get('id', 'none'), 20, 110)
        light = packet.get('lighting') or {}
        bright = float(light.get('brightness', 0.0)) + (0.35 if fault == 'lighting_jump' else 0.0)
        warm = float(light.get('warmth', 0.0))
        carry = dict(packet.get('carry') or {})
        inputs, graph = [], []
        graph.append('color=c=%s:s=%dx%d:r=%d:d=%.6f,noise=alls=6:allf=t[bg0]' % (_hex(bg), W, H, fps, secs))
        last = 'bg0'
        bw, bh = W // 6, H // 3
        new_carry = {}
        for i, (cid, c) in enumerate(sorted(packet.get('characters', {}).items())):
            col = (c.get('costume') or {}).get('standin_rgb') or c.get('standin_rgb') or _hash_rgb(cid, 60, 240)
            if fault == 'costume':
                col = [255 - x for x in col]
            speed = float(c.get('standin_speed', W / 10.0))
            span = W - bw
            x0 = float(carry.get('x_' + cid, (i * 0.31 * span) % span))
            y = int(H * 0.15 + (i % 3) * H * 0.22)
            graph.append('color=c=%s:s=%dx%d:r=%d:d=%.6f[c%d]' % (_hex(col), bw, bh, fps, secs, i))
            # triangle-wave path so motion is continuous and never wraps (no jump at the edge)
            expr = "abs(mod(%.3f+%.3f*t,%d)-%d)" % (x0, speed, 2 * span, span) if span > 0 else '0'
            graph.append("[%s][c%d]overlay=x='%s':y=%d:shortest=1[v%d]" % (last, i, expr, y, i))
            last = 'v%d' % i
            # carry: position in the unfolded 0..2*span coordinate
            new_carry['x_' + cid] = round((x0 + speed * secs) % (2 * span), 3) if span > 0 else 0
        graph.append('[%s]eq=brightness=%.3f,colorbalance=rm=%.2f:bm=%.2f,format=yuv420p[vout]'
                     % (last, bright, 0.25 * warm, -0.25 * warm))
        # audio: each speaker's voice reference (stands in for the voice stage) or a tone; room tone under it
        speakers = [packet['characters'][s] for s in packet.get('speaking', []) if s in packet.get('characters', {})]
        a_in = []
        for j, sp in enumerate(speakers):
            ref = sp.get('voice_ref')
            if fault == 'voice' and sp.get('standin_wrong_voice'):
                ref = sp['standin_wrong_voice']
            if ref and os.path.isfile(ref):
                inputs += ['-stream_loop', '-1', '-i', ref]
                a_in.append('[%d:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:%.6f,asetpts=PTS-STARTPTS,volume=0.8[a%d]' % (len(inputs) // 4 - 1, secs, j))
            else:
                hz = sp.get('standin_voice_hz') or (110 + int(hashlib.sha256(sp['id'].encode()).hexdigest()[:2], 16))
                a_in.append('sine=f=%d:r=48000:d=%.6f,tremolo=f=4:d=0.7,aformat=channel_layouts=stereo,volume=0.3[a%d]' % (hz, secs, j))
        a_in.append('anoisesrc=r=48000:a=0.004:d=%.6f,aformat=channel_layouts=stereo[room]' % secs)
        mix = ''.join('[a%d]' % j for j in range(len(speakers))) + '[room]'
        a_in.append('%samix=inputs=%d:normalize=0:duration=longest,atrim=0:%.6f[aout]' % (mix, len(speakers) + 1, secs))
        fc = ';'.join(graph + a_in)
        frames = int(round(secs * fps))
        args = [media.FFMPEG, '-v', 'error', '-y'] + inputs + ['-filter_complex', fc, '-map', '[vout]', '-map', '[aout]',
                '-frames:v', str(frames), '-t', '%.6f' % secs, '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '26',
                '-g', str(fps * 2), '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', output]
        media.run(args, timeout=3600)
        return {'carry': new_carry}
