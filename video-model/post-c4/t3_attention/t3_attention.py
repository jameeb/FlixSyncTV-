"""
T3-style factorized attention for the CreatorOne Video Model 4K stage (CPU-first).

Technique from T3-Video, "Transform Trained Transformer for Accelerating Native 4K Video
Generation" (zhangzjn/T3-Video, Apache-2.0, commit 09454d4, diffsynth/models/wan_video_dit.py
SelfAttention). Re-written here with plain torch reshapes (no einops, no flash-attn, no CUDA):

  The video token grid (T x H x W) is split into n_t * n_h * n_w groups two ways:
    close  = contiguous local windows      (each group: one w_t x w_h x w_w block)
    remote = strided / dilated groups      (each group: every n-th token across the whole clip)
  Attention runs inside each group, and the two results are averaged. Each layer uses a
  different split, so information still reaches every token after a few layers.
  Cost per layer drops from S^2 to S^2 / (n_t*n_h*n_w) for S = T*H*W tokens.

Nothing here trains or loads weights. It is a building block for the post-C4 4K stage.
"""
from __future__ import annotations

from typing import List, Sequence, Tuple

import torch
import torch.nn.functional as F

Grid = Tuple[int, int, int]


def _sdpa(q, k, v, num_heads):
    # (G, s, d) -> heads -> scaled dot product attention (runs on CPU) -> (G, s, d)
    g, s, d = q.shape
    hd = d // num_heads
    q, k, v = (x.reshape(g, s, num_heads, hd).transpose(1, 2) for x in (q, k, v))
    out = F.scaled_dot_product_attention(q, k, v)
    return out.transpose(1, 2).reshape(g, s, d)


def _close_groups(x, grid: Grid, parts: Grid):
    b, s, d = x.shape
    (T, H, W), (nt, nh, nw) = grid, parts
    wt, wh, ww = T // nt, H // nh, W // nw
    x = x.reshape(b, nt, wt, nh, wh, nw, ww, d).permute(0, 1, 3, 5, 2, 4, 6, 7)
    return x.reshape(b * nt * nh * nw, wt * wh * ww, d)


def _close_ungroup(x, b, grid: Grid, parts: Grid):
    (T, H, W), (nt, nh, nw) = grid, parts
    wt, wh, ww = T // nt, H // nh, W // nw
    d = x.shape[-1]
    x = x.reshape(b, nt, nh, nw, wt, wh, ww, d).permute(0, 1, 4, 2, 5, 3, 6, 7)
    return x.reshape(b, T * H * W, d)


def _remote_groups(x, grid: Grid, parts: Grid):
    b, s, d = x.shape
    (T, H, W), (nt, nh, nw) = grid, parts
    wt, wh, ww = T // nt, H // nh, W // nw
    x = x.reshape(b, wt, nt, wh, nh, ww, nw, d).permute(0, 2, 4, 6, 1, 3, 5, 7)
    return x.reshape(b * nt * nh * nw, wt * wh * ww, d)


def _remote_ungroup(x, b, grid: Grid, parts: Grid):
    (T, H, W), (nt, nh, nw) = grid, parts
    wt, wh, ww = T // nt, H // nh, W // nw
    d = x.shape[-1]
    x = x.reshape(b, nt, nh, nw, wt, wh, ww, d).permute(0, 4, 1, 5, 2, 6, 3, 7)
    return x.reshape(b, T * H * W, d)


def t3_attention(q, k, v, grid: Grid, parts: Grid, num_heads: int,
                 use_close: bool = True, use_remote: bool = True):
    """q, k, v: (batch, T*H*W, dim) in t-major order. Returns (batch, T*H*W, dim)."""
    T, H, W = grid
    nt, nh, nw = parts
    if q.shape[1] != T * H * W:
        raise ValueError(f"sequence {q.shape[1]} != T*H*W {T*H*W}")
    if T % nt or H % nh or W % nw:
        raise ValueError(f"grid {grid} not divisible by parts {parts}")
    if not (use_close or use_remote):
        raise ValueError("need close, remote or both")
    b = q.shape[0]
    outs = []
    if use_remote:
        r = _sdpa(*(_remote_groups(x, grid, parts) for x in (q, k, v)), num_heads)
        outs.append(_remote_ungroup(r, b, grid, parts))
    if use_close:
        c = _sdpa(*(_close_groups(x, grid, parts) for x in (q, k, v)), num_heads)
        outs.append(_close_ungroup(c, b, grid, parts))
    return outs[0] if len(outs) == 1 else (outs[0] + outs[1]) / 2


def _divisors(n: int) -> List[int]:
    return [i for i in range(1, n + 1) if n % i == 0]


def layer_schedule(grid: Grid, n_layers: int, target_groups: Sequence[int] = (1, 16, 64, 32, 48)) -> List[Grid]:
    """Per-layer splits for ANY grid (T3 hard-codes one 4K grid). Cycles 5 patterns like T3:
    layer%5==0 keeps one group per frame stack (temporal-wide), the others split space and time
    into about target_groups[i] groups using exact divisors of the grid."""
    T, H, W = grid
    pats = []
    for i, tg in enumerate(target_groups):
        if i == 0:
            pats.append((T, 1, 1) if T > 1 else (1, 1, 1)); continue
        best, best_err = (1, 1, 1), float("inf")
        for nt in ([1] if i in (1, 2) else _divisors(T)):
            for nh in _divisors(H):
                for nw in _divisors(W):
                    g = nt * nh * nw
                    err = abs(g - tg) + 0.01 * abs(nh - nw)
                    if err < best_err and g > 1:
                        best, best_err = (nt, nh, nw), err
        pats.append(best)
    return [pats[i % len(pats)] for i in range(n_layers)]


class T3SelfAttention(torch.nn.Module):
    """Drop-in self-attention block (q/k/v/o projections + T3 split). RoPE/norms stay in the host model."""

    def __init__(self, dim, num_heads, grid: Grid, parts: Grid, use_close=True, use_remote=True):
        super().__init__()
        self.q, self.k, self.v, self.o = (torch.nn.Linear(dim, dim) for _ in range(4))
        self.num_heads, self.grid, self.parts = num_heads, tuple(grid), tuple(parts)
        self.use_close, self.use_remote = use_close, use_remote

    def forward(self, x):
        return self.o(t3_attention(self.q(x), self.k(x), self.v(x), self.grid, self.parts,
                                   self.num_heads, self.use_close, self.use_remote))
