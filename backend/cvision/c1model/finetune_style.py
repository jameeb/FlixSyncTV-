"""Teach a C1 version a new style from a small owner-supplied image set, without forgetting the base.

  python -m cvision.c1model.finetune_style --base MODELS_DIR/c1-v0.1 --replay replay.pt \
      --data SHARD... --version c1-v0.2-anime --out MODELS_DIR --minutes 120

How it copes with few images:
  * every crop is turned into many augmented views (zoom crop 55-100%, flip, small rotation, brightness /
    contrast / saturation / warmth shifts), each encoded once with the base C1-AE;
  * every batch mixes owner views with the base model's own training latents (replay), so the base keeps working;
  * low learning rate from the base EMA weights, and a fresh EMA;
  * whole source images (all crops of a file) are held out, never trained on, to measure style learning on
    unseen pictures and to calibrate the copying check.

Copying check (measured, own metric): for generated samples, the distance in C1-AE latent space to the nearest
training view is compared with how close held-out real images get to the training views. A sample closer to a
training image than 95% of held-out images are is counted as a near-copy.
"""
import argparse
import copy
import datetime
import hashlib
import json
import math
import os
import time

import numpy as np
import torch
from PIL import Image, ImageEnhance

from .autoencoder import C1AutoEncoder
from .data import load_shards, manifest, res_for
from .diffusion import ddim_sample, training_loss
from .styles import STYLES
from .text import TextEncoder, Tokenizer
from .unet import C1UNet


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def augment(u8: np.ndarray, rng: np.random.Generator, size: int = 128) -> np.ndarray:
    img = Image.fromarray(u8)
    store = u8.shape[0]
    if rng.random() < 0.5:
        img = img.rotate(float(rng.uniform(-6, 6)), resample=Image.BICUBIC, expand=False)
        # rotation leaves corners: crop inward a little
        m = int(store * 0.08)
        img = img.crop((m, m, store - m, store - m))
    w = img.width
    s = int(w * rng.uniform(0.55, 1.0))
    x, y = rng.integers(0, w - s + 1, 2)
    img = img.crop((int(x), int(y), int(x) + s, int(y) + s)).resize((size, size), Image.BICUBIC)
    if rng.random() < 0.5:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img = ImageEnhance.Brightness(img).enhance(float(rng.uniform(0.85, 1.15)))
    img = ImageEnhance.Contrast(img).enhance(float(rng.uniform(0.85, 1.2)))
    img = ImageEnhance.Color(img).enhance(float(rng.uniform(0.8, 1.25)))
    a = np.asarray(img).astype(np.float32)
    warm = float(rng.uniform(-10, 10))
    a[..., 0] += warm
    a[..., 2] -= warm
    return np.clip(a, 0, 255).astype(np.uint8)


def to_t(u8: np.ndarray) -> torch.Tensor:
    return torch.from_numpy(np.ascontiguousarray(u8)).permute(0, 3, 1, 2).float() / 127.5 - 1.0


