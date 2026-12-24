"""C1-Critic: CreatorOne's own realism critic, trained from scratch (no outside weights).

It learns the difference between real pictures and pictures C1 generated, and says WHERE a picture looks
generated: it outputs an 8x8 map of patch scores, so a smeared hand or a melted wall shows up as a hot region the
fixer can repaint.

Fair comparison: real pictures are passed through the same C1 autoencoder (encode + decode) as generated ones, so
the critic can't win by spotting autoencoder softness; it has to learn what the denoiser gets wrong (structure,
layout, objects that fall apart). Softness is measured separately by the texture analyzers.

  python -m cvision.selfeval.critic make-data --model DIR --replay replay.pt --owner SHARD... --out WORK --n-fake 1500
  python -m cvision.selfeval.critic train --data WORK --out CRITIC.pt --minutes 20
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time
from typing import Dict, List, Optional

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

from ..c1model.model import C1Model, to_tensor


class C1Critic(nn.Module):
    def __init__(self, ch=(32, 64, 128, 192), res=128):
        super().__init__()
        self.config = {"ch": list(ch), "res": res}
        layers, c = [], 3
        for co in ch:
            layers += [nn.Conv2d(c, co, 3, stride=2, padding=1), nn.GroupNorm(8, co), nn.SiLU(),
                       nn.Conv2d(co, co, 3, padding=1), nn.GroupNorm(8, co), nn.SiLU()]
            c = co
        self.body = nn.Sequential(*layers)          # 128 -> 8x8
        self.patch = nn.Conv2d(c, 1, 1)
        self.embed = nn.Linear(c, 128)

    def forward(self, x):
        h = self.body(x)
        return self.patch(h)[:, 0], F.normalize(self.embed(h.mean((2, 3))), dim=1)

    @torch.no_grad()
    def judge(self, imgs: List[Image.Image]) -> Dict:
        x = torch.stack([to_tensor(i, self.config["res"]) for i in imgs])
        logits, emb = self(x)
        p = torch.sigmoid(logits)
        return {"realism": p.mean((1, 2)).numpy(), "map": p.numpy(), "embedding": emb.numpy()}

    def save(self, path, extra: Optional[Dict] = None):
        torch.save({"config": self.config, "state": self.state_dict(), "extra": extra or {}}, path)

    @classmethod
    def load(cls, path) -> "C1Critic":
        d = torch.load(path, map_location="cpu", weights_only=False)
        c = cls(**d["config"])
        c.load_state_dict(d["state"])
        c.extra = d.get("extra", {})
        return c.eval()


def roundtrip(model: C1Model, imgs: List[Image.Image]) -> List[Image.Image]:
    """Pass pictures through C1-AE so real and generated are judged at the same softness."""
    from ..c1model.model import to_image
    with torch.no_grad():
        x = torch.stack([to_tensor(i, model.res) for i in imgs])
        return [to_image(y) for y in model.ae.decode(model.ae.encode(x))]


def _u8(imgs):
    return np.stack([np.asarray(i.convert("RGB")) for i in imgs])


def make_data(a):
    torch.set_num_threads(a.threads)
    model = C1Model.load(a.model, "cpu")
    os.makedirs(a.out, exist_ok=True)
    rp = torch.load(a.replay, weights_only=False)
    from ..c1model.model import to_image
    # real: replay latents (base data) decoded, plus owner crops round-tripped
    idx = list(range(len(rp["latents"])))
    random.Random(0).shuffle(idx)
    idx = idx[:a.n_real]
    real, real_meta = [], []
    with torch.no_grad():
        for b in range(0, len(idx), 64):
            ii = idx[b:b + 64]
            z = rp["latents"][ii, 0].float()
            real += [to_image(x) for x in model.ae.decode(z)]
            real_meta += [{"src": "replay", "i": i, "caption": rp["captions"][i], "style": rp["styles"][i]} for i in ii]
    from ..c1model.data import load_shards
    if a.owner:
        imgs, metas = load_shards(a.owner)
        res = model.res
        for b in range(0, len(imgs), 64):
            batch = [Image.fromarray(np.asarray(x)).resize((res, res), Image.BICUBIC) for x in imgs[b:b + 64]]
            real += roundtrip(model, batch)
            real_meta += [{"src": "owner", "caption": m["caption"], "style": m["style"],
                           "file": m.get("provenance", {}).get("file")} for m in metas[b:b + 64]]
    np.save(os.path.join(a.out, "real.npy"), _u8(real))
    json.dump(real_meta, open(os.path.join(a.out, "real_meta.json"), "w"))
    print(f"real: {len(real)}", flush=True)
    # fake: C1 generations from training-style captions with varied settings
    rng = random.Random(1)
    caps = [(m["caption"], m["style"]) for m in real_meta]
    fake, fake_meta = [], []
    t0 = time.time()
    while len(fake) < a.n_fake:
        cap, sty = rng.choice(caps)
        g = rng.choice([2.5, 3.5, 4.0, 5.0, 6.5])
        steps = rng.choice([15, 20, 25, 30])
        seed = rng.randrange(1 << 30)
        ims = model.generate(cap, n=4, steps=steps, guidance=g, seed=seed, style=sty)
        fake += ims
        fake_meta += [{"caption": cap, "style": sty, "guidance": g, "steps": steps, "seed": seed, "k": k}
                      for k in range(len(ims))]
        if len(fake) % 200 < 4:
            print(f"fake {len(fake)} ({time.time() - t0:.0f}s)", flush=True)
    np.save(os.path.join(a.out, "fake.npy"), _u8(fake[:a.n_fake]))
    json.dump(fake_meta[:a.n_fake], open(os.path.join(a.out, "fake_meta.json"), "w"))
    print(f"fake: {a.n_fake} in {time.time() - t0:.0f}s", flush=True)


def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    allv = np.concatenate([pos, neg])
    ranks = allv.argsort().argsort() + 1
    rp = ranks[:len(pos)].sum()
    return float((rp - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def augment(x: torch.Tensor) -> torch.Tensor:
    if random.random() < 0.5:
        x = x.flip(3)
    # small brightness/contrast jitter so the critic can't key on exposure alone
    b = (torch.rand(x.shape[0], 1, 1, 1) - 0.5) * 0.2
    c = 1 + (torch.rand(x.shape[0], 1, 1, 1) - 0.5) * 0.2
    return ((x - x.mean((1, 2, 3), keepdim=True)) * c + x.mean((1, 2, 3), keepdim=True) + b).clamp(-1, 1)


def train(a):
    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    random.seed(0)
    real = np.load(os.path.join(a.data, "real.npy"))
    fake = np.load(os.path.join(a.data, "fake.npy"))
    rng = np.random.default_rng(0)
    ri, fi = rng.permutation(len(real)), rng.permutation(len(fake))
    nv_r, nv_f = len(real) // 6, len(fake) // 6
    vr, tr = ri[:nv_r], ri[nv_r:]
    vf, tf = fi[:nv_f], fi[nv_f:]
    to = lambda u8: torch.from_numpy(u8).permute(0, 3, 1, 2).float() / 127.5 - 1  # noqa: E731
    net = C1Critic(res=real.shape[1])
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    t0, step, best, log = time.time(), 0, -1.0, []
    while time.time() - t0 < a.minutes * 60:
        net.train()
        b = a.batch // 2
        xr = augment(to(real[rng.choice(tr, b)]))
        xf = augment(to(fake[rng.choice(tf, b)]))
        logits, _ = net(torch.cat([xr, xf]))
        y = torch.cat([torch.ones(b), torch.zeros(b)])[:, None, None].expand_as(logits)
        loss = F.binary_cross_entropy_with_logits(logits, y)
        opt.zero_grad()
        loss.backward()
        opt.step()
        step += 1
        if step % a.val_every == 0:
            net.eval()
            with torch.no_grad():
                pr = torch.cat([torch.sigmoid(net(to(real[vr[i:i + 128]]))[0]).mean((1, 2)) for i in range(0, len(vr), 128)])
                pf = torch.cat([torch.sigmoid(net(to(fake[vf[i:i + 128]]))[0]).mean((1, 2)) for i in range(0, len(vf), 128)])
            v = auc(pr.numpy(), pf.numpy())
            acc = float(((pr > 0.5).float().mean() + (pf <= 0.5).float().mean()) / 2)
            log.append({"step": step, "loss": float(loss), "val_auc": v, "val_acc": acc,
                        "min": round((time.time() - t0) / 60, 1)})
            print(json.dumps(log[-1]), flush=True)
            if v > best:
                best = v
                net.save(a.out, {"val_auc": v, "val_acc": acc, "step": step, "n_real": len(real),
                                 "n_fake": len(fake), "held_out": {"real": int(nv_r), "fake": int(nv_f)},
                                 "trained_from_scratch": True, "data": a.data})
    if best < 0:        # too short to reach a check: save what there is, marked as unvalidated
        net.save(a.out, {"val_auc": None, "step": step, "note": "no held-out check ran", "trained_from_scratch": True})
    json.dump(log, open(a.out + ".log.json", "w"), indent=1)
    print(f"best held-out AUC {best:.3f}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("make-data")
    d.add_argument("--model", required=True)
    d.add_argument("--replay", required=True)
    d.add_argument("--owner", nargs="*", default=[])
    d.add_argument("--out", required=True)
    d.add_argument("--n-real", type=int, default=2400)
    d.add_argument("--n-fake", type=int, default=1500)
    d.add_argument("--threads", type=int, default=4)
    t = sub.add_parser("train")
    t.add_argument("--data", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--minutes", type=float, default=20)
    t.add_argument("--batch", type=int, default=64)
    t.add_argument("--lr", type=float, default=3e-4)
    t.add_argument("--val-every", type=int, default=100)
    t.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    make_data(a) if a.cmd == "make-data" else train(a)


if __name__ == "__main__":
    main()
