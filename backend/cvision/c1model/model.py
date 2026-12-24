"""C1Model: loads and runs a CreatorOne C1 image model version from its folder.

Folder layout (one version):
  config.json       architecture of every part + the style list
  tokenizer.json    C1-Text vocabulary
  autoencoder.pt    C1-AE weights
  denoiser.pt       C1-UNet + C1-Text weights
  model_card.json   version, parent, training data manifest hash + licences, metrics, training config
"""
import json
import os
from typing import Dict, List, Optional

import numpy as np
import torch
from PIL import Image

from .autoencoder import C1AutoEncoder
from .diffusion import ddim_sample
from .text import TextEncoder, Tokenizer
from .unet import C1UNet

RES = 128          # v0.1 / v0.2 size; a version's config.json says its own size
LATENT = RES // 8


def to_tensor(img: Image.Image, size: int = RES) -> torch.Tensor:
    img = img.convert("RGB")
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((size, size),
                                                                                            Image.BICUBIC)
    a = np.asarray(img, dtype=np.float32) / 127.5 - 1.0
    return torch.from_numpy(a).permute(2, 0, 1)


def to_image(x: torch.Tensor) -> Image.Image:
    a = ((x.clamp(-1, 1) + 1) * 127.5).round().byte().permute(1, 2, 0).cpu().numpy()
    return Image.fromarray(a)


class C1Model:
    def __init__(self, ae: C1AutoEncoder, text: TextEncoder, unet: C1UNet, tok: Tokenizer, styles: List[str],
                 card: Optional[Dict] = None, device: str = "cpu"):
        self.ae, self.text, self.unet, self.tok = ae.eval(), text.eval(), unet.eval(), tok
        self.styles = styles
        self.card = card or {}
        self.device = device
        self.res = RES
        self.latent = LATENT

    @classmethod
    def load(cls, folder: str, device: Optional[str] = None) -> "C1Model":
        device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        cfg = json.load(open(os.path.join(folder, "config.json")))
        tok = Tokenizer.load(os.path.join(folder, "tokenizer.json"))
        ae = C1AutoEncoder(**cfg["autoencoder"])
        ae.load_state_dict(torch.load(os.path.join(folder, "autoencoder.pt"), map_location="cpu", weights_only=True))
        text = TextEncoder(**cfg["text"])
        unet = C1UNet(**cfg["unet"])
        sd = torch.load(os.path.join(folder, "denoiser.pt"), map_location="cpu", weights_only=True)
        unet.load_state_dict(sd["unet"])
        text.load_state_dict(sd["text"])
        card = json.load(open(os.path.join(folder, "model_card.json"))) if os.path.exists(
            os.path.join(folder, "model_card.json")) else {}
        m = cls(ae.to(device), text.to(device), unet.to(device), tok, cfg["styles"], card, device)
        m.res = int(cfg.get("resolution", RES))
        m.latent = int(cfg["latent"][1]) if "latent" in cfg else m.res // 8
        return m

    def style_id(self, style: Optional[str]) -> int:
        s = (style or "any").lower()
        return self.styles.index(s) if s in self.styles else self.styles.index("any")

    @torch.no_grad()
    def encode_image(self, img: Image.Image) -> torch.Tensor:
        return self.ae.encode(to_tensor(img, self.res)[None].to(self.device))

    @torch.no_grad()
    def generate(self, prompt: str, *, n: int = 1, steps: int = 25, guidance: float = 4.0, seed: int = 0,
                 style: Optional[str] = None, init: Optional[Image.Image] = None, strength: float = 1.0,
                 mask: Optional[Image.Image] = None, reference: Optional[Image.Image] = None,
                 negative: str = "", progress=None) -> List[Image.Image]:
        dev = self.device
        g = torch.Generator(device="cpu").manual_seed(int(seed))
        ids, m = self.tok.batch([prompt] * n)
        tt = self.text(ids.to(dev), m.to(dev))
        ref = self.encode_image(reference).expand(n, -1, -1, -1) if reference is not None else None
        ctx, cmask = self.unet.build_context(tt, m.to(dev), ref)
        nids, nm = self.tok.batch([negative] * n)
        if negative:
            nt = self.text(nids.to(dev), nm.to(dev))
            uctx, umask = self.unet.build_context(nt, nm.to(dev))
        else:
            nt = torch.zeros_like(tt)
            uctx, umask = self.unet.build_context(nt, torch.zeros_like(m).to(dev))
        style_t = torch.full((n,), self.style_id(style), dtype=torch.long, device=dev)
        any_t = torch.full((n,), self.style_id("any"), dtype=torch.long, device=dev)
        cond = lambda z, t: self.unet(z, t, style_t, ctx, cmask)  # noqa: E731
        uncond = lambda z, t: self.unet(z, t, any_t, uctx, umask)  # noqa: E731
        z_init = self.encode_image(init).expand(n, -1, -1, -1) if init is not None else None
        lm = None
        if mask is not None and z_init is not None:
            mm = mask.convert("L").resize((self.latent, self.latent), Image.BILINEAR)
            lm = torch.from_numpy(np.asarray(mm, dtype=np.float32) / 255.0)[None, None].to(dev)
            lm = (lm > 0.3).float()
        shape = (n, self.unet.config["zc"], self.latent, self.latent)
        noise_g = torch.Generator(device="cpu").manual_seed(int(seed))
        sh = float(self.unet.config.get("noise_shift", 1.0))
        z = ddim_sample(cond, shape, steps=steps, guidance=guidance, uncond_fn=uncond, generator=noise_g,
                        init=z_init, strength=strength if z_init is not None else 1.0, mask=lm, device="cpu",
                        progress=progress, shift=sh) if dev == "cpu" else ddim_sample(
            cond, shape, steps=steps, guidance=guidance, uncond_fn=uncond, init=z_init,
            strength=strength if z_init is not None else 1.0, mask=lm, device=dev, progress=progress, shift=sh)
        out = self.ae.decode(z)
        imgs = [to_image(x) for x in out]
        if mask is not None and init is not None:   # keep untouched pixels exactly
            src = init.convert("RGB").resize((self.res, self.res))
            mk = mask.convert("L").resize((self.res, self.res))
            imgs = [Image.composite(im, src, mk) for im in imgs]
        return imgs
