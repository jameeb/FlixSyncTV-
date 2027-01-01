"""Stem separation with Demucs (Meta, MIT code and weights, model htdemucs): vocals, drums, bass, other.
CPU: 30 s of music in ~22 s on 2 cores (measured Jan 1). Weights (~80 MB) download once into TORCH_HOME.
DEMUCS_PATH: folder holding the demucs package if it is not installed normally."""
import os
import sys


def separate(wav, out_dir, model="htdemucs"):
    if os.environ.get("DEMUCS_PATH") and os.environ["DEMUCS_PATH"] not in sys.path: sys.path.insert(0, os.environ["DEMUCS_PATH"])
    import numpy as np
    import subprocess
    import tempfile
    import torch
    import scipy.io.wavfile as W
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    torch.set_num_threads(int(os.environ.get("CREATORONE_MUSIC_THREADS", os.cpu_count() or 2)))
    m = get_model(model).eval(); os.makedirs(out_dir, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:                  # any input format -> 44.1 kHz stereo wav
        w = os.path.join(t, "in.wav"); subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ar", str(m.samplerate), "-ac", "2", w], check=True)
        sr, a = W.read(w)
    x = torch.from_numpy(a.T.astype(np.float32) / 32768)[None]
    with torch.no_grad(): y = apply_model(m, x, split=True, overlap=0.25, progress=False)[0]
    out = {}
    for s, v in zip(m.sources, y):
        p = os.path.join(out_dir, s + ".wav"); W.write(p, sr, (v.clamp(-1, 1).numpy().T * 32767).astype(np.int16)); out[s] = p
    return out
