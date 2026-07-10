# ROCm — bundled reference drop

This folder contains a curated subset of the **upstream ROCm develop branch**
(release tag `rocm-7.2.0`, snapshot dated 2026-07-07) that CreatorOne treats
as its **canonical AMD compute stack reference**.

**Attribution:** all files in this folder are Copyright © Advanced Micro
Devices, Inc., distributed under the MIT license (see `LICENSE`). Upstream:
[ROCm/ROCm](https://github.com/ROCm/ROCm) — the meta-repository that pins
every ROCm subproject via `manifest.xml`.

Nothing here is modified. This is a docs-only drop used as a runnable
build spec — no source is bundled or shipped as part of CreatorOne binaries.

## What's inside

| File | What it is | Why we keep it |
|------|------------|----------------|
| `UPSTREAM_README.md` | AMD's ROCm overview + core-components index | Canonical description of every math lib, ML lib, comms and profiler shipped with ROCm |
| `RELEASE.md` | ROCm 7.2.0 release notes | Concrete list of what's actually available *right now* — model support, driver requirements |
| `manifest.xml` | The `repo`-tool manifest listing every subproject | Ground truth for which upstream Git repos to clone when building ROCm from source |
| `docs/pytorch-compatibility.rst` | PyTorch ↔ ROCm compatibility matrix | Which PyTorch wheel to install for which ROCm version — critical for FramePack/Open-Sora/SD WebUI |
| `docs/compatibility-matrix.rst` | Full OS + hardware + ROCm version table | Verifies whether the user's box can host any given render node |
| `docs/gpu-arch.md` | GPU architecture overview (MI100/MI250/MI300/MI350) | Sizing guide — helps creators pick the right rented card |
| `LICENSE` | Upstream MIT license | Legal compliance |

## Why this drop exists in the repo

CreatorOne's entire self-hosted node story assumes an **AMD ROCm + Linux**
stack (see `../README.md` "Hardware openness ladder"). Every wrapper in
`../framepack_node/`, `../open_sora_node/` and the SD WebUI (AMDGPU fork)
Image Engine node auto-detects ROCm and installs the matching PyTorch wheel.

Rather than have creators chase multiple upstream repos every time they
provision a render box, we bundle AMD's own docs directly here so the
gpu_nodes folder is a self-contained deployment kit:

```
gpu_nodes/
├── rocm/           # ← THIS — the canonical AMD stack reference
├── framepack_node/ # ← inference wrapper that runs on ROCm
├── open_sora_node/ # ← inference wrapper that runs on ROCm
├── stage_node_template/
└── README.md       # ← operator's manual (points here for driver setup)
```

## Fast path for CreatorOne self-hosters

1. Read `../README.md` § "GPU box prerequisites — Path A" for the actual
   `amdgpu-install --usecase=rocm` command (verified against `manifest.xml`
   version 7.2.0).
2. Cross-check your GPU + OS combo against
   `docs/compatibility-matrix.rst` — if the row is green, everything in
   `gpu_nodes/` will work unchanged.
3. Consult `docs/pytorch-compatibility.rst` to pick the exact
   `--index-url https://download.pytorch.org/whl/rocm{X.Y}` for your ROCm
   version. The bootstrap scripts default to `rocm6.2`; update if your
   driver is newer.
4. If you need a specific ROCm subproject not built by
   `amdgpu-install` (e.g. `AMDMIGraphX` for lower-latency inference),
   `manifest.xml` gives you the upstream URL.

## Updating the drop

To refresh against a newer ROCm release, drop a fresh `ROCm-develop.zip`
back in this session — I'll re-run the curation and diff the changes.
The five files above are the only ones we track; everything else lives
upstream.
