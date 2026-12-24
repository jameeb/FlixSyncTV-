"""Does the model follow the prompt? Two measurements of our own (no outside scoring network).

1. prompt/seed ratio: 6 different prompts x 4 seeds. The mean pixel difference between two prompts with the same
   seed, divided by the mean difference between two seeds with the same prompt. Above 1 means changing the words
   changes the picture more than changing the random seed; v0.2 scored 2.0, v0.3 0.77.
2. caption gain: denoising loss with the right captions against shuffled captions, on held-out latents. The share
   of the loss the captions remove (v0.1 14.6%, v0.3 2.1%).

  python -m cvision.c1model.prompt_test --models MODELS/c1-v0.2-owner MODELS/c1-v0.3 [--replay replay.pt ...]
"""
import argparse
import itertools
import json

import numpy as np
import torch

from .diffusion import training_loss
from .model import C1Model

PROMPTS = [
    ("cinematic", "cinematic wide shot of a city skyline at sunset, dramatic clouds"),
    ("anime", "one piece anime, straw hat pirate grinning, bright sky"),
    ("kaiju", "kaiju, giant monster roaring over a burning city"),
    ("handwriting", "handwriting, cursive, neat cursive paragraph in black ink on lined paper"),
    ("billboard", "billboard, red billboard on a highway, text: \"OPEN NOW\""),
    ("painting", "painting of flowers in a vase"),
]


@torch.no_grad()
def prompt_seed_ratio(m: C1Model, steps: int = 25, guidance: float = 4.0):
    arr = {}
    for pi, (st, p) in enumerate(PROMPTS):
        ims = m.generate(p, n=4, steps=steps, seed=0, guidance=guidance, style=st if st in m.styles else "any")
        for s, im in enumerate(ims):
            arr[(pi, s)] = np.asarray(im.resize((64, 64)), dtype=np.float32)
    n = len(PROMPTS)
    bp = np.mean([np.abs(arr[(a, s)] - arr[(b, s)]).mean() for s in range(4) for a, b in itertools.combinations(range(n), 2)])
    bs = np.mean([np.abs(arr[(p, a)] - arr[(p, b)]).mean() for p in range(n) for a, b in itertools.combinations(range(4), 2)])
    return {"between_prompts": float(bp), "between_seeds": float(bs), "prompt_seed_ratio": float(bp / bs)}


@torch.no_grad()
def caption_gain(m: C1Model, latents: torch.Tensor, captions, styles, n: int = 384):
    idx = np.random.default_rng(0).choice(len(latents), min(n, len(latents)), replace=False)
    z0 = latents[idx].float()
    caps = [captions[i] for i in idx]
    sty = torch.tensor([m.style_id(styles[i]) for i in idx])
    shift = float(m.unet.config.get("noise_shift", 1.0))

    def loss(cs, ss):
        out = []
        for i in range(0, len(z0), 64):
            ids, msk = m.tok.batch(cs[i:i + 64])
            ctx, cm = m.unet.build_context(m.text(ids, msk), msk)
            torch.manual_seed(7)
            out.append(training_loss(lambda z, t: m.unet(z, t, ss[i:i + 64], ctx, cm), z0[i:i + 64], shift=shift)[1])
        return torch.cat(out).mean().item()

    true = loss(caps, sty)
    perm = np.random.default_rng(1).permutation(len(caps))
    shuf = loss([caps[j] for j in perm], sty)
    return {"loss_true_captions": true, "loss_shuffled_captions": shuf,
            "caption_gain_pct": float((shuf - true) / shuf * 100)}


FACE_PROMPTS = [
    ("photograph", "portrait photograph of a smiling woman, close up of her face"),
    ("photograph", "close up portrait of an old man with a beard"),
    ("photograph", "headshot of a young man looking at the camera"),
    ("painting", "portrait painting of a woman, oil on canvas"),
    ("anime", "anime girl portrait, close up face, big eyes"),
    ("cinematic", "cinematic close up of a man's face in warm light"),
]


@torch.no_grad()
def face_count(m: C1Model, steps: int = 25, guidance: float = 4.0, per: int = 4):
    """How many portrait prompts give a picture where a face is found. The finder is OpenCV's classic Haar face
    cascade (no neural network, used only to measure, never to draw). It misses side views and drawn faces, so
    the count is a floor, not a full score. Needs opencv-python-headless below 5 (5 dropped the cascades)."""
    import cv2
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    found = total = 0
    for st, p in FACE_PROMPTS:
        for im in m.generate(p, n=per, steps=steps, seed=0, guidance=guidance, style=st if st in m.styles else "any"):
            g = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2GRAY)
            faces = det.detectMultiScale(g, scaleFactor=1.1, minNeighbors=4, minSize=(max(24, im.size[0] // 8),) * 2)
            found += int(len(faces) > 0)
            total += 1
    return {"face_found": found, "face_prompts": total, "face_rate": found / total}


BODY_PROMPTS = [
    ("photograph", "full body of a person, a woman standing on a street, full-length photograph"),
    ("photograph", "full body of a person, a man walking in a park"),
    ("photograph", "full body of a person, a dancer on a stage"),
    ("cinematic", "cinematic full body shot of a man in a suit standing in the rain"),
]


@torch.no_grad()
def body_count(m: C1Model, steps: int = 25, guidance: float = 4.0, per: int = 4):
    """How many full-body prompts give a picture where a standing person is found, with OpenCV's classic HOG people
    finder (no neural network; measure only). Upscaled to 512 because the finder needs about 128 px tall people."""
    import cv2
    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    found = total = 0
    for st, p in BODY_PROMPTS:
        for im in m.generate(p, n=per, steps=steps, seed=0, guidance=guidance, style=st if st in m.styles else "any"):
            g = cv2.cvtColor(np.asarray(im.convert("RGB").resize((512, 512))), cv2.COLOR_RGB2BGR)
            rects, w = hog.detectMultiScale(g, winStride=(8, 8), padding=(8, 8), scale=1.05)
            found += int(len(w) > 0 and float(np.max(w)) >= 1.0)   # 1.0: below it the finder fires on blobs
            total += 1
    return {"body_found": found, "body_prompts": total, "body_rate": found / total}


def real_face_rate(images):
    """The same finder on real held-out photos, as the reference point."""
    import cv2
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    hits = 0
    for im in images:
        g = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2GRAY)
        hits += int(len(det.detectMultiScale(g, 1.1, 4, minSize=(max(24, im.size[0] // 8),) * 2)) > 0)
    return hits / max(1, len(images))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--replay", nargs="*", default=[], help="one replay.pt per model (optional) for caption gain")
    ap.add_argument("--guidance", type=float, default=4.0)
    a = ap.parse_args()
    out = {}
    for k, path in enumerate(a.models):
        m = C1Model.load(path, device="cpu")
        r = prompt_seed_ratio(m, guidance=a.guidance)
        try:
            r.update(face_count(m, guidance=a.guidance))
            r.update(body_count(m, guidance=a.guidance))
        except ImportError:
            r["face_count"] = "opencv not installed"
        if k < len(a.replay) and a.replay[k]:
            rp = torch.load(a.replay[k], weights_only=False)
            r.update(caption_gain(m, rp["latents"][:, 0], rp["captions"], rp["styles"]))
        out[path] = r
        print(path, json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
