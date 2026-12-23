"""Couple test: the test lines spoken by a free voice model (Piper, MIT; voices en_US ryan-high and lessac-high from rhasspy/piper-voices), one file per line.
Writes voices/line_N.wav and voices/lines_timed.json. (Kokoro was tried first; its text front end does not load with current PyTorch.)"""
import os, json, wave
from huggingface_hub import hf_hub_download
from piper import PiperVoice
H = os.path.dirname(os.path.abspath(__file__)); L = json.load(open(os.path.join(H, 'lines.json')))['lines']; os.makedirs(os.path.join(H, 'voices'), exist_ok=True)
V = {}
for who, (lang, name, q) in dict(him=('en_US', 'ryan', 'high'), her=('en_US', 'lessac', 'high')).items():
    base = f'en/{lang}/{name}/{q}/{lang}-{name}-{q}.onnx'; m = hf_hub_download('rhasspy/piper-voices', base); hf_hub_download('rhasspy/piper-voices', base + '.json'); V[who] = PiperVoice.load(m)
out = []
for i, l in enumerate(L):
    f = f'voices/line_{i}.wav'; p = os.path.join(H, f)
    with wave.open(p, 'wb') as w:
        v = V[l['who']]
        if hasattr(v, 'synthesize_wav'): v.synthesize_wav(l['text'], w)
        else: v.synthesize(l['text'], w)
    with wave.open(p) as w: sec = w.getnframes() / w.getframerate()
    out.append(dict(l, file=f, seconds=round(sec, 3)))
json.dump(out, open(os.path.join(H, 'voices/lines_timed.json'), 'w'), indent=1); print(json.dumps([(o['who'], o['seconds']) for o in out]))
