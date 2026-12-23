"""Couple test: the test lines spoken by a free voice model (Kokoro-82M, Apache-2.0), one file per line. Writes voices/line_N.wav (24 kHz) and voices/lines_timed.json."""
import os, json, numpy as np, soundfile as sf
from kokoro import KPipeline
H = os.path.dirname(os.path.abspath(__file__)); L = json.load(open(os.path.join(H, 'lines.json')))['lines']; os.makedirs(os.path.join(H, 'voices'), exist_ok=True)
P = KPipeline(lang_code='a'); V = dict(him='am_michael', her='af_heart'); out = []
for i, l in enumerate(L):
    a = np.concatenate([np.asarray(x[2]) for x in P(l['text'], voice=V[l['who']], speed=.92)]); f = f'voices/line_{i}.wav'; sf.write(os.path.join(H, f), a, 24000); out.append(dict(l, file=f, seconds=round(len(a) / 24000, 3)))
json.dump(out, open(os.path.join(H, 'voices/lines_timed.json'), 'w'), indent=1); print(json.dumps([(o['who'], o['seconds']) for o in out]))
