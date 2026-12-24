"""C1-UNet: CreatorOne's latent denoiser, trained from scratch.

Works on 16x16x4 latents from C1-AE. Conditioning:
  - time (diffusion step) and style id (one model for every style)
  - context tokens: C1-Text tokens, plus optional reference-image tokens (a reference latent cut into 2x2 patches),
    which is how the model itself does reference-guided generation and keeps a character's look
"""
import torch
import torch.nn as nn

from .layers import Attention, ResBlock, norm, timestep_embedding


class C1UNet(nn.Module):
    def __init__(self, zc=4, ch=(128, 192, 256), blocks=2, attn_levels=(1, 2), ctx_dim=256, n_styles=32,
                 heads=4, ref_patch=2, dropout=0.0, noise_shift=1.0):
        super().__init__()
        # noise_shift is the schedule shift this denoiser was trained with; sampling must use the same one
        self.config = {"zc": zc, "ch": list(ch), "blocks": blocks, "attn_levels": list(attn_levels),
                       "ctx_dim": ctx_dim, "n_styles": n_styles, "heads": heads, "ref_patch": ref_patch,
                       "dropout": dropout, "noise_shift": noise_shift}
        emb = ch[0] * 4
        self.t_mlp = nn.Sequential(nn.Linear(ch[0], emb), nn.SiLU(), nn.Linear(emb, emb))
        self.style = nn.Embedding(n_styles, emb)
        self.ref_patch = ref_patch
        self.ref_proj = nn.Linear(zc * ref_patch * ref_patch, ctx_dim)
        self.ref_pos = nn.Parameter(torch.zeros(1, 256, ctx_dim))
        self.type_emb = nn.Embedding(2, ctx_dim)          # 0 = text token, 1 = reference token
        self.null_ctx = nn.Parameter(torch.zeros(1, 1, ctx_dim))
        self.inp = nn.Conv2d(zc, ch[0], 3, padding=1)
        self.down, self.up = nn.ModuleList(), nn.ModuleList()
        skips = [ch[0]]
        c = ch[0]
        for lvl, co in enumerate(ch):
            for _ in range(blocks):
                self.down.append(nn.ModuleList([ResBlock(c, co, emb, dropout),
                                                Attention(co, ctx_dim, heads) if lvl in attn_levels else None]))
                c = co
                skips.append(c)
            if lvl < len(ch) - 1:
                self.down.append(nn.ModuleList([nn.Conv2d(c, c, 3, stride=2, padding=1), None]))
                skips.append(c)
        self.mid = nn.ModuleList([ResBlock(c, c, emb, dropout), Attention(c, ctx_dim, heads), ResBlock(c, c, emb)])
        for lvl, co in reversed(list(enumerate(ch))):
            for i in range(blocks + 1):
                self.up.append(nn.ModuleList([ResBlock(c + skips.pop(), co, emb, dropout),
                                              Attention(co, ctx_dim, heads) if lvl in attn_levels else None,
                                              nn.Upsample(scale_factor=2, mode="nearest") if (lvl > 0 and i == blocks)
                                              else None]))
                c = co
        self.out = nn.Sequential(norm(c), nn.SiLU(), nn.Conv2d(c, zc, 3, padding=1))
        nn.init.zeros_(self.out[-1].weight)
        nn.init.zeros_(self.out[-1].bias)

    def reference_tokens(self, ref_latent):
        b, c, h, w = ref_latent.shape
        p = self.ref_patch
        x = ref_latent.reshape(b, c, h // p, p, w // p, p).permute(0, 2, 4, 1, 3, 5).reshape(b, (h // p) * (w // p),
                                                                                              c * p * p)
        n = x.shape[1]
        return self.ref_proj(x) + self.ref_pos[:, :n] + self.type_emb.weight[1]

    def build_context(self, text_tokens, text_mask, ref_latent=None, ref_keep=None):
        """text_tokens: (B, L, D). ref_keep: (B,) bool, which rows use their reference."""
        b = text_tokens.shape[0]
        ctx = [self.null_ctx.expand(b, 1, -1), text_tokens + self.type_emb.weight[0]]
        mask = [torch.ones(b, 1, dtype=torch.bool, device=text_tokens.device), text_mask]
        if ref_latent is not None:
            rt = self.reference_tokens(ref_latent)
            keep = torch.ones(b, dtype=torch.bool, device=rt.device) if ref_keep is None else ref_keep
            ctx.append(rt)
            mask.append(keep[:, None].expand(b, rt.shape[1]))
        return torch.cat(ctx, 1), torch.cat(mask, 1)

    def forward(self, x, t, style, ctx, ctx_mask):
        e = self.t_mlp(timestep_embedding(t, self.config["ch"][0])) + self.style(style)
        h = self.inp(x)
        hs = [h]
        for blk, att in self.down:
            h = blk(h, e) if isinstance(blk, ResBlock) else blk(h)
            if att is not None:
                h = att(h, ctx, ctx_mask)
            hs.append(h)
        h = self.mid[0](h, e)
        h = self.mid[1](h, ctx, ctx_mask)
        h = self.mid[2](h, e)
        for blk, att, upsample in self.up:
            h = blk(torch.cat([h, hs.pop()], 1), e)
            if att is not None:
                h = att(h, ctx, ctx_mask)
            if upsample is not None:
                h = upsample(h)
        return self.out(h)
