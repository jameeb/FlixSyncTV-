"""Train C1-Text + C1-UNet from scratch on C1-AE latents.

  python -m cvision.c1model.train_unet --data SHARD... --ae RUN_DIR/ae_state.pt --out RUN_DIR --minutes 200 [--resume]

Each image is encoded once in three views (centre, mirrored, zoomed). A training example uses one view as the
target; 25% of the time a different view of the same image is given as the reference image, which teaches the
model to carry a subject's look over from a reference. 10% of captions and styles are dropped for guidance.
"""
import argparse
import copy
import json
import os
import time

import numpy as np
import torch

from .autoencoder import C1AutoEncoder
from .data import center, load_shards, res_for
from .diffusion import training_loss
from .styles import STYLES
from .text import TextEncoder, Tokenizer
from .unet import C1UNet


def zoom_center(u8, size=0, frac=0.75):
    store = u8.shape[1]
    size = size or res_for(store)
    s = int(store * frac)
    o = (store - s) // 2
    c = u8[:, o:o + s, o:o + s]
    idx = (np.arange(size) * s / size).astype(int)
    c = c[:, idx][:, :, idx]
    return torch.from_numpy(np.ascontiguousarray(c)).permute(0, 3, 1, 2).float() / 127.5 - 1.0


@torch.no_grad()
def encode_views(ae, imgs, bs=64):
    out = []
    for i in range(0, len(imgs), bs):
        u = imgs[i:i + bs]
        v = [ae.encode(center(u)), ae.encode(center(u, flip=True)), ae.encode(zoom_center(u))]
        out.append(torch.stack(v, 1).half())
        if (i // bs) % 20 == 0:
            print(f"  encoded {i + len(u)}/{len(imgs)}", flush=True)
    return torch.cat(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--ae", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--minutes", type=float, default=200)
    ap.add_argument("--max-steps", type=int, default=10 ** 9)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--ch", default="96,160,224")
    ap.add_argument("--text-dim", type=int, default=256)
    ap.add_argument("--text-layers", type=int, default=4)
    ap.add_argument("--p-ref", type=float, default=0.25)
    ap.add_argument("--p-drop", type=float, default=0.1)
    ap.add_argument("--ema", type=float, default=0.999)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--noise-shift", type=float, default=1.0,
                    help="schedule shift (2 = signal-to-noise / 4, for latents with 4x the numbers)")
    ap.add_argument("--attn-levels", default="1,2", help="UNet levels with self + text attention")
    ap.add_argument("--clean-captions", action="store_true", help="drop file names, codes, dates, repeats")
    ap.add_argument("--max-vocab", type=int, default=8000)
    ap.add_argument("--min-count", type=int, default=2)
    ap.add_argument("--init-unet", default=None,
                    help="unet_state.pt of an earlier run: start the denoiser from its EMA weights (new attention "
                         "blocks start as no-ops); the text encoder starts fresh with the new vocabulary")
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    os.makedirs(a.out, exist_ok=True)
    imgs, metas = load_shards(a.data)
    st_ae = torch.load(a.ae, map_location="cpu", weights_only=False)
    ae = C1AutoEncoder(**st_ae["config"])
    ae.load_state_dict(st_ae["ae"])
    ae.eval()
    lat_path = os.path.join(a.out, "latents.pt")
    if os.path.exists(lat_path):
        lat = torch.load(lat_path, weights_only=True)
    else:
        t = time.time()
        lat = encode_views(ae, imgs)
        torch.save(lat, lat_path)
        print(f"latents {tuple(lat.shape)} in {time.time() - t:.0f}s", flush=True)
    n = len(metas)
    val_idx = np.arange(n)[::50][:256]
    train_idx = np.setdiff1d(np.arange(n), val_idx)
    state_path = os.path.join(a.out, "unet_state.pt")
    resume = a.resume and os.path.exists(state_path)
    if resume:
        st = torch.load(state_path, map_location="cpu", weights_only=False)
        tok = Tokenizer.from_json(st["tokenizer"])
    else:
        tok = Tokenizer.build([metas[i]["caption"] for i in train_idx], max_vocab=a.max_vocab,
                              min_count=a.min_count, clean=a.clean_captions)
    ids_all, mask_all = tok.batch([m["caption"] for m in metas])
    style_all = torch.tensor([STYLES.index(m["style"]) if m["style"] in STYLES else 0 for m in metas])
    text = TextEncoder(tok.size, dim=a.text_dim, layers=a.text_layers, max_len=tok.max_len)
    unet = C1UNet(zc=ae.config["zc"], ch=tuple(int(c) for c in a.ch.split(",")), ctx_dim=a.text_dim,
                  n_styles=len(STYLES), attn_levels=tuple(int(x) for x in a.attn_levels.split(",")),
                  noise_shift=a.noise_shift)
    if a.init_unet and not resume:
        prev = torch.load(a.init_unet, map_location="cpu", weights_only=False)
        missing, unexpected = unet.load_state_dict(prev["ema_unet"], strict=False)
        print(f"denoiser starts from {a.init_unet} (step {prev['step']}); new blocks: {len(missing)} tensors, "
              f"dropped: {len(unexpected)}", flush=True)
    params = list(text.parameters()) + list(unet.parameters())
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.01)
    ema_text, ema_unet = copy.deepcopy(text), copy.deepcopy(unet)
    step, hist = 0, []
    if resume:
        text.load_state_dict(st["text"]); unet.load_state_dict(st["unet"]); opt.load_state_dict(st["opt"])
        ema_text.load_state_dict(st["ema_text"]); ema_unet.load_state_dict(st["ema_unet"])
        step, hist = st["step"], st["hist"]
    rng = np.random.default_rng(a.seed + step)
    print(f"C1-UNet {sum(p.numel() for p in unet.parameters()) / 1e6:.2f}M + C1-Text "
          f"{sum(p.numel() for p in text.parameters()) / 1e6:.2f}M params, vocab {len(tok.vocab)}, "
          f"{len(train_idx)} train images, start step {step}", flush=True)

    def batch(idx, train=True):
        b = len(idx)
        vt = rng.integers(0, 3, b) if train else np.zeros(b, dtype=int)
        z0 = lat[idx, vt].float()
        ids, msk = ids_all[idx].clone(), mask_all[idx].clone()
        sty = style_all[idx].clone()
        use_ref = torch.from_numpy(rng.random(b) < a.p_ref) if train else torch.zeros(b, dtype=torch.bool)
        vr = (vt + rng.integers(1, 3, b)) % 3
        ref = lat[idx, vr].float()
        if train:
            drop = torch.from_numpy(rng.random(b) < a.p_drop)
            msk[drop] = False
            sty[torch.from_numpy(rng.random(b) < a.p_drop)] = 0
        return z0, ids, msk, sty, ref, use_ref

    def loss_on(t_mod, u_mod, idx, train=True):
        z0, ids, msk, sty, ref, use_ref = batch(idx, train)
        tt = t_mod(ids, msk)
        ctx, cm = u_mod.build_context(tt, msk, ref, use_ref)
        return training_loss(lambda z, t: u_mod(z, t, sty, ctx, cm), z0, shift=unet.config["noise_shift"])

    @torch.no_grad()
    def validate():
        g = torch.random.get_rng_state()
        torch.manual_seed(1234)
        losses, bins = [], {}
        for i in range(0, len(val_idx), 64):
            _, per, t = loss_on(ema_text, ema_unet, val_idx[i:i + 64], train=False)
            losses.append(per.mean().item())
            for tv, pv in zip(t.tolist(), per.tolist()):
                k = f"t{min(int(tv * 4), 3)}"
                bins.setdefault(k, []).append(pv)
        torch.random.set_rng_state(g)
        return float(np.mean(losses)), {k: float(np.mean(v)) for k, v in sorted(bins.items())}

    def save():
        torch.save({"text": text.state_dict(), "unet": unet.state_dict(), "opt": opt.state_dict(),
                    "ema_text": ema_text.state_dict(), "ema_unet": ema_unet.state_dict(), "step": step,
                    "hist": hist, "tokenizer": tok.to_json(), "text_config": text.config,
                    "unet_config": unet.config, "args": vars(a)}, state_path)

    t0 = time.time()
    start_step = step
    t_end = t0 + a.minutes * 60
    last_save = time.time()
    while time.time() < t_end and step < a.max_steps:
        loss, _, _ = loss_on(text, unet, rng.choice(train_idx, a.batch))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        lr = a.lr * min(1.0, (step + 1) / 1000)
        for gp in opt.param_groups:
            gp["lr"] = lr
        opt.step()
        with torch.no_grad():
            d = min(a.ema, (1 + step) / (10 + step))
            for e, p in zip(list(ema_text.parameters()) + list(ema_unet.parameters()), params):
                e.mul_(d).add_(p.detach(), alpha=1 - d)
        step += 1
        if step % 100 == 0:
            print(f"step {step} loss {loss.item():.4f} {(time.time() - t0) / 60:.1f} min "
                  f"({(time.time() - t0) / max(1, step - start_step):.2f}s/step)", flush=True)
        if step % 2000 == 0:
            vl, vb = validate()
            hist.append({"step": step, "val_loss": vl, "val_loss_by_t": vb, "minutes": (time.time() - t0) / 60})
            print(f"  val loss {vl:.4f} {vb}", flush=True)
        if time.time() - last_save > 900:
            save(); last_save = time.time()
    vl, vb = validate()
    hist.append({"step": step, "val_loss": vl, "val_loss_by_t": vb, "final": True})
    save()
    json.dump({"steps": step, "val_loss": vl, "val_loss_by_t": vb, "history": hist,
               "unet_params_m": sum(p.numel() for p in unet.parameters()) / 1e6,
               "text_params_m": sum(p.numel() for p in text.parameters()) / 1e6, "vocab": len(tok.vocab),
               "minutes_this_run": (time.time() - t0) / 60, "args": vars(a)},
              open(os.path.join(a.out, "unet_metrics.json"), "w"), indent=2)
    print(f"done: {step} steps, val loss {vl:.4f}", flush=True)


if __name__ == "__main__":
    main()
