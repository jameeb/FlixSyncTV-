"""Joint RGB + perception video denoiser (MMPhysVideo-style), CPU scale.

- VideoDiT: factorised (spatial then temporal attention) video transformer, AdaLN timestep conditioning, v-prediction.
  It is the test-bed stand-in for the production denoiser; the wrapper below only needs `embed`, `blocks`, `head`.
- DualStream: the SAME blocks run two parallel forward passes (RGB and perception), with learnable modality
  embeddings added to the timestep embedding and the input tokens, and bidirectional zero-initialised linear control
  links at selected blocks plus one set before the first block:
      z_rgb[l]   += Link_p->r(z_percep[l]);   z_percep[l] += Link_r->p(z_rgb[l])
  With e_rgb and every link at zero, the RGB output equals the original model exactly (tested), so the champion's
  RGB generation is untouched at step 0 and changes only as far as training moves it.
- Student: single-stream model (the base architecture, no links, no perception pass) + an MLP projector used only
  in training for token-relation distillation (VideoREPA-style spatial and temporal relation matrices) towards the
  teacher's fused RGB features at the link blocks. Inference cost = base model (projector discarded)."""
import math, torch, torch.nn as nn, torch.nn.functional as F


def timestep_embedding(t, dim):
    half = dim // 2
    f = torch.exp(-math.log(10000) * torch.arange(half, dtype=torch.float32) / half)
    a = t[:, None].float() * 1000 * f[None]
    return torch.cat([a.sin(), a.cos()], -1)


class Block(nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.n1, self.n2, self.n3 = (nn.LayerNorm(d, elementwise_affine=False) for _ in range(3))
        self.sa = nn.MultiheadAttention(d, heads, batch_first=True)
        self.ta = nn.MultiheadAttention(d, heads, batch_first=True)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d))
        self.ada = nn.Linear(d, 9 * d); nn.init.zeros_(self.ada.weight); nn.init.zeros_(self.ada.bias)

    def forward(self, x, c):                     # x: (B,T,N,D)  c: (B,D)
        B, T, N, D = x.shape
        s1, b1, g1, s2, b2, g2, s3, b3, g3 = self.ada(F.silu(c))[:, None, None].chunk(9, -1)
        h = (self.n1(x) * (1 + s1) + b1).reshape(B * T, N, D)
        x = x + g1 * self.sa(h, h, h, need_weights=False)[0].reshape(B, T, N, D)
        h = (self.n2(x) * (1 + s2) + b2).permute(0, 2, 1, 3).reshape(B * N, T, D)
        h = self.ta(h, h, h, need_weights=False)[0].reshape(B, N, T, D).permute(0, 2, 1, 3)
        x = x + g2 * h
        x = x + g3 * self.mlp(self.n3(x) * (1 + s3) + b3)
        return x


