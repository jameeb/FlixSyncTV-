"""Couple test round 3: the test lines in a more natural free voice model (Kokoro-82M, Apache-2.0; voices am_michael and af_heart), one file per line.
Writes voices_v2/line_N.wav (24 kHz) and voices_v2/lines_timed.json. Kokoro needs PyTorch 2.7 (newer drops what its text front end uses) for its text front end."""
import os, json, numpy as np, soundfile as sf
from kokoro import KPipeline
H = os.path.dirname(os.path.abspath(__file__)); SRC = os.environ.get('LINES', 'lines.json'); DIR = os.environ.get('VOICES', 'voices_v2'); L = json.load(open(os.path.join(H, SRC)))['lines']; os.makedirs(os.path.join(H, DIR), exist_ok=True)
P = KPipeline(lang_code='a'); V = dict(him='am_michael', her='af_heart'); SP = dict(him=.95, her=.9); out = []
for i, l in enumerate(L):
    a = np.concatenate([np.asarray(x[2] if not hasattr(x, 'audio') else x.audio) for x in P(l['text'], voice=V[l['who']], speed=SP[l['who']])]); f = f'{DIR}/line_{i}.wav'
    sf.write(os.path.join(H, f), a, 24000); out.append(dict(l, file=f, seconds=round(len(a) / 24000, 3)))
json.dump(out, open(os.path.join(H, DIR, 'lines_timed.json'), 'w'), indent=1); print(json.dumps([(o['who'], o['seconds']) for o in out]))
