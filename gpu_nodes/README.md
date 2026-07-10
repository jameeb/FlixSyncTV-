# CreatorOne v4.0 — GPU Node Wrappers

## Hardware openness ladder (read this first)

Wanting open source down to the silicon is the right instinct — here's what's
actually runnable today, most-open first:

| Option | Openness | Can it run this stack? |
|--------|----------|------------------------|
| **AMD GPU + ROCm** (RX 7900 / MI series) | Fully open-source driver + compute stack | ✅ Yes — PyTorch supports ROCm; FramePack/Open-Sora/GPUStack all work |
| **NVIDIA + open-gpu-kernel-modules** | Open kernel driver, proprietary userspace | ✅ Yes — best compatibility, what most guides assume |
| **Vortex (RISC-V GPGPU)** / **tiny-gpu** | 100% open hardware designs | ❌ No — research/education projects, ~1000× too slow, no PyTorch support |

If maximum openness matters most: buy an AMD card and use ROCm — the entire
software stack from kernel to PyTorch is open source, and every wrapper in this
folder runs on it unchanged (`pip install torch --index-url https://download.pytorch.org/whl/rocm6.2`).

Deployable inference wrappers for the CreatorOne Internal Routing Architecture.
Host any of these on a GPU machine (your own box, RunPod, Lambda Labs, Vast.ai),
then paste the public URL into **Studio → Nodes** (or set the env var on the
CreatorOne backend). The moment a node is attached, that pipeline stage goes
live; detach it and the stage falls back to simulation.

## Stage → Node map

| Pipeline stage       | Env var               | Open-source project(s)                          | Wrapper |
|----------------------|-----------------------|--------------------------------------------------|---------|
| Script Intelligence  | `SCRIPT_INTEL_ENDPOINT`| awesome-claude-prompts · NUMINA                 | `stage_node_template/` |
| Temporal Foundation  | `FRAMEPACK_ENDPOINT`  | FramePack (lllyasviel)                           | `framepack_node/` |
| First Frame Lock     | `FFGO_ENDPOINT`       | FFGO · MagiHuman · Lynx                          | `stage_node_template/` |
| Shot Planning        | `MULTISHOT_ENDPOINT`  | MultiShotMaster                                  | `stage_node_template/` |
| Timeline Control     | `REALISMOTION_ENDPOINT`| RealisMotion                                    | `stage_node_template/` |
| World Build          | `WORLD_BUILD_ENDPOINT`| Blender · BlenderGPT                             | `stage_node_template/` |
| Motion Engine        | `OPEN_SORA_ENDPOINT`  | Open-Sora · UniAnimate · Mocha · FastVideo       | `open_sora_node/` |
| Facial Intelligence  | `FACIAL_STACK_ENDPOINT`| Ovi · EmotionSync · OmniVoice · SyncMaster      | `stage_node_template/` |
| Score & Mix          | `HEARTLIB_ENDPOINT`   | HeartLib                                         | `stage_node_template/` |
| Continuity & Output  | `CONTINUITY_ENDPOINT` | SkyReels-V2 · LongLive · OpenXR SDK              | `stage_node_template/` |
| Image Engine         | `SD_WEBUI_ENDPOINT`   | Stable Diffusion WebUI (AMDGPU fork · A1111)     | external (SD WebUI API) |
| Preview Renderer     | `PREVIEW_RENDERER_ENDPOINT` | renderling · wgpu                          | external (WebGPU host) |
| Functions Node       | `FUNCTIONS_ENDPOINT`  | lambdachad/cloud · Wasmer                        | external (WASM host) |
| Voice Node           | `VOICE_NODE_ENDPOINT` | OmniVoice · Coqui XTTS · Piper                   | external (TTS host) |
| Data Layer           | `DATA_LAYER_ENDPOINT` | sudowing/service-engine                          | external (REST/GraphQL/gRPC) |

## Contracts

**Motion Engine node (video):**
```
GET  /health                    -> 200
POST /generate                  {prompt, resolution, num_seconds, aspect_ratio} -> {"job_id"}
GET  /status/{job_id}           -> {"status": "queued|running|completed|failed", "video_url"}
GET  /videos/{filename}         -> MP4 bytes
```

**All other stage nodes:**
```
GET  /health                    -> 200
POST /execute                   {stage, prompt, num_seconds} -> {"job_id"}
GET  /status/{job_id}           -> {"status": ..., "output": {...}}
```

## Image Engine (Stable Diffusion — storyboards & enhancements)

Self-hosted image generation replacing the built-in engine when attached.
Use the AMDGPU fork on ROCm, or upstream A1111 on NVIDIA:

