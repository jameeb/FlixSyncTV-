# Docker Recipes — reusable GPU base images

Bundled snapshot of the upstream [snakers4/gpu-box-setup](https://github.com/snakers4/gpu-box-setup)
Dockerfile layer library. Small, battle-tested Dockerfiles that turn a
freshly-provisioned NVIDIA box into a PyTorch/Apex/Python-ready dev
environment — useful as an **alternative to `install.sh`** for teams that
prefer immutable container-based deployment.

## When to use these vs `install.sh`

| Path | When to pick |
|------|-------------|
| `../install.sh` | Rented GPU pod (RunPod, Vast.ai, Lambda) — mutable box, you need it live in 5 min |
| `docker_recipes/` (this folder) | Owned hardware, immutable infra, CI/CD pipelines, or you want reproducible base images across many boxes |

## What's inside

| Layer | Base | Purpose |
|-------|------|---------|
| `Layer0_gpu_base_apex_python.dockerfile` | `nvidia/cuda` | CUDA + Python + Apex mixed-precision |
| `Layer0_gpu_base_apex_python_pt12.dockerfile` | `nvidia/cuda` | Same, pinned to PyTorch 1.2 |
| `Layer1_libraries.dockerfile` | Layer0 | Common DL libs (numpy, pandas, scikit, opencv…) |
| `Dockerfile_basic` | Layer1 | Everything you need for training/inference dev |
| `Dockerfile_apex` | Layer1 | Extended with Apex-specific tooling |
| `Dockerfile_stt.dockerfile` | Layer1 | Speech-to-text stack — pair with the Voice Node |
| `Dockerfile_minimalist_python36.dockerfile` | slim | Lightweight (no CUDA) — for CPU-only utility containers |
| `Dockerfile_final.dockerfile` | Dockerfile_basic | Team dev image with editor tooling |

`UPSTREAM_README.md` is the original hardware/setup guide from the upstream
project — covers bare-metal assembly, drivers, Prometheus monitoring,
LAN cluster setup and disk management.

## CreatorOne integration

None of these are *required* to run CreatorOne nodes — the `install.sh`
handles everything on a bare Ubuntu box. But if you want:

* **Reproducible builds** — pin every node to a specific CUDA + PyTorch
  version by extending these Dockerfiles instead of relying on
  `install.sh`'s runtime detection.
* **Multi-tenant boxes** — run FramePack, Open-Sora, SD WebUI each in
  their own container built off `Dockerfile_basic`, avoiding
  cross-contamination of Python deps.
* **Air-gapped deploys** — pre-bake images with everything installed,
  ship them to disconnected environments.

Extend `Dockerfile_basic` and add the FramePack/Open-Sora wrapper
`server.py` next to it, then run:

```bash
docker build -t creatorone-motion-engine -f docker_recipes/dockerfile/Dockerfile_basic .
docker run -d --gpus all -p 8100:8100 \
  -v $PWD/../open_sora_node:/wrapper \
  creatorone-motion-engine \
  uvicorn server:app --host 0.0.0.0 --port 8100 --app-dir /wrapper
```

Then attach `http://YOUR_IP:8100` in **Studio → Nodes → Motion Engine**.

## Note on NVIDIA-only tooling

These Dockerfiles are **NVIDIA CUDA-based** (from 2020 — Nvidia-focused
era). For AMD ROCm boxes, use the bare-metal `install.sh` path or
extend from `rocm/pytorch` on Docker Hub instead. See `../rocm/README.md`.

## Attribution

Original repository: https://github.com/snakers4/gpu-box-setup
License: not explicitly stated upstream — treat as MIT-compatible
docs-only material. Snapshot dated 2020-07-28.
