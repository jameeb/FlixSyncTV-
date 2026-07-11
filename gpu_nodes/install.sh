#!/usr/bin/env bash
# ==============================================================================
# CreatorOne — one-command self-host installer
# ==============================================================================
# Turns any Linux GPU box (rented or owned, AMD or NVIDIA) into a fully-live
# CreatorOne node stack in one paste. Idempotent — safe to re-run.
#
# What it does, in order:
#   1. Detect hardware (AMD ROCm vs NVIDIA CUDA vs CPU-only)
#   2. Install driver stack (Path A: ROCm, Path B: CUDA) — unless --skip-driver
#   3. Install the correct PyTorch wheel (verified against rocm/docs/)
#   4. Set up all wrappers on assigned ports (systemd or nohup)
#   5. Auto-register every reachable endpoint with your CreatorOne Studio
#      via PUT /api/director/nodes/{stage_id}
#
# Usage:
#   bash install.sh --studio https://your-studio.example.com \
#                   [--host PUBLIC_IP] [--token JWT] \
#                   [--skip-driver] [--skip-video] [--skip-image] \
#                   [--skip-voice] [--skip-llm] [--port-base 8100]
# ==============================================================================

set -euo pipefail
trap 'echo "❌ install.sh failed at line $LINENO — see log above." >&2' ERR

# ---- 1. Args & defaults -----------------------------------------------------
STUDIO_URL=""
PUBLIC_HOST=""
STUDIO_TOKEN=""
SKIP_DRIVER=0
SKIP_VIDEO=0
SKIP_IMAGE=0
SKIP_VOICE=0
SKIP_LLM=0
SKIP_MODELS=0
PORT_BASE=8100
WORKDIR="${CREATORONE_WORKDIR:-$HOME/creatorone-nodes}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --studio)     STUDIO_URL="$2"; shift 2;;
    --host)       PUBLIC_HOST="$2"; shift 2;;
    --token)      STUDIO_TOKEN="$2"; shift 2;;
    --skip-driver) SKIP_DRIVER=1; shift;;
    --skip-video)  SKIP_VIDEO=1; shift;;
    --skip-image)  SKIP_IMAGE=1; shift;;
    --skip-voice)  SKIP_VOICE=1; shift;;
    --skip-llm)    SKIP_LLM=1; shift;;
    --skip-models) SKIP_MODELS=1; shift;;
    --port-base)  PORT_BASE="$2"; shift 2;;
    --workdir)    WORKDIR="$2"; shift 2;;
    -h|--help)    grep '^# ' "$0" | sed 's/^# //'; exit 0;;
    *) echo "Unknown flag: $1"; exit 2;;
  esac
done

mkdir -p "$WORKDIR" && cd "$WORKDIR"
LOG="$WORKDIR/install.log"
: > "$LOG"

banner() { printf '\n\033[1;36m▓▓▓ %s ▓▓▓\033[0m\n' "$*"; }
ok()     { printf '  \033[32m✓\033[0m %s\n' "$*"; }
warn()   { printf '  \033[33m⚠\033[0m %s\n' "$*"; }
step()   { printf '  \033[36m→\033[0m %s\n' "$*"; }
run()    { echo "+ $*" >>"$LOG"; "$@" >>"$LOG" 2>&1; }

banner "CreatorOne Node Installer — v1.0"
step "workdir: $WORKDIR"
step "log:     $LOG"

# ---- 2. Hardware detection --------------------------------------------------
banner "1/5  Hardware detection"
HW="cpu"
PT_WHEEL="https://download.pytorch.org/whl/cpu"

if command -v rocm-smi >/dev/null 2>&1 && rocm-smi >/dev/null 2>&1; then
  HW="rocm"
  # ROCm version → PyTorch wheel (per rocm/docs/pytorch-compatibility.rst)
  ROCM_VER=$(rocm-smi --showversion 2>/dev/null | grep -oP 'ROCm v?\K[0-9]+\.[0-9]+' | head -1 || echo "6.2")
  PT_WHEEL="https://download.pytorch.org/whl/rocm${ROCM_VER}"
  ok "AMD ROCm ${ROCM_VER} detected — PyTorch wheel: ${PT_WHEEL}"
elif command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
  HW="cuda"
  # Default to CUDA 12.4 wheel — good balance for RTX 30xx/40xx/A-series
  PT_WHEEL="https://download.pytorch.org/whl/cu124"
  ok "NVIDIA GPU detected — PyTorch wheel: ${PT_WHEEL}"