```bash
# AMD (ROCm):
git clone https://github.com/lshqqytiger/stable-diffusion-webui-amdgpu && cd stable-diffusion-webui-amdgpu
./webui.sh --api --listen --port 7861
# NVIDIA:
git clone https://github.com/AUTOMATIC1111/stable-diffusion-webui && cd stable-diffusion-webui
./webui.sh --api --listen --port 7861
```

Attach in **Studio → Nodes → Image Engine** (`http://YOUR_IP:7861`). Storyboard
frames (txt2img) and enhancement passes (img2img) then render on your GPU;
detach and the built-in engine takes over again.

## Preview Renderer (real-time WebGPU scene preview)

Client-side, real-time PBR renderer for the Cinema Preview pane — loads GLTF
assets from the World Build stage and shows a lit scene while you iterate.
Pure open source, Rust + WebGPU (works on AMD ROCm/Vulkan out of the box):

```bash
# renderling — GPU-driven forward+ PBR renderer written in Rust
git clone https://github.com/schell/renderling && cd renderling
# builds as a native binary OR a WebAssembly module (see repo README).
# For a hosted preview server, expose an HTTP endpoint on port 7862 that:
#   GET  /health            -> 200
#   POST /render            {gltf_url, camera} -> {"job_id"}
#   GET  /status/{job_id}   -> {"status", "image_url"}
```