class VideoDiT(nn.Module):
    """Input: noisy (B,T,C,H,W), cond frames (B,T,C,H,W) with mask (B,T). Output: v-prediction."""
    def __init__(self, C=3, H=32, W=32, T=12, patch=4, d=128, depth=8, heads=4):
        super().__init__()
        self.C, self.p, self.d = C, patch, d
        self.N = (H // patch) * (W // patch); self.Hp, self.Wp = H // patch, W // patch
        self.inp = nn.Linear((2 * C + 1) * patch * patch, d)
        self.pos_s = nn.Parameter(torch.randn(1, 1, self.N, d) * 0.02)
        self.pos_t = nn.Parameter(torch.randn(1, T, 1, d) * 0.02)
        self.temb = nn.Sequential(nn.Linear(d, d), nn.SiLU(), nn.Linear(d, d))
        self.blocks = nn.ModuleList(Block(d, heads) for _ in range(depth))
        self.nf = nn.LayerNorm(d, elementwise_affine=False)
        self.out = nn.Linear(d, C * patch * patch)

    def patchify(self, x):                        # (B,T,C,H,W) -> (B,T,N,C*p*p)
        B, T, C, H, W = x.shape; p = self.p
        return x.reshape(B, T, C, H // p, p, W // p, p).permute(0, 1, 3, 5, 2, 4, 6).reshape(B, T, self.N, C * p * p)

    def unpatchify(self, x):
        B, T = x.shape[:2]; p = self.p
        return x.reshape(B, T, self.Hp, self.Wp, self.C, p, p).permute(0, 1, 4, 2, 5, 3, 6).reshape(B, T, self.C, self.Hp * p, self.Wp * p)

    def embed(self, xt, cond, mask, t, extra_c=None, extra_tok=None):
        m = mask[:, :, None, None, None].expand(-1, -1, 1, xt.shape[3], xt.shape[4])
        h = self.inp(self.patchify(torch.cat([xt, cond, m], 2))) + self.pos_s + self.pos_t[:, :xt.shape[1]]
        if extra_tok is not None: h = h + extra_tok
        c = self.temb(timestep_embedding(t, self.d))
        if extra_c is not None: c = c + extra_c
        return h, c

    def head(self, h):
        return self.unpatchify(self.out(self.nf(h)))

    def forward(self, xt, cond, mask, t, return_feats=(), extra_c=None, extra_tok=None):
        h, c = self.embed(xt, cond, mask, t, extra_c, extra_tok); feats = {}
        for i, b in enumerate(self.blocks):
            h = b(h, c)
            if i in return_feats: feats[i] = h
        out = self.head(h)
        return (out, feats) if return_feats else out


def zero_linear(d):
    l = nn.Linear(d, d); nn.init.zeros_(l.weight); nn.init.zeros_(l.bias); return l


class DualStream(nn.Module):
    def __init__(self, base: VideoDiT, link_layers=(1, 3, 5, 7), pre_link=True):
        super().__init__()
        self.base = base; d = base.d; self.link_layers = tuple(link_layers); self.pre_link = pre_link
        self.e_rgb = nn.Parameter(torch.zeros(d))                    # zero: RGB path identical to base at init
        self.e_per = nn.Parameter(torch.randn(d) * 0.02)
        self.tok_rgb = nn.Parameter(torch.zeros(d)); self.tok_per = nn.Parameter(torch.randn(d) * 0.02)
        keys = (['pre'] if pre_link else []) + [str(l) for l in self.link_layers]
        self.p2r = nn.ModuleDict({k: zero_linear(d) for k in keys})
        self.r2p = nn.ModuleDict({k: zero_linear(d) for k in keys})

    def forward(self, xt_rgb, xt_per, cond, mask, t, return_feats=False):
        b = self.base
        hr, cr = b.embed(xt_rgb, cond, mask, t, self.e_rgb, self.tok_rgb)
        hp, cp = b.embed(xt_per, cond, mask, t, self.e_per, self.tok_per)
        if self.pre_link:
            hr, hp = hr + self.p2r['pre'](hp), hp + self.r2p['pre'](hr)
        feats = {}
        for i, blk in enumerate(b.blocks):
            hr, hp = blk(hr, cr), blk(hp, cp)
            if i in self.link_layers:
                k = str(i); hr, hp = hr + self.p2r[k](hp), hp + self.r2p[k](hr)
                feats[i] = hr
        out = (b.head(hr), b.head(hp))
        return (out, feats) if return_feats else out


class Projector(nn.Module):
    def __init__(self, d):
        super().__init__(); self.net = nn.Sequential(nn.Linear(d, 2 * d), nn.SiLU(), nn.Linear(2 * d, d))
    def forward(self, x): return self.net(x)


def relation_distill_loss(fs, ft):
    """Token-relation distillation (VideoREPA style). fs, ft: (B,T,N,D). Spatial: N x N cosine relations per frame;
    temporal: T x T relations per spatial location. Mean absolute difference of the relation matrices."""
    fs = F.normalize(fs, dim=-1); ft = F.normalize(ft.detach(), dim=-1)
    rs = fs @ fs.transpose(-1, -2); rt = ft @ ft.transpose(-1, -2)
    fs2, ft2 = fs.transpose(1, 2), ft.transpose(1, 2)
    ts = fs2 @ fs2.transpose(-1, -2); tt = ft2 @ ft2.transpose(-1, -2)
    return (rs - rt).abs().mean() + (ts - tt).abs().mean()


# ---------------- diffusion (v-prediction, cosine schedule) ----------------
def alpha_sigma(t):
    return torch.cos(t * math.pi / 2), torch.sin(t * math.pi / 2)


def add_noise(x0, t, eps):
    a, s = alpha_sigma(t); a = a.view(-1, 1, 1, 1, 1); s = s.view(-1, 1, 1, 1, 1)
    return a * x0 + s * eps, a * eps - s * x0          # x_t, v target


@torch.no_grad()
def sample(fn, shape, cond, mask, steps=20, seed=0, n_out=1):
    """DDIM (eta=0) over v-prediction. fn(xts, t) -> list of v predictions (len n_out). Conditioning frames are
    clamped to their clean values (image/video-to-video continuation)."""
    g = torch.Generator().manual_seed(seed)
    xs = [torch.randn(shape, generator=g) for _ in range(n_out)]
    ts = torch.linspace(1, 0, steps + 1)
    m = mask[:, :, None, None, None]
    for i in range(steps):
        t, tn = ts[i], ts[i + 1]
        a, s = alpha_sigma(t); an, sn = alpha_sigma(tn)
        tb = torch.full((shape[0],), float(t))
        xs[0] = torch.where(m > 0, a * cond + s * xs[0], xs[0])
        vs = fn(xs, tb)
        for k in range(n_out):
            x0 = a * xs[k] - s * vs[k]; eps = s * xs[k] + a * vs[k]
            xs[k] = an * x0 + sn * eps
    xs[0] = torch.where(m > 0, cond, xs[0])
    return xs
