"""Diffusion maths for C1: v-prediction on a cosine schedule, continuous time t in [0, 1].

Training: loss on v with min-SNR weighting. Sampling: deterministic DDIM with classifier-free guidance.
Image-to-image starts part-way (strength); inpainting keeps the unmasked area tied to the source at every step.
"""
import math
from typing import Callable, Optional

import torch


def alpha_sigma(t: torch.Tensor, s: float = 0.008, shift: float = 1.0):
    """Cosine schedule. shift > 1 moves every step toward more noise (signal-to-noise divided by shift^2), the
    usual correction when the latent holds more numbers per picture: v0.3's 16x16x16 latent holds 4x v0.1's, so
    the same noise level left so much of the picture readable that the model learnt to ignore the prompt."""
    f = (t + s) / (1 + s) * math.pi / 2
    a, b = torch.cos(f), torch.sin(f)
    if shift == 1.0:
        return a, b
    logsnr = 2 * (torch.log(a.clamp_min(1e-12)) - torch.log(b.clamp_min(1e-12))) - 2 * math.log(shift)
    return torch.sigmoid(logsnr).sqrt(), torch.sigmoid(-logsnr).sqrt()


def training_loss(model_fn: Callable, z0: torch.Tensor, min_snr: float = 5.0, shift: float = 1.0):
    b = z0.shape[0]
    t = torch.rand(b, device=z0.device).clamp(1e-4, 0.9999)
    a, s = alpha_sigma(t, shift=shift)
    a4, s4 = a[:, None, None, None], s[:, None, None, None]
    eps = torch.randn_like(z0)
    zt = a4 * z0 + s4 * eps
    v = a4 * eps - s4 * z0
    pred = model_fn(zt, t)
    snr = (a / s) ** 2
    w = torch.clamp(snr, max=min_snr) / (snr + 1)
    per = ((pred - v) ** 2).mean(dim=(1, 2, 3))
    return (w * per).mean(), per.detach(), t


@torch.no_grad()
def ddim_sample(model_fn: Callable, shape, steps: int = 25, guidance: float = 4.0,
                uncond_fn: Optional[Callable] = None, generator: Optional[torch.Generator] = None,
                init: Optional[torch.Tensor] = None, strength: float = 1.0, mask: Optional[torch.Tensor] = None,
                device="cpu", progress: Optional[Callable] = None, shift: float = 1.0):
    """model_fn(z, t) -> v for the conditional branch; uncond_fn(z, t) -> v for the unconditional one.
    init: source latent for image-to-image / inpainting. mask: 1 where the model may repaint (latent size)."""
    t_start = float(strength) if init is not None else 1.0
    t_start = min(max(t_start, 1e-3), 0.9999)
    n = max(1, int(round(steps * t_start)))
    ts = torch.linspace(t_start, 0.0, n + 1, device=device)
    noise = torch.randn(shape, generator=generator, device=device)
    if init is not None:
        a, s = alpha_sigma(ts[:1], shift=shift)
        z = a * init + s * noise
    else:
        z = noise
    for i in range(n):
        t, t_next = ts[i], ts[i + 1]
        tb = t.expand(shape[0])
        v = model_fn(z, tb)
        if uncond_fn is not None and guidance != 1.0:
            vu = uncond_fn(z, tb)
            v = vu + guidance * (v - vu)
        a, s = alpha_sigma(t, shift=shift)
        x0 = (a * z - s * v).clamp(-6, 6)
        eps = s * z + a * v
        an, sn = alpha_sigma(t_next, shift=shift)
        z = an * x0 + sn * eps
        if mask is not None and init is not None:
            known = an * init + sn * noise
            z = mask * z + (1 - mask) * known
        if progress:
            progress(i + 1, n)
    return z