else
  warn "No GPU detected — video/image nodes will run on CPU (slow but functional)"
fi

# ---- 3. Driver install (optional) -------------------------------------------
if [[ $SKIP_DRIVER -eq 0 && $HW == "cpu" ]]; then
  banner "2/5  Driver install (attempting AMD ROCm)"
  step "no GPU visible — installing AMD ROCm (requires sudo, reboot after)"
  if command -v apt >/dev/null 2>&1; then
    OS_CODENAME=$(lsb_release -cs 2>/dev/null || echo "jammy")
    step "Ubuntu ${OS_CODENAME} detected — downloading amdgpu-install"
    if run wget -q "https://repo.radeon.com/amdgpu-install/latest/ubuntu/${OS_CODENAME}/amdgpu-install_6.2.60204-1_all.deb" -O /tmp/amdgpu-install.deb; then
      run sudo apt-get install -y /tmp/amdgpu-install.deb
      run sudo amdgpu-install --usecase=rocm --no-dkms -y
      run sudo usermod -aG render,video "$USER"
      warn "ROCm installed. \033[1mREBOOT\033[0m then re-run this script."
      exit 0
    else
      warn "amdgpu-install download failed — install ROCm manually and re-run."
    fi
  else
    warn "Non-apt distro — install ROCm/CUDA per your distro docs, then re-run."
  fi
else
  [[ $SKIP_DRIVER -eq 1 ]] && step "driver install skipped (--skip-driver)"
fi

# ---- 4. Base deps -----------------------------------------------------------
banner "2/5  Base dependencies"
step "python3, venv, git, curl, ffmpeg"
if command -v apt >/dev/null 2>&1; then
  run sudo apt-get update
  run sudo apt-get install -y python3 python3-venv python3-pip git curl ffmpeg build-essential
elif command -v dnf >/dev/null 2>&1; then
  run sudo dnf install -y python3 python3-virtualenv git curl ffmpeg gcc make
fi
ok "system packages ready"

# One shared venv for all wrappers
VENV="$WORKDIR/venv"
if [[ ! -d "$VENV" ]]; then
  step "creating shared venv at $VENV"
  run python3 -m venv "$VENV"
fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"
run pip install --upgrade pip wheel
run pip install fastapi uvicorn gradio_client pillow httpx
step "installing torch from $PT_WHEEL"
run pip install torch torchvision --index-url "$PT_WHEEL"
ok "python env ready"

