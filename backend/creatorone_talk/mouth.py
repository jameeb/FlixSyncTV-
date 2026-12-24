"""Where the mouth is, where that lands in the model's small picture, and a loss that counts it extra."""
import torch
import torch.nn.functional as F


def mouth_box(face):
    """(x, y, width, height) of a face -> the box its mouth moves in, jaw included."""
    x, y, w, h = face
    return x + .2 * w, y + .58 * h, .6 * w, .47 * h


def latent_mask(boxes, frames, size, latent, soft=True):
    """boxes: one (x, y, w, h) or None per frame, in pixels of size (height, width). -> (latent frames, 1, h, w), 0 to 1: how much of each cell the mouth covers.
    A mouth smaller than a cell still marks it, so it is never lost."""
    t, h, w = latent; H, W = size; m = torch.zeros(frames, h, w)
    for i, b in enumerate(boxes[:frames]):
        if b is None: continue
        x0, y0, x1, y1 = b[0] * w / W, b[1] * h / H, (b[0] + b[2]) * w / W, (b[1] + b[3]) * h / H
        cx = (torch.arange(w) + 1.).clamp(max=x1) - torch.arange(w).clamp(min=x0); cy = (torch.arange(h) + 1.).clamp(max=y1) - torch.arange(h).clamp(min=y0); m[i] = cy.clamp(0, 1)[:, None] * cx.clamp(0, 1)[None]
    m = m if soft else (m > 0).float()
    return torch.stack([m[i * frames // t:max(i * frames // t + 1, (i + 1) * frames // t)].amax(0) for i in range(t)])[:, None]


def talk_loss(pred, target, mask=None, extra=5.):
    """The model's ordinary loss, plus `extra` times the loss inside the mouth. extra=0, or no mouth in view, is exactly the ordinary loss."""
    e = F.mse_loss(pred, target, reduction="none"); base = e.mean()
    if mask is None or not extra: return base
    m = mask.to(e).expand_as(e); return base + extra * (e * m).sum() / m.sum().clamp(min=1.) * bool(m.sum() > 0)