Attach in **Studio → Nodes → Preview Renderer** (`http://YOUR_IP:7862`). While
attached, the Cinema Preview pane pulls real WebGPU renders instead of the
built-in placeholder. Leave empty and the preview stays in simulation mode.
The underlying `wgpu` crate (https://github.com/gfx-rs/wgpu) is the shared
cross-platform WebGPU layer everything Rust + graphics uses today.

## Functions Node (self-hosted serverless WASM)

Run post-processing filters, custom plugins and pipeline hooks as self-hosted
WebAssembly functions — no vendor cloud, no lock-in. Bring your own compute:

```bash
# lambdachad/cloud — self-hosted cloud using Wasmer 4.0 (Rust + SvelteKit)
git clone https://github.com/lambdachad/cloud && cd cloud
nix develop
just dev                    # dev server on http://localhost:3000
# Upload .wasm functions via the SvelteKit UI. Each function exposes:
#   POST /functions/{name}  {payload} -> {result}
# Wrap that behind a small server that exposes /health, /execute, /status
# following the "All other stage nodes" contract above.
```

Attach in **Studio → Nodes → Functions Node** (`http://YOUR_IP:PORT`).
Any WASM function you deploy there becomes callable as a CreatorOne plugin —
LUT bakes, colour graders, subtitle burn-ins, custom watermarks, whatever you
want. Detach and CreatorOne skips the hook.

## Voice Node (self-hosted TTS & voice cloning)

Completes the media trifecta (Image Engine · Motion Engine · Voice Node).
Runs open-source text-to-speech / voice-cloning models on your own GPU —
narration, character voices, dubbing — no third-party voice API required.

Two supported contracts (the adapter auto-detects):

```
# A. Coqui-XTTS style — synchronous
POST /api/tts        {text, voice, language}    -> audio/wav bytes

# B. Async job style — used by heavier stacks (OmniVoice, etc.)
POST /synthesize     {text, voice, language}    -> {"job_id"}
GET  /status/{id}                                -> {"status", "audio_url"}
GET  /health                                     -> 200
```

Recommended open-source stacks:

```bash
# Coqui XTTS (multi-lingual, voice cloning, fastest to deploy):
git clone https://github.com/coqui-ai/TTS && cd TTS
pip install TTS
python -m TTS.server.server --model_name tts_models/multilingual/multi-dataset/xtts_v2 \
  --port 5002 --use_cuda true
# then wrap /api/tts on port 5002 into an /api/tts endpoint on 8102 (or expose 5002 directly)

# OmniVoice (Chinese + English, k2-fsa stack):
git clone https://github.com/k2-fsa/OmniVoice && cd OmniVoice
# follow their README for the async /synthesize server on port 8103

# Piper (rhasspy, tiny footprint, great for embedded/edge):
git clone https://github.com/rhasspy/piper && cd piper
# ships a simple HTTP server — expose /api/tts on port 5001
```

Attach in **Studio → Nodes → Voice Node** (`http://YOUR_IP:PORT`). While
attached, any CreatorOne module calling `voice_service.synthesize()` renders
narration on your own GPU; detach and the feature is skipped (no third-party
fallback — voice generation is 100% opt-in and 100% self-hosted).

## Data Layer Node (self-hosted REST/GraphQL/gRPC over your own DB)

For creators who want to bring their own production data — character sheets,
prop libraries, shot notes, cast databases, canonical worldbuilding facts —
into CreatorOne without shipping it to any SaaS. `service-engine` auto-
provisions **REST**, **GraphQL** and **gRPC** endpoints (with full JOI
validation, OpenAPI docs, gRPC .proto and GraphQL SDL) directly on top of
your Postgres / MySQL / SQLite / MSSQL / RedShift / Oracle DB.

```bash
# Fastest path — the official prebuilt Docker container:
docker run -d --name service-engine \
  -e DB_HOST=... -e DB_USER=... -e DB_PASSWORD=... \
  -e DB_DATABASE=... -e DB_DIALECT=pg \
  -p 8080:8080 -p 50051:50051 \
  sudowing/service-engine:latest

# Then verify the auto-generated docs:
curl http://YOUR_IP:8080/healthz     # health check
curl http://YOUR_IP:8080/openapi     # OpenAPI 3 spec (all your tables/views)
curl http://YOUR_IP:8080/schema      # GraphQL SDL
curl http://YOUR_IP:8080/proto       # gRPC .proto
```

Attach in **Studio → Nodes → Data Layer** (`http://YOUR_IP:8080`). While
attached, CreatorOne can pull reference data (characters, props, canonical
lore) into script intelligence prompts and cast planning without any of it
touching an external service. Detach and the module ignores the layer.
Bonus: `service-engine` gives you PostGIS spatial queries for free — useful
if your worldbuilding uses geographical anchors.

## GPU cluster management (GPUStack)

For multiple GPU machines — or to serve your own open LLM — use GPUStack
(https://github.com/gpustack/gpustack), an open-source GPU cluster manager
with an OpenAI-compatible API:

```bash
# On the main GPU machine:
curl -sfL https://get.gpustack.ai | sh -
# UI at http://YOUR_IP:80 — deploy an open model (e.g. Qwen2.5-7B-Instruct)
# Add more GPU machines as workers with the token it prints.
```

Then attach it as the **Script Intelligence** node in Studio → Nodes
(endpoint `http://YOUR_IP`). CreatorOne will:
* discover the served model automatically (or pin one via `SCRIPT_INTEL_MODEL`),
* authenticate with `SCRIPT_INTEL_API_KEY` if you created an API key,
* run scene breakdown / shot planning on YOUR self-hosted LLM instead of any
  third-party service. Detach it and the built-in engine takes over again.

Your FramePack / Open-Sora wrapper nodes can run on the same machines GPUStack
manages — GPUStack handles the LLM serving; the wrappers handle video stages.

## Self-hosted storage (Asset Vault)

CreatorOne can mirror every generated asset (renders, storyboards, enhancements)
to your own Nextcloud — fully self-hosted, tied to no one:

```bash
# On any server (2GB RAM is enough) — Nextcloud All-in-One:
docker run -d --name nextcloud-aio-mastercontainer \
  -p 80:80 -p 8080:8080 -p 8443:8443 \
  -v nextcloud_aio_mastercontainer:/mnt/docker-aio-config \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  ghcr.io/nextcloud-releases/all-in-one:latest
# then finish setup at https://YOUR_IP:8443, create a user,
# and generate an app password (Settings → Security → Devices & sessions)
```

Connect it in **Studio → Nodes → Asset Vault**: paste the Nextcloud URL,
username and app password. Assets land under `CreatorOne/{renders,storyboards,enhancements}/`.

## GPU box prerequisites (open-source driver stack)

Before hosting any node, prepare the GPU machine itself.

### Path A — AMD + ROCm (fully open source, recommended)

```bash
# Ubuntu 22.04/24.04 — ROCm (https://github.com/ROCm/ROCm):
wget https://repo.radeon.com/amdgpu-install/latest/ubuntu/jammy/amdgpu-install_6.2.60204-1_all.deb
sudo apt install ./amdgpu-install_*.deb
sudo amdgpu-install --usecase=rocm
sudo usermod -aG render,video $USER && sudo reboot
rocm-smi        # verify the GPU is visible after reboot
```

Every wrapper in this folder auto-detects ROCm and installs the matching
PyTorch. GPUStack also supports AMD GPUs out of the box.
Note: no display server is needed — ROCm compute is fully headless
(X11/Wayland display drivers like xf86-video-amdgpu are for desktop monitors
only and play no role on render nodes).

**Bundled ROCm reference:** the `rocm/` subfolder contains the curated
ROCm 7.2.0 meta-repository drop (`README`, `manifest.xml`, PyTorch/JAX/TF
compatibility matrices, GPU architecture guide). Cross-check your box
against `rocm/docs/compatibility-matrix.rst` before installing; pick the
matching PyTorch wheel from `rocm/docs/pytorch-compatibility.rst`. See
`rocm/README.md` for the full attribution and usage guide.

### Path B — NVIDIA with open kernel modules

```bash
# Open-source NVIDIA kernel modules (Turing+ GPUs: RTX 20xx and newer)
git clone https://github.com/NVIDIA/open-gpu-kernel-modules
cd open-gpu-kernel-modules && make modules -j$(nproc) && sudo make modules_install
# then install the matching userspace CUDA toolkit and reboot
nvidia-smi   # verify the GPU is visible before running any node
```

Cloud GPU providers (RunPod, Lambda, Vast.ai) ship drivers pre-installed — skip
this section there.

## One-command install (all nodes on one box)

Prefer this over the per-node quickstarts below if you're setting up a
fresh GPU box. It detects hardware, installs the driver + correct PyTorch
wheel, spins up every wrapper, and auto-registers each endpoint with
your Studio in one step:

```bash
git clone https://github.com/<your-repo>.git && cd <your-repo>/gpu_nodes
bash install.sh --studio https://your-studio.example.com \
                --host YOUR_PUBLIC_IP
```

Flags: `--skip-driver`, `--skip-video`, `--skip-image`, `--skip-voice`,
`--skip-llm`, `--port-base 8100`, `--token JWT`. Idempotent — safe to
re-run. Full argument list: `bash install.sh --help`.

## Reference bundles (curated upstream docs)

Every self-host component has a bundled docs drop inside `gpu_nodes/`
so operators can verify hardware/version compatibility without leaving
the repo. All are docs-only (no vendor source), fully attributed, tiny:

| Folder | Upstream | Purpose |
|--------|----------|---------|
| `rocm/` | [ROCm/ROCm](https://github.com/ROCm/ROCm) @ v7.2.0 | AMD driver + PyTorch wheel matrix + GPU arch guide |
| `gpustack/` | [gpustack/gpustack](https://github.com/gpustack/gpustack) | Script Intelligence LLM cluster manager — README + quickstart + multi-node install |
| `docker_recipes/` | [snakers4/gpu-box-setup](https://github.com/snakers4/gpu-box-setup) | Reproducible NVIDIA Dockerfiles (Layer0/Layer1 pattern) as an alternative to `install.sh` |

## Quick start (Motion Engine on a GPU box)

```bash
# 1. Install Open-Sora (needs >= 24GB VRAM for full quality)
git clone https://github.com/hpcaitech/Open-Sora && cd Open-Sora && pip install -e .

# 2. Run the wrapper next to it
pip install fastapi uvicorn
OPEN_SORA_DIR=/path/to/Open-Sora uvicorn server:app --host 0.0.0.0 --port 8100 \
  --app-dir /path/to/gpu_nodes/open_sora_node

# 3. Expose port 8100 publicly (or via tunnel), then in CreatorOne:
#    Studio → Nodes → Motion Engine → paste http://YOUR_IP:8100 → Save
```

## Quick start (FramePack / Temporal Foundation)

**One-command bootstrap** (on the GPU machine, after copying this folder there):

```bash
bash framepack_node/bootstrap.sh
# prints the endpoint URL to paste into Studio → Nodes → Temporal Foundation
```

Manual steps if you prefer:

```bash
# 1. Install FramePack (works from ~6GB VRAM)
git clone https://github.com/lllyasviel/FramePack && cd FramePack && pip install -r requirements.txt
python demo_gradio.py --port 7860        # keep running

# 2. Run the wrapper
pip install fastapi uvicorn gradio_client pillow
FRAMEPACK_GRADIO_URL=http://127.0.0.1:7860 uvicorn server:app --host 0.0.0.0 --port 8101 \
  --app-dir /path/to/gpu_nodes/framepack_node

# 3. Studio → Nodes → Temporal Foundation → paste http://YOUR_IP:8101 → Save
```

### Renting a GPU (if you don't own one)

RunPod example (~$0.20-0.40/hr gets a 16GB card, more than enough):
1. runpod.io → Deploy → choose an RTX A4000/3090 pod with the PyTorch template.
2. In pod settings, expose TCP port **8101**.
3. Open the pod terminal, upload this `gpu_nodes/` folder (or clone your repo after
   using "Save to GitHub" in Emergent), then `bash framepack_node/bootstrap.sh`.
4. Copy the printed URL (use RunPod's public TCP proxy address for port 8101)
   into **Studio → Nodes → Temporal Foundation** and Save.
   The green health check confirms the stage is live.

## Any other subsystem

Copy `stage_node_template/server.py`, implement `run_stage()` with the real
project's inference call, and run it. The contract is already handled.
