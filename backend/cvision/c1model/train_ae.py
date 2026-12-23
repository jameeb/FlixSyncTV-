"""Train C1-AE from scratch.

  python -m cvision.c1model.train_ae --data SHARD [SHARD...] --out RUN_DIR --minutes 60 [--resume]
Writes RUN_DIR/ae_state.pt (resumable) and RUN_DIR/ae_metrics.json.
"""
import argparse
import json
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

from .autoencoder import C1AutoEncoder, PatchDiscriminator, psnr, ssim
from .data import center, load_shards, res_for, views


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--max-steps", type=int, default=10 ** 9)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--kl", type=float, default=1e-6)
    ap.add_argument("--gan-start", type=int, default=-1, help="step to switch on the patch discriminator (-1 = off)")
    ap.add_argument("--ch", default="32,64,128,256")
    ap.add_argument("--zc", type=int, default=4, help="latent channels")
    ap.add_argument("--gan-after-min", type=float, default=-1, help="switch on the discriminator after this many minutes")
    ap.add_argument("--gan-weight", type=float, default=0.05)
    ap.add_argument("--crop", type=int, default=64, help="training crop size (the autoencoder is fully convolutional)")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.out, exist_ok=True)
    imgs, metas = load_shards(a.data)
    n = len(imgs)
    val_idx = np.arange(n)[::50][:256]                # fixed held-out set (every 50th image)
    train_idx = np.setdiff1d(np.arange(n), val_idx)
    ae = C1AutoEncoder(ch=tuple(int(c) for c in a.ch.split(",")), zc=a.zc)
    if a.resume and os.path.exists(os.path.join(a.out, "ae_state.pt")):
        ae = C1AutoEncoder(**torch.load(os.path.join(a.out, "ae_state.pt"), map_location="cpu",
                                        weights_only=False)["config"])
    disc = PatchDiscriminator()
    opt = torch.optim.AdamW(ae.parameters(), lr=a.lr, betas=(0.5, 0.9), weight_decay=0.0)
    dopt = torch.optim.AdamW(disc.parameters(), lr=a.lr, betas=(0.5, 0.9))
    step, hist = 0, []
    path = os.path.join(a.out, "ae_state.pt")
    if a.resume and os.path.exists(path):
        st = torch.load(path, map_location="cpu", weights_only=False)
        ae.load_state_dict(st["ae"]); opt.load_state_dict(st["opt"])
        disc.load_state_dict(st["disc"]); dopt.load_state_dict(st["dopt"])
        step, hist = st["step"], st["hist"]
        rng = np.random.default_rng(a.seed + step)
    print(f"images {imgs.shape[1]}px store, model {res_for(imgs.shape[1])}px, latent {ae.config}", flush=True)
    print(f"C1-AE params {sum(p.numel() for p in ae.parameters()) / 1e6:.2f}M, {len(train_idx)} train / "
          f"{len(val_idx)} val images, start step {step}", flush=True)
    t_end = time.time() + a.minutes * 60
    t0 = time.time()

    def evaluate():
        ae.eval()
        ps, ss = [], []
        with torch.no_grad():
            for i in range(0, len(val_idx), 32):
                x = center(imgs[val_idx[i:i + 32]])
                y = ae.decode(ae.encode(x))
                ps.append(psnr(y, x)); ss.append(float(ssim(y, x)))
        ae.train()
        return float(np.mean(ps)), float(np.mean(ss))

    while time.time() < t_end and step < a.max_steps:
        x = views(imgs[rng.choice(train_idx, a.batch)], rng, size=a.crop)
        rec, mean, logvar = ae(x)
        l1 = F.l1_loss(rec, x)
        s = 1 - ssim(rec, x)
        kl = 0.5 * torch.mean(mean ** 2 + logvar.exp() - 1 - logvar)
        loss = l1 + 0.2 * s + a.kl * kl
        gan_on = (a.gan_start >= 0 and step >= a.gan_start) or (
            a.gan_after_min >= 0 and time.time() - t0 >= a.gan_after_min * 60)
        if gan_on:
            g = -disc(rec).mean()
            loss = loss + a.gan_weight * g
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(ae.parameters(), 1.0)
        opt.step()
        if gan_on:
            d = F.relu(1 - disc(x)).mean() + F.relu(1 + disc(rec.detach())).mean()
            dopt.zero_grad(set_to_none=True); d.backward(); dopt.step()
        step += 1
        if step % 200 == 0:
            print(f"step {step} l1 {l1.item():.4f} ssim {1 - s.item():.3f} kl {kl.item():.1f} "
                  f"{(time.time() - t0) / 60:.1f} min", flush=True)
        if step % 2000 == 0:
            p, q = evaluate()
            hist.append({"step": step, "val_psnr": p, "val_ssim": q})
            print(f"  val PSNR {p:.2f} dB SSIM {q:.3f}", flush=True)
            torch.save({"ae": ae.state_dict(), "opt": opt.state_dict(), "disc": disc.state_dict(),
                        "dopt": dopt.state_dict(), "step": step, "hist": hist, "config": ae.config}, path)
    # latent scale: unit variance over a sample of training images
    ae.eval()
    with torch.no_grad():
        zs = torch.cat([ae.encode_dist(center(imgs[train_idx[i:i + 64]]))[0]
                        for i in range(0, min(len(train_idx), 2048), 64)])
        ae.shift.fill_(float(zs.mean()))
        ae.scale.fill_(float(1.0 / zs.std()))
    p, q = evaluate()
    hist.append({"step": step, "val_psnr": p, "val_ssim": q, "final": True})
    torch.save({"ae": ae.state_dict(), "opt": opt.state_dict(), "disc": disc.state_dict(), "dopt": dopt.state_dict(),
                "step": step, "hist": hist, "config": ae.config}, path)
    json.dump({"steps": step, "val_psnr_db": p, "val_ssim": q, "latent_shift": float(ae.shift),
               "latent_scale": float(ae.scale), "params_m": sum(p_.numel() for p_ in ae.parameters()) / 1e6,
               "config": ae.config, "minutes": (time.time() - t0) / 60, "history": hist, "val_images": len(val_idx)},
              open(os.path.join(a.out, "ae_metrics.json"), "w"), indent=2)
    print(f"done: {step} steps, val PSNR {p:.2f} dB, SSIM {q:.3f}", flush=True)


if __name__ == "__main__":
    main()
