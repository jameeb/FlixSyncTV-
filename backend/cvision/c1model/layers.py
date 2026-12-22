"""Building blocks shared by C1-AE and C1-UNet."""
import math

import torch
import torch.nn as nn
import torch.nn.functional as F


def norm(c: int) -> nn.GroupNorm:
    g = 32 if c % 32 == 0 else (16 if c % 16 == 0 else 8)
    return nn.GroupNorm(g, c, eps=1e-6)


class ResBlock(nn.Module):
    def __init__(self, cin: int, cout: int, emb_dim: int = 0, dropout: float = 0.0):
        super().__init__()
        self.n1, self.c1 = norm(cin), nn.Conv2d(cin, cout, 3, padding=1)
        self.n2, self.c2 = norm(cout), nn.Conv2d(cout, cout, 3, padding=1)
        self.emb = nn.Linear(emb_dim, 2 * cout) if emb_dim else None
        self.drop = nn.Dropout(dropout)
        self.skip = nn.Conv2d(cin, cout, 1) if cin != cout else nn.Identity()
        nn.init.zeros_(self.c2.weight)
        nn.init.zeros_(self.c2.bias)

    def forward(self, x, emb=None):
        h = self.c1(F.silu(self.n1(x)))
        h = self.n2(h)
        if self.emb is not None and emb is not None:
            s, b = self.emb(F.silu(emb))[:, :, None, None].chunk(2, dim=1)
            h = h * (1 + s) + b
        h = self.c2(self.drop(F.silu(h)))
        return self.skip(x) + h


class Attention(nn.Module):
    """Self-attention over the feature map plus cross-attention to context tokens (text, style, reference)."""

    def __init__(self, c: int, ctx_dim: int, heads: int = 4):
        super().__init__()
        self.heads = heads
        self.n1 = norm(c)
        self.qkv = nn.Linear(c, 3 * c)
        self.o1 = nn.Linear(c, c)
        self.n2 = nn.LayerNorm(c)
        self.q2 = nn.Linear(c, c)
        self.kv2 = nn.Linear(ctx_dim, 2 * c)
        self.o2 = nn.Linear(c, c)
        self.n3 = nn.LayerNorm(c)
        self.ff = nn.Sequential(nn.Linear(c, 4 * c), nn.GELU(), nn.Linear(4 * c, c))
        for m in (self.o1, self.o2, self.ff[-1]):
            nn.init.zeros_(m.weight)
            nn.init.zeros_(m.bias)

    def _attn(self, q, k, v, mask=None):
        b, n, c = q.shape
        h = self.heads
        q, k, v = (t.reshape(b, -1, h, c // h).transpose(1, 2) for t in (q, k, v))
        out = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
        return out.transpose(1, 2).reshape(b, n, c)

    def forward(self, x, ctx, ctx_mask=None):
        b, c, hh, ww = x.shape
        t = self.n1(x).reshape(b, c, hh * ww).transpose(1, 2)
        q, k, v = self.qkv(t).chunk(3, dim=-1)
        t2 = x.reshape(b, c, hh * ww).transpose(1, 2) + self.o1(self._attn(q, k, v))
        k2, v2 = self.kv2(ctx).chunk(2, dim=-1)
        m = None if ctx_mask is None else ctx_mask[:, None, None, :]
        t2 = t2 + self.o2(self._attn(self.q2(self.n2(t2)), k2, v2, m))
        t2 = t2 + self.ff(self.n3(t2))
        return t2.transpose(1, 2).reshape(b, c, hh, ww)


def timestep_embedding(t: torch.Tensor, dim: int) -> torch.Tensor:
    """t in [0, 1] (continuous time)."""
    half = dim // 2
    freqs = torch.exp(-math.log(10000) * torch.arange(half, device=t.device, dtype=torch.float32) / half)
    args = (t.float() * 1000)[:, None] * freqs[None]
    return torch.cat([torch.cos(args), torch.sin(args)], dim=-1)