# ---- 5. Host detection for auto-register -----------------------------------
if [[ -z "$PUBLIC_HOST" ]]; then
  PUBLIC_HOST=$(curl -s https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')
  step "auto-detected public host: $PUBLIC_HOST (override with --host)"
fi

# Track the endpoints we'll register at the end.
declare -A REGISTER=()

# ---- Helper to start a wrapper as nohup background process -----------------
start_wrapper() {
  local name="$1" port="$2" appdir="$3" envprefix="$4"
  local pidfile="$WORKDIR/$name.pid"
  if [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
    ok "$name already running (pid $(cat "$pidfile"))"
    return
  fi
  step "starting $name on port $port"
  # shellcheck disable=SC2086
  nohup env $envprefix "$VENV/bin/uvicorn" server:app \
    --host 0.0.0.0 --port "$port" --app-dir "$appdir" \
    >"$WORKDIR/$name.log" 2>&1 &
  echo $! >"$pidfile"
  sleep 2
  ok "$name up (pid $(cat "$pidfile"), log: $WORKDIR/$name.log)"
}

# ---- 6. Motion Engine (Open-Sora) + Temporal Foundation (FramePack) --------
GPU_NODES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

banner "3/5  Media wrappers"
if [[ $SKIP_VIDEO -eq 0 ]]; then
  # FramePack — Temporal Foundation (lower VRAM, ~6GB works)
  if [[ ! -d "$WORKDIR/FramePack" ]]; then
    step "cloning FramePack (lllyasviel)"
    run git clone https://github.com/lllyasviel/FramePack "$WORKDIR/FramePack"
    run pip install -r "$WORKDIR/FramePack/requirements.txt"
  fi
  start_wrapper "framepack" "$((PORT_BASE + 1))" \
    "$GPU_NODES_DIR/framepack_node" \
    "FRAMEPACK_GRADIO_URL=http://127.0.0.1:7860"
  REGISTER[temporal_foundation]="http://${PUBLIC_HOST}:$((PORT_BASE + 1))"

  # Open-Sora — Motion Engine (needs >=24GB VRAM for full quality)
  if [[ ! -d "$WORKDIR/Open-Sora" ]]; then
    step "cloning Open-Sora (hpcaitech)"
    run git clone https://github.com/hpcaitech/Open-Sora "$WORKDIR/Open-Sora"
    run pip install -e "$WORKDIR/Open-Sora"
  fi
  start_wrapper "open_sora" "$PORT_BASE" \
    "$GPU_NODES_DIR/open_sora_node" \
    "OPEN_SORA_DIR=$WORKDIR/Open-Sora"
  REGISTER[motion_engine]="http://${PUBLIC_HOST}:${PORT_BASE}"
else
  step "video wrappers skipped (--skip-video)"
fi

# ---- 7. Image Engine (SD WebUI — AMDGPU fork if ROCm) ----------------------
if [[ $SKIP_IMAGE -eq 0 ]]; then
  local_sd_dir="$WORKDIR/stable-diffusion-webui"
  if [[ ! -d "$local_sd_dir" ]]; then
    if [[ $HW == "rocm" ]]; then
      step "cloning SD WebUI (AMDGPU fork — lshqqytiger)"
      run git clone https://github.com/lshqqytiger/stable-diffusion-webui-amdgpu "$local_sd_dir"
    else
      step "cloning SD WebUI (AUTOMATIC1111)"
      run git clone https://github.com/AUTOMATIC1111/stable-diffusion-webui "$local_sd_dir"
    fi
  fi
  sd_port=$((PORT_BASE + 2))
  sd_pidfile="$WORKDIR/sd_webui.pid"
  if [[ -f "$sd_pidfile" ]] && kill -0 "$(cat "$sd_pidfile")" 2>/dev/null; then
    ok "SD WebUI already running (pid $(cat "$sd_pidfile"))"
  else
    step "launching SD WebUI on port $sd_port (--api mode)"
    nohup bash "$local_sd_dir/webui.sh" --api --listen --port "$sd_port" --skip-torch-cuda-test \
      >"$WORKDIR/sd_webui.log" 2>&1 &
    echo $! >"$sd_pidfile"
    ok "SD WebUI up (first-boot model download can take ~5min, log: $WORKDIR/sd_webui.log)"
  fi
  REGISTER[image_engine]="http://${PUBLIC_HOST}:${sd_port}"
else
  step "image engine skipped (--skip-image)"
fi

# ---- 8. Voice Node (Coqui XTTS) --------------------------------------------
if [[ $SKIP_VOICE -eq 0 ]]; then
  step "installing Coqui XTTS (multi-lingual, voice cloning)"
  run pip install TTS
  voice_port=$((PORT_BASE + 3))
  voice_pidfile="$WORKDIR/voice_node.pid"
  if [[ -f "$voice_pidfile" ]] && kill -0 "$(cat "$voice_pidfile")" 2>/dev/null; then
    ok "Coqui XTTS already running (pid $(cat "$voice_pidfile"))"
  else
    step "launching XTTS on port $voice_port"
    tts_cuda_flag="false"; [[ $HW == "cuda" || $HW == "rocm" ]] && tts_cuda_flag="true"
    nohup python -m TTS.server.server \
      --model_name "tts_models/multilingual/multi-dataset/xtts_v2" \
      --port "$voice_port" --use_cuda "$tts_cuda_flag" \
      >"$WORKDIR/voice_node.log" 2>&1 &
    echo $! >"$voice_pidfile"
    sleep 3
    ok "XTTS up (first-boot model download ~2GB, log: $WORKDIR/voice_node.log)"
  fi
  REGISTER[voice_node]="http://${PUBLIC_HOST}:${voice_port}"
else
  step "voice node skipped (--skip-voice)"
fi

# ---- 9. Script Intelligence (GPUStack — OpenAI-compatible LLM host) --------
if [[ $SKIP_LLM -eq 0 ]]; then
  if ! command -v gpustack >/dev/null 2>&1; then
    step "installing GPUStack (self-hosted OpenAI-compatible LLM cluster)"
    run curl -sfL https://get.gpustack.ai | sh -s -
  fi
  step "GPUStack UI: http://${PUBLIC_HOST}:80  — deploy a model, grab API key"
  REGISTER[script_intelligence]="http://${PUBLIC_HOST}"
else
  step "LLM node skipped (--skip-llm)"
fi

# ---- 10. Pinned Kaggle models — auto-fetch via kagglehub ------------------
if [[ $SKIP_MODELS -eq 0 && -n "$STUDIO_URL" ]]; then
  banner "4/5  Pinned Kaggle models (via kagglehub)"
  step "installing kagglehub"
  run pip install kagglehub
  step "fetching pinned model handles from $STUDIO_URL"
  AUTH_HEADER_OPTS=()
  [[ -n "$STUDIO_TOKEN" ]] && AUTH_HEADER_OPTS=(-H "Authorization: Bearer $STUDIO_TOKEN")
  MODEL_HANDLES=$(curl -sS "${AUTH_HEADER_OPTS[@]}" "$STUDIO_URL/api/gpu/rotation/models" \
                    | python3 -c "import json,sys; d=json.load(sys.stdin); print(' '.join(m['handle'] for m in d.get('models', [])))" 2>/dev/null || echo "")
  if [[ -z "$MODEL_HANDLES" ]]; then
    step "no models pinned in Studio — skipping"
  else
    export KAGGLE_USERNAME="${KAGGLE_USERNAME:-}"
    export KAGGLE_KEY="${KAGGLE_API_TOKEN:-${KAGGLE_KEY:-}}"
    if [[ -z "$KAGGLE_USERNAME" || -z "$KAGGLE_KEY" ]]; then
      warn "KAGGLE_USERNAME / KAGGLE_KEY not set — export them before running to enable model downloads"
    else
      for handle in $MODEL_HANDLES; do
        step "kagglehub.model_download($handle)"
        python3 - <<PYEOF
import kagglehub, sys
try:
    p = kagglehub.model_download("$handle")
    print(f"  saved to {p}")
except Exception as e:
    print(f"  FAILED: {e}", file=sys.stderr)
PYEOF
      done
    fi
  fi
else
  [[ $SKIP_MODELS -eq 1 ]] && step "pinned model fetch skipped (--skip-models)"
fi

# ---- 11. Auto-register with Studio -----------------------------------------
banner "5/6  Auto-register with CreatorOne Studio"
if [[ -z "$STUDIO_URL" ]]; then
  warn "no --studio URL provided — skipping auto-register."
  warn "endpoints to paste into Studio → Nodes:"
  for stage in "${!REGISTER[@]}"; do
    printf '    %-24s %s\n' "$stage" "${REGISTER[$stage]}"
  done
else
  step "registering ${#REGISTER[@]} endpoints with $STUDIO_URL"
  AUTH_HEADER=()
  [[ -n "$STUDIO_TOKEN" ]] && AUTH_HEADER=(-H "Authorization: Bearer $STUDIO_TOKEN")

  for stage in "${!REGISTER[@]}"; do
    ep="${REGISTER[$stage]}"
    resp=$(curl -sS -X PUT "$STUDIO_URL/api/director/nodes/$stage" \
      -H "Content-Type: application/json" "${AUTH_HEADER[@]}" \
      -d "{\"endpoint\":\"$ep\"}" || echo '{"error":"unreachable"}')
    if echo "$resp" | grep -q '"attached":true'; then
      reachable=$(echo "$resp" | grep -oP '"reachable":\K[a-z]+')
      case "$reachable" in
        true)  ok "$stage → $ep (LIVE)";;
        false) warn "$stage → $ep (registered but /health not responding yet — will retry as node warms up)";;
        *)     ok "$stage → $ep (registered)";;
      esac
    else
      warn "$stage failed: $resp"
    fi
  done
fi

# ---- 12. Wrap up ------------------------------------------------------------
banner "6/6  Done"
ok "workdir: $WORKDIR"
ok "logs:    $WORKDIR/*.log"
ok "pids:    $WORKDIR/*.pid"
echo
echo "To stop everything:"
echo "  for p in $WORKDIR/*.pid; do kill \$(cat \$p) 2>/dev/null; done"
echo
echo "To re-run (idempotent — skips already-running wrappers):"
echo "  bash $0 --studio $STUDIO_URL"
echo
ok "CreatorOne node stack is up. Check Studio → Status for green dots."
