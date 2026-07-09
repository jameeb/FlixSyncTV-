#!/usr/bin/env bash
# CreatorOne — FramePack node bootstrap (run ON the GPU machine, ~6GB VRAM min)
# Usage: bash bootstrap.sh          (expects server.py next to this script)
set -euo pipefail

WORKDIR="${WORKDIR:-$HOME/creatorone-framepack}"
NODE_PORT="${NODE_PORT:-8101}"
GRADIO_PORT="${GRADIO_PORT:-7860}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> [1/5] Checking GPU"
GPU_VENDOR=""
if command -v rocm-smi >/dev/null && rocm-smi --showproductname >/dev/null 2>&1; then
  GPU_VENDOR="amd"
  rocm-smi --showproductname
elif command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null; then
  GPU_VENDOR="nvidia"
else
  echo "ERROR: no GPU visible. Install drivers first:"
  echo "  AMD:    ROCm — https://rocm.docs.amd.com (amdgpu-install --usecase=rocm)"
  echo "  NVIDIA: open-gpu-kernel-modules + CUDA toolkit"
  exit 1
fi
echo "    GPU vendor: $GPU_VENDOR"

echo "==> [2/5] Cloning FramePack"
mkdir -p "$WORKDIR" && cd "$WORKDIR"
[ -d FramePack ] || git clone https://github.com/lllyasviel/FramePack.git
cd FramePack

echo "==> [3/5] Installing dependencies"
python3 -m venv venv 2>/dev/null || true
source venv/bin/activate
pip install --upgrade pip -q
if [ "$GPU_VENDOR" = "amd" ]; then
  pip install torch torchvision --index-url https://download.pytorch.org/whl/rocm6.2 -q
else
  pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124 -q
fi
pip install -r requirements.txt -q
pip install fastapi uvicorn gradio_client pillow -q
command -v ffmpeg >/dev/null || { sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg; }

echo "==> [4/5] Starting FramePack gradio backend on :$GRADIO_PORT (first run downloads ~30GB of weights)"
nohup python demo_gradio.py --port "$GRADIO_PORT" > "$WORKDIR/framepack.log" 2>&1 &
echo "    waiting for gradio to come up..."
for i in $(seq 1 120); do
  curl -sf "http://127.0.0.1:$GRADIO_PORT" >/dev/null && break
  sleep 5
done

echo "==> [5/5] Starting CreatorOne node wrapper on :$NODE_PORT"
cp "$SCRIPT_DIR/server.py" "$WORKDIR/server.py"
cd "$WORKDIR"
FRAMEPACK_GRADIO_URL="http://127.0.0.1:$GRADIO_PORT" nohup uvicorn server:app \
  --host 0.0.0.0 --port "$NODE_PORT" > "$WORKDIR/node.log" 2>&1 &
sleep 3
curl -sf "http://127.0.0.1:$NODE_PORT/health" && echo "" || { echo "Node failed — see $WORKDIR/node.log"; exit 1; }

PUBLIC_IP=$(curl -sf ifconfig.me || echo "YOUR_PUBLIC_IP")
echo ""
echo "──────────────────────────────────────────────────────"
echo " FramePack node is LIVE."
echo " Attach it in CreatorOne:  Studio → Nodes → Temporal Foundation"
echo " Endpoint URL:             http://$PUBLIC_IP:$NODE_PORT"
echo " (Make sure port $NODE_PORT is open / exposed on this machine)"
echo " Logs: $WORKDIR/framepack.log · $WORKDIR/node.log"
echo "──────────────────────────────────────────────────────"
