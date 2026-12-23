"""C1-AE: CreatorOne's own image autoencoder, trained from scratch.

v0.1: 128x128x3 image <-> 16x16x4 latent (8x downsampling, ch has 4 entries).
v0.3: 256x256x3 image <-> 16x16x16 latent (16x downsampling, ch has 5 entries): same latent grid for the denoiser,
twice the picture size. Each extra entry in ch adds one halving. A KL-regularised convolutional autoencoder.
Losses (train_ae.py): L1 + SSIM + a tiny KL term, plus an optional patch discriminator trained from scratch.
No pretrained perceptual network (no VGG / LPIPS), so nothing in it comes from anyone else's weights.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

from .layers import ResBlock, norm


class Encoder(nn.Module):
    def __init__(self, ch=(64, 128, 192, 256), zc=4):
        super().__init__()
        self.inp = nn.Conv2d(3, ch[0], 3, padding=1)
        blocks = []
        for i in range(len(ch) - 1):
            blocks += [ResBlock(ch[i], ch[i]), nn.Conv2d(ch[i], ch[i + 1], 3, stride=2, padding=1)]
        blocks += [ResBlock(ch[-1], ch[-1]), ResBlock(ch[-1], ch[-1])]
        self.blocks = nn.Sequential(*blocks)
        self.out = nn.Sequential(norm(ch[-1]), nn.SiLU(), nn.Conv2d(ch[-1], 2 * zc, 3, padding=1))

    def forward(self, x):
        return self.out(self.blocks(self.inp(x)))


class Decoder(nn.Module):
    def __init__(self, ch=(64, 128, 192, 256), zc=4):
        super().__init__()
        r = list(reversed(ch))
        self.inp = nn.Conv2d(zc, r[0], 3, padding=1)
        blocks = [ResBlock(r[0], r[0]), ResBlock(r[0], r[0])]
        for i in range(len(r) - 1):
            blocks += [nn.Upsample(scale_factor=2, mode="nearest"), nn.Conv2d(r[i], r[i + 1], 3, padding=1),
                       ResBlock(r[i + 1], r[i + 1])]
        self.blocks = nn.Sequential(*blocks)
        self.out = nn.Sequential(norm(r[-1]), nn.SiLU(), nn.Conv2d(r[-1], 3, 3, padding=1))

    def forward(self, z):
        return self.out(self.blocks(self.inp(z)))


class C1AutoEncoder(nn.Module):
    def __init__(self, ch=(64, 128, 192, 256), zc=4):
        super().__init__()
        self.config = {"ch": list(ch), "zc": zc}
        self.enc, self.dec = Encoder(ch, zc), Decoder(ch, zc)
        self.register_buffer("scale", torch.tensor(1.0))   # latent scale so latents have ~unit variance
        self.register_buffer("shift", torch.tensor(0.0))

    def encode_dist(self, x):
        mean, logvar = self.enc(x).chunk(2, dim=1)
        return mean, logvar.clamp(-20, 10)

    def encode(self, x, sample=False):
        mean, logvar = self.encode_dist(x)
        z = mean + torch.randn_like(mean) * torch.exp(0.5 * logvar) if sample else mean
        return (z - self.shift) * self.scale

    def decode(self, z):
        return self.dec(z / self.scale + self.shift).clamp(-1, 1)

    def forward(self, x):
        mean, logvar = self.encode_dist(x)
        z = mean + torch.randn_like(mean) * torch.exp(0.5 * logvar)
        return self.dec(z), mean, logvar


class PatchDiscriminator(nn.Module):
    """Small patch discriminator, trained from scratch alongside the autoencoder (optional)."""

    def __init__(self, ch=64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(3, ch, 4, 2, 1), nn.LeakyReLU(0.2),
            nn.Conv2d(ch, ch * 2, 4, 2, 1), nn.GroupNorm(8, ch * 2), nn.LeakyReLU(0.2),
            nn.Conv2d(ch * 2, ch * 4, 4, 2, 1), nn.GroupNorm(8, ch * 4), nn.LeakyReLU(0.2),
            nn.Conv2d(ch * 4, 1, 3, 1, 1))

    def forward(self, x):
        return self.net(x)


def ssim(a, b, c1=0.01 ** 2, c2=0.03 ** 2):
    """Mean SSIM on images in [-1, 1] with a 7x7 box window."""
    a, b = (a + 1) / 2, (b + 1) / 2
    mu_a, mu_b = F.avg_pool2d(a, 7, 1, 3), F.avg_pool2d(b, 7, 1, 3)
    sa = F.avg_pool2d(a * a, 7, 1, 3) - mu_a ** 2
    sb = F.avg_pool2d(b * b, 7, 1, 3) - mu_b ** 2
    sab = F.avg_pool2d(a * b, 7, 1, 3) - mu_a * mu_b
    s = ((2 * mu_a * mu_b + c1) * (2 * sab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (sa + sb + c2))
    return s.mean()


def psnr(a, b):
    mse = F.mse_loss((a + 1) / 2, (b + 1) / 2)
    return float(10 * torch.log10(1.0 / mse.clamp_min(1e-10)))
