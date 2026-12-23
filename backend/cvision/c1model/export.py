"""Package a training run as a C1 model version and record it in the registry.

  python -m cvision.c1model.export --run RUN_DIR --data SHARD... --version c1-v0.1 --out MODELS_DIR [--parent c1-v0.0]

MODELS_DIR/registry.json lists every version with its parent, data manifest, metrics and file hashes.
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess

import torch

from .autoencoder import C1AutoEncoder
from .data import load_shards, manifest, res_for
from .styles import FALLBACK, STYLES


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--parent", default=None)
    ap.add_argument("--notes", default="")
    a = ap.parse_args()
    vdir = os.path.join(a.out, a.version)
    os.makedirs(vdir, exist_ok=True)
    ae_st = torch.load(os.path.join(a.run, "ae_state.pt"), map_location="cpu", weights_only=False)
    un_st = torch.load(os.path.join(a.run, "unet_state.pt"), map_location="cpu", weights_only=False)
    ae = C1AutoEncoder(**ae_st["config"])
    ae.load_state_dict(ae_st["ae"])
    torch.save(ae.state_dict(), os.path.join(vdir, "autoencoder.pt"))
    torch.save({"unet": un_st["ema_unet"], "text": un_st["ema_text"]}, os.path.join(vdir, "denoiser.pt"))
    json.dump(un_st["tokenizer"], open(os.path.join(vdir, "tokenizer.json"), "w"))
    imgs, metas = load_shards(a.data)
    res = res_for(imgs.shape[1])
    del imgs
    grid = res // 2 ** (len(ae.config["ch"]) - 1)
    cfg = {"autoencoder": {"ch": ae.config["ch"], "zc": ae.config["zc"]}, "text": un_st["text_config"],
           "unet": un_st["unet_config"], "styles": STYLES, "resolution": res, "latent": [ae.config["zc"], grid, grid]}
    json.dump(cfg, open(os.path.join(vdir, "config.json"), "w"), indent=2)
    man = manifest(metas)
    style_counts = {s: man["by_style"].get(s, 0) for s in STYLES}
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        commit = None
    ae_m = json.load(open(os.path.join(a.run, "ae_metrics.json")))
    un_m = json.load(open(os.path.join(a.run, "unet_metrics.json")))
    card = {
        "name": "CreatorOne C1 image model", "version": a.version, "parent": a.parent,
        "created": datetime.datetime.utcnow().isoformat() + "Z", "code_commit": commit,
        "trained_from_scratch": True,
        "third_party_pretrained_weights": "none (autoencoder, text encoder and denoiser all start from random weights)",
        "data": {**man, "shards": [os.path.basename(os.path.normpath(d)) for d in a.data]},
        "styles_trained": {s: c for s, c in style_counts.items() if c > 0},
        "styles_untrained": [s for s, c in style_counts.items() if c == 0 and s != "any"],
        "style_fallback": FALLBACK,
        "metrics": {"autoencoder": {k: ae_m[k] for k in ("steps", "val_psnr_db", "val_ssim", "params_m", "minutes")},
                    "denoiser": {k: un_m[k] for k in ("steps", "val_loss", "val_loss_by_t", "unet_params_m",
                                                      "text_params_m", "vocab")}},
        "limits": [f"{res}x{res} output", "trained on CPU", "vocabulary limited to training captions"],
        "notes": a.notes,
        "files": {f: sha(os.path.join(vdir, f)) for f in ("autoencoder.pt", "denoiser.pt", "tokenizer.json",
                                                          "config.json")},
    }
    json.dump(card, open(os.path.join(vdir, "model_card.json"), "w"), indent=2)
    reg_path = os.path.join(a.out, "registry.json")
    reg = json.load(open(reg_path)) if os.path.exists(reg_path) else {"model": "CreatorOne C1", "versions": []}
    reg["versions"] = [v for v in reg["versions"] if v["version"] != a.version] + [
        {"version": a.version, "parent": a.parent, "created": card["created"], "images": man["images"],
         "meta_sha256": man["meta_sha256"], "metrics": card["metrics"], "files": card["files"]}]
    reg["latest"] = a.version
    json.dump(reg, open(reg_path, "w"), indent=2)
    print(json.dumps(card, indent=2)[:3000])


if __name__ == "__main__":
    main()
