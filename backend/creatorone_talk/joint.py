"""One attention layer over picture and voice together. Both are placed on the same clock, in seconds, so a picture token finds the sound of its own moment."""
import torch
import torch.nn as nn
import torch.nn.functional as F


def clock(seconds, dim, rate=24.):
    """Rotary position from real time, the same for picture and voice whatever their own rates are."""
    f = rate / (100. ** (torch.arange(0, dim, 2).float() / dim)); a = seconds[:, None] * f[None]; return torch.cat([a.cos(), a.sin()], -1)


def _turn(x, c):
    k = x.shape[-1] // 2; cos, sin = c[..., :k], c[..., k:]; a, b = x[..., :k], x[..., k:]; return torch.cat([a * cos - b * sin, a * sin + b * cos], -1)


class JointBlock(nn.Module):
    """Own weights for picture and for voice, one shared look at everything. gate starts at 0: added to a trained picture model it changes nothing until it has learned."""
    def __init__(s, dim, heads=4, gated=False):
        super().__init__(); s.h = heads; s.n1 = nn.ModuleList(nn.LayerNorm(dim) for _ in "va"); s.q = nn.ModuleList(nn.Linear(dim, dim * 3) for _ in "va"); s.o = nn.ModuleList(nn.Linear(dim, dim) for _ in "va"); s.n2 = nn.ModuleList(nn.LayerNorm(dim) for _ in "va"); s.f = nn.ModuleList(nn.Sequential(nn.Linear(dim, dim * 3), nn.GELU(), nn.Linear(dim * 3, dim)) for _ in "va"); s.gate = nn.Parameter(torch.zeros(1)) if gated else None

    def forward(s, v, a, cv, ca):
        B, n, d = v.shape; Q = [q(l(x)).view(B, x.shape[1], 3, s.h, d // s.h).permute(2, 0, 3, 1, 4) for x, l, q in zip((v, a), s.n1, s.q)]; q, k, u = torch.cat(Q, 3); c = torch.cat([cv, ca]); z = F.scaled_dot_product_attention(_turn(q, c), _turn(k, c), u).transpose(1, 2).reshape(B, -1, d); g = 1. if s.gate is None else s.gate.tanh(); out = []
        for i, (x, y) in enumerate(((v, z[:, :n]), (a, z[:, n:]))): x = x + g * s.o[i](y); out.append(x + g * s.f[i](s.n2[i](x)))
        return out