def center_crop(u8: np.ndarray, size: int) -> np.ndarray:
    o = (u8.shape[1] - size) // 2
    return u8[:, o:o + size, o:o + size]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="base model version folder")
    ap.add_argument("--replay", required=True, help="replay.pt from make_replay (base training latents)")
    ap.add_argument("--data", nargs="+", required=True, help="owner-supplied shard folders")
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", required=True, help="models dir (registry.json is updated)")
    ap.add_argument("--work", default=None)
    ap.add_argument("--minutes", type=float, default=120)
    ap.add_argument("--views", type=int, default=10, help="augmented versions per crop (10 = the 10x set)")
    ap.add_argument("--holdout-files", type=int, default=4, help="source images held out per shard")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--p-owner", type=float, default=0.5, help="share of each batch from the owner set")
    ap.add_argument("--lr", type=float, default=4e-5)
    ap.add_argument("--ema", type=float, default=0.998)
    ap.add_argument("--p-drop", type=float, default=0.1)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--val-every", type=int, default=1000)
    ap.add_argument("--holdout-frac", type=float, default=0.0,
                    help="hold out this share of source pictures, picked by name (stable across stages)")
    ap.add_argument("--per-part", action="store_true", help="also report held-out loss per data shard (body part)")
    ap.add_argument("--select", choices=["best", "last"], default="best",
                    help="best = keep the step where the owner styles' held-out loss (each style weighted equally) "
                         "was lowest, as long as base-data loss did not get worse; stops small sets over-fitting")
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    work = a.work or os.path.join(a.out, f"_work_{a.version}")
    os.makedirs(work, exist_ok=True)

    cfg = json.load(open(os.path.join(a.base, "config.json")))
    base_card = json.load(open(os.path.join(a.base, "model_card.json")))
    tok = Tokenizer.load(os.path.join(a.base, "tokenizer.json"))
    ae = C1AutoEncoder(**cfg["autoencoder"])
    ae.load_state_dict(torch.load(os.path.join(a.base, "autoencoder.pt"), map_location="cpu", weights_only=True))
    ae.eval()
    sd = torch.load(os.path.join(a.base, "denoiser.pt"), map_location="cpu", weights_only=True)
    text, unet = TextEncoder(**cfg["text"]), C1UNet(**cfg["unet"])
    text.load_state_dict(sd["text"])
    unet.load_state_dict(sd["unet"])
    styles = list(cfg["styles"])
    res = int(cfg.get("resolution", 128))
    lat_shape = tuple(cfg.get("latent", [4, res // 8, res // 8]))
    shift = float(cfg["unet"].get("noise_shift", 1.0))

    imgs, metas = load_shards(a.data)
    shard_of = []
    for d in a.data:   # which shard (body-part stage, owner set) each image came from, for per-part scores
        nm = os.path.basename(os.path.normpath(d))
        if nm.startswith("shard"):
            nm = os.path.basename(os.path.dirname(os.path.normpath(d)))
        shard_of += [nm] * sum(1 for _ in open(os.path.join(d, "meta.jsonl")))
    if res_for(imgs.shape[1]) != res:
        raise SystemExit(f"owner shards are {imgs.shape[1]}px (for a {res_for(imgs.shape[1])}px model) but the base "
                         f"model is {res}px: rebuild them with C1_STORE={res + res // 16}")

    # ---- new style labels (e.g. kaiju): grow the style table, new rows start from a related style ------------------
    from .styles import FALLBACK
    new_styles = sorted({m["style"] for m in metas} - set(styles))
    if new_styles:
        emb = unet.style
        w = emb.weight.data
        rows = [w[styles.index(FALLBACK.get(ns, "any"))
                  if FALLBACK.get(ns, "any") in styles else 0].clone() for ns in new_styles]
        grown = torch.nn.Embedding(w.shape[0] + len(rows), w.shape[1])
        grown.weight.data[:w.shape[0]] = w
        grown.weight.data[w.shape[0]:] = torch.stack(rows)
        unet.style = grown
        styles += new_styles
        cfg["styles"] = styles
        cfg["unet"]["n_styles"] = len(styles)
        unet.config["n_styles"] = len(styles)
        print(f"added style labels {new_styles} (start from {[FALLBACK.get(n, 'any') for n in new_styles]})", flush=True)

    # the untouched base for before/after numbers (new style rows = the related old style, so "before" is fair)
    base_text, base_unet = copy.deepcopy(text).eval(), copy.deepcopy(unet).eval()

    # ---- owner set: hold out whole source files, augment the rest --------------------------------------------
    files = {}
    for i, m in enumerate(metas):
        key = (m.get("provenance", {}).get("supplied_by", ""), m.get("provenance", {}).get("file", m["id"]))
        files.setdefault(key, []).append(i)
    by_shard = {}
    for k in files:
        by_shard.setdefault(k[0], []).append(k)
    held_keys = []
    for sk, ks in by_shard.items():
        ks = sorted(ks)
        pick = rng.choice(len(ks), min(a.holdout_files, max(0, len(ks) - 1)), replace=False)
        held_keys += [ks[j] for j in pick]
    if a.holdout_frac > 0:   # same held-out pictures in every stage of a staged run (chosen by name, not at random)
        import zlib
        held_keys = [k for k in files if zlib.crc32(str(k[1]).encode()) % 1000 < a.holdout_frac * 1000]
    held_idx = sorted(i for k in held_keys for i in files[k])
    train_idx = sorted(set(range(len(metas))) - set(held_idx))
    print(f"owner set: {len(metas)} crops from {len(files)} source images; training on {len(train_idx)} crops, "
          f"holding out {len(held_idx)} crops ({len(held_keys)} whole images)", flush=True)

    lat_path = os.path.join(work, "owner_latents.pt")
    if os.path.exists(lat_path):
        ow = torch.load(lat_path, weights_only=False)
    else:
        t = time.time()
        aug_lat, aug_src = [], []
        with torch.no_grad():
            for i in train_idx:
                vs = np.stack([augment(imgs[i], rng, res) for _ in range(a.views)])
                aug_lat.append(ae.encode(to_t(vs)).half())
                aug_src += [i] * a.views
            def enc(idx):   # in small batches: a whole set at 256 px in one go runs out of memory
                return torch.cat([ae.encode(to_t(center_crop(imgs[idx[i:i + 32]], res))).half()
                                  for i in range(0, len(idx), 32)])
            held_lat = enc(held_idx) if held_idx else None
            train_center = enc(train_idx)
        ow = {"lat": torch.cat(aug_lat), "src": torch.tensor(aug_src), "held": held_lat, "train_center": train_center}
        torch.save(ow, lat_path)
        print(f"encoded {len(ow['lat'])} augmented owner views in {time.time() - t:.0f}s", flush=True)

    rp = torch.load(a.replay, weights_only=False)
    rp_lat = rp["latents"]
    rp_ids, rp_msk = tok.batch(rp["captions"])
    rp_sty = torch.tensor([styles.index(s) if s in styles else 0 for s in rp["styles"]])
    ow_ids, ow_msk = tok.batch([metas[i]["caption"] for i in range(len(metas))])
    ow_sty = torch.tensor([styles.index(metas[i]["style"]) if metas[i]["style"] in styles else 0
                           for i in range(len(metas))])
    print(f"replay: {len(rp_lat)} base images ({rp['manifest'].get('by_licence')})", flush=True)

    def owner_batch(n):
        j = torch.from_numpy(rng.integers(0, len(ow["lat"]), n))
        src = ow["src"][j]
        return ow["lat"][j].float(), ow_ids[src].clone(), ow_msk[src].clone(), ow_sty[src].clone()

    def replay_batch(n):
        j = torch.from_numpy(rng.integers(0, len(rp_lat), n))
        v = torch.from_numpy(rng.integers(0, rp_lat.shape[1], n))
        return rp_lat[j, v].float(), rp_ids[j].clone(), rp_msk[j].clone(), rp_sty[j].clone()

    def loss_on(t_mod, u_mod, z0, ids, msk, sty, train=True):
        if train:
            msk[torch.from_numpy(rng.random(len(z0)) < a.p_drop)] = False
            sty[torch.from_numpy(rng.random(len(z0)) < a.p_drop)] = 0
        tt = t_mod(ids, msk)
        ctx, cm = u_mod.build_context(tt, msk)
        return training_loss(lambda z, t: u_mod(z, t, sty, ctx, cm), z0, shift=shift)

    held_ids, held_msk = ow_ids[held_idx], ow_msk[held_idx]
    held_sty = ow_sty[held_idx]
    rp_val = torch.from_numpy(np.random.default_rng(99).choice(len(rp_lat), min(256, len(rp_lat)), replace=False))

    @torch.no_grad()
    def val(t_mod, u_mod):
        g = torch.random.get_rng_state()
        out = {}
        torch.manual_seed(4321)
        if held_idx:
            per = [loss_on(t_mod, u_mod, ow["held"].float(), held_ids.clone(), held_msk.clone(), held_sty.clone(),
                           train=False)[1].mean().item() for _ in range(8)]
            out["heldout_owner_loss"] = float(np.mean(per))
            # the same, per style label, so each category (anime, kaiju, cinematic, handwriting) is measured apart
            for sty_name in sorted({metas[i]["style"] for i in held_idx}):
                sel = torch.tensor([metas[i]["style"] == sty_name for i in held_idx])
                torch.manual_seed(4321)
                ps = [loss_on(t_mod, u_mod, ow["held"][sel].float(), held_ids[sel].clone(), held_msk[sel].clone(),
                              held_sty[sel].clone(), train=False)[1].mean().item() for _ in range(8)]
                out[f"heldout_loss_{sty_name}"] = float(np.mean(ps))
            parts = sorted({shard_of[i] for i in held_idx})
            if len(parts) > 1 and a.per_part:
                for part in parts:
                    sel = torch.tensor([shard_of[i] == part for i in held_idx])
                    if int(sel.sum()) < 3:
                        continue
                    torch.manual_seed(4321)
                    ps = [loss_on(t_mod, u_mod, ow["held"][sel].float(), held_ids[sel].clone(), held_msk[sel].clone(),
                                  held_sty[sel].clone(), train=False)[1].mean().item() for _ in range(8)]
                    out[f"part_loss_{part}"] = float(np.mean(ps))
        torch.manual_seed(4321)
        per = [loss_on(t_mod, u_mod, rp_lat[rp_val, 0].float(), rp_ids[rp_val].clone(), rp_msk[rp_val].clone(),
                       rp_sty[rp_val].clone(), train=False)[1].mean().item() for _ in range(4)]
        out["base_data_loss"] = float(np.mean(per))
        torch.random.set_rng_state(g)
        return out

    before = val(base_text, base_unet)
    print(f"base model before fine-tune: {before}", flush=True)

    params = list(text.parameters()) + list(unet.parameters())
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.01)
    ema_text, ema_unet = copy.deepcopy(text), copy.deepcopy(unet)
    n_own = max(1, int(round(a.batch * a.p_owner)))
    best = None

    def score(v):
        """Mean held-out loss over the owner style labels; None if base-data loss got worse than before (+0.005)."""
        ks = [k for k in v if k.startswith("part_loss_")] or [k for k in v if k.startswith("heldout_loss_")]
        if not ks or v["base_data_loss"] > before["base_data_loss"] + 0.005:
            return None
        return float(np.mean([v[k] for k in ks]))
    t0, step, hist = time.time(), 0, []
    t_end = t0 + a.minutes * 60
    while time.time() < t_end:
        zo, io, mo, so = owner_batch(n_own)
        zr, ir, mr, sr = replay_batch(a.batch - n_own)
        loss, _, _ = loss_on(text, unet, torch.cat([zo, zr]), torch.cat([io, ir]), torch.cat([mo, mr]),
                             torch.cat([so, sr]))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        for gp in opt.param_groups:
            gp["lr"] = a.lr * min(1.0, (step + 1) / 200)
        opt.step()
        with torch.no_grad():
            d = min(a.ema, (1 + step) / (10 + step))
            for e, p in zip(list(ema_text.parameters()) + list(ema_unet.parameters()), params):
                e.mul_(d).add_(p.detach(), alpha=1 - d)
        step += 1
        if step % 100 == 0:
            print(f"step {step} loss {loss.item():.4f} {(time.time() - t0) / 60:.1f} min", flush=True)
        if step % a.val_every == 0:
            v = val(ema_text, ema_unet)
            hist.append({"step": step, **v})
            print(f"  val {v}", flush=True)
            sc = score(v)
            if sc is not None and (best is None or sc < best[0]):
                best = (sc, step, copy.deepcopy(ema_text.state_dict()), copy.deepcopy(ema_unet.state_dict()), v)
    after = val(ema_text, ema_unet)
    hist.append({"step": step, **after, "final": True})
    chosen = {"select": a.select, "step": step}
    sc = score(after)
    if a.select == "best" and best is not None and (sc is None or best[0] < sc):
        ema_text.load_state_dict(best[2]); ema_unet.load_state_dict(best[3])
        after = best[4]
        chosen = {"select": "best", "step": best[1], "score": best[0], "last_step": step, "last_score": sc}
    elif sc is not None:
        chosen["score"] = sc
    print(f"exporting step {chosen['step']} ({chosen})", flush=True)
    print(f"after fine-tune ({step} steps): {after}", flush=True)

    # ---- copying check ------------------------------------------------------------------------------------------
    @torch.no_grad()
    def sample(t_mod, u_mod, prompts, style, seed):
        ids, msk = tok.batch(prompts)
        tt = t_mod(ids, msk)
        ctx, cm = u_mod.build_context(tt, msk)
        uctx, um = u_mod.build_context(torch.zeros_like(tt), torch.zeros_like(msk))
        sty = torch.full((len(prompts),), styles.index(style), dtype=torch.long)
        any_t = torch.full((len(prompts),), styles.index("any"), dtype=torch.long)
        return ddim_sample(lambda z, t: u_mod(z, t, sty, ctx, cm), (len(prompts),) + lat_shape, steps=25, shift=shift,
                           guidance=4.0, uncond_fn=lambda z, t: u_mod(z, t, any_t, uctx, um),
                           generator=torch.Generator().manual_seed(seed))

    def nn_dist(q, ref):
        q, ref = q.flatten(1).float(), ref.flatten(1).float()
        return torch.cdist(q, ref).min(1).values

    train_c = ow["train_center"].float()
    train_views = torch.cat([train_c, ow["lat"][:: max(1, a.views // 4)].float()])
    prompts = [metas[train_idx[k % len(train_idx)]]["caption"] for k in range(a.samples)]
    copy_report = {}
    try:
        gen_after = sample(ema_text, ema_unet, prompts, "anime", 7)
        gen_before = sample(base_text, base_unet, prompts, "anime", 7)
        d_after = nn_dist(gen_after, train_views)
        d_before = nn_dist(gen_before, train_views)
        if held_idx:
            d_held = nn_dist(ow["held"].float(), train_views)
            thr = float(torch.quantile(d_held, 0.05)) if len(d_held) > 1 else float(d_held.min())
            copy_report = {
                "threshold_latent_dist": thr,
                "heldout_real_to_train_median": float(d_held.median()),
                "after_median_dist_to_train": float(d_after.median()),
                "before_median_dist_to_train": float(d_before.median()),
                "after_near_copies": int((d_after < thr).sum()), "before_near_copies": int((d_before < thr).sum()),
                "samples": len(prompts)}
        with torch.no_grad():
            for tag, z in (("after", gen_after), ("before", gen_before)):
                x = ((torch.cat([ae.decode(z[i:i + 8]) for i in range(0, len(z), 8)]).clamp(-1, 1) + 1) * 127.5).byte().permute(0, 2, 3, 1).numpy()
                cols = 8
                rows = math.ceil(len(x) / cols)
                sheet = Image.new("RGB", (cols * res, rows * res))
                for k, im in enumerate(x):
                    sheet.paste(Image.fromarray(im), ((k % cols) * res, (k // cols) * res))
                sheet.save(os.path.join(work, f"samples_{tag}.jpg"), quality=90)
    except Exception as e:  # the check must not lose the trained weights
        copy_report = {"error": repr(e)}
    print(f"copying check: {copy_report}", flush=True)

    # ---- export ---------------------------------------------------------------------------------------------------
    vdir = os.path.join(a.out, a.version)
    os.makedirs(vdir, exist_ok=True)
    torch.save(ae.state_dict(), os.path.join(vdir, "autoencoder.pt"))
    torch.save({"unet": ema_unet.state_dict(), "text": ema_text.state_dict()}, os.path.join(vdir, "denoiser.pt"))
    json.dump(tok.to_json(), open(os.path.join(vdir, "tokenizer.json"), "w"))
    json.dump(cfg, open(os.path.join(vdir, "config.json"), "w"), indent=2)
    man = manifest(metas)
    card = copy.deepcopy(base_card)
    card.update({
        "version": a.version, "parent": base_card.get("version"),
        "created": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "trained_from_scratch": True,
        "fine_tune": {"method": "style fine-tune from parent EMA weights with augmentation and base-data replay",
                      "owner_data": {**man, "shards": [os.path.basename(os.path.normpath(d)) for d in a.data]},
                      "heldout_source_images": [k[1] for k in held_keys],
                      "steps": step, "minutes": (time.time() - t0) / 60, "args": vars(a),
                      "before": before, "after": after, "chosen": chosen, "history": hist,
                      "copying_check": copy_report},
    })
    st = dict(card.get("styles_trained", {}))
    for s, c in man["by_style"].items():
        st[s] = st.get(s, 0) + c
    card["styles_trained"] = st
    card["styles_untrained"] = [s for s in card.get("styles_untrained", []) if s not in st]
    card["files"] = {f: sha(os.path.join(vdir, f)) for f in ("autoencoder.pt", "denoiser.pt", "tokenizer.json",
                                                            "config.json")}
    json.dump(card, open(os.path.join(vdir, "model_card.json"), "w"), indent=2)
    reg_path = os.path.join(a.out, "registry.json")
    reg = json.load(open(reg_path)) if os.path.exists(reg_path) else {"model": "CreatorOne C1", "versions": []}
    reg["versions"] = [v for v in reg["versions"] if v["version"] != a.version] + [
        {"version": a.version, "parent": card["parent"], "created": card["created"], "images": man["images"],
         "meta_sha256": man["meta_sha256"], "metrics": card.get("metrics"), "files": card["files"],
         "private": True}]
    reg["latest"] = a.version
    json.dump(reg, open(reg_path, "w"), indent=2)
    print(f"exported {vdir}")


if __name__ == "__main__":
    main()
