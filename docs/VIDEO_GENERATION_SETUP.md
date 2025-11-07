# Video Generation Suite Setup Guide

This guide provides comprehensive instructions for setting up all 11 open-source video generation models with AMD GPU/ROCm support.

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [ROCm Installation](#rocm-installation)
3. [Model Installation](#model-installation)
4. [GPU Configuration](#gpu-configuration)
5. [Model Details](#model-details)
6. [Troubleshooting](#troubleshooting)

## Prerequisites

### Hardware Requirements
- **AMD GPU**: Radeon RX 6000/7000 series or AMD Instinct MI series
- **VRAM**: 24-80GB depending on model (see individual model requirements)
- **System RAM**: 32GB minimum, 64GB recommended
- **Storage**: 200GB+ free space for all models

### Software Requirements
- **OS**: Ubuntu 22.04 LTS or Ubuntu 24.04 LTS (recommended)
- **Python**: 3.10 or 3.11
- **ROCm**: 6.2.4 or later
- **PyTorch**: 2.5+ with ROCm support

## ROCm Installation

### Step 1: Install ROCm

```bash
# Add ROCm repository
wget -q -O - https://repo.radeon.com/rocm/rocm.gpg.key | sudo apt-key add -
echo 'deb [arch=amd64] https://repo.radeon.com/rocm/apt/6.2.4 jammy main' | sudo tee /etc/apt/sources.list.d/rocm.list

# Update and install
sudo apt update
sudo apt install rocm-dkms rocm-dev rocm-libs

# Add user to groups
sudo usermod -a -G video $USER
sudo usermod -a -G render $USER

# Reboot
sudo reboot
```

### Step 2: Verify ROCm Installation

```bash
# Check GPU is detected
rocm-smi

# Check ROCm version
rocminfo | grep "gfx"
```

### Step 3: Install PyTorch with ROCm

```bash
# Create virtual environment
python3.10 -m venv videogen_env
source videogen_env/bin/activate

# Install PyTorch with ROCm 6.2
pip3 install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/rocm6.2

# Verify GPU support
python3 -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0))"
```

## Model Installation

### Required Python Packages

```bash
pip install diffusers transformers accelerate safetensors
pip install opencv-python pillow numpy
pip install huggingface_hub
```

### HuggingFace Authentication

```bash
# Login to HuggingFace
huggingface-cli login
```

### Download Models

Create a models directory:
```bash
mkdir -p ~/models/video-generation
cd ~/models/video-generation
```

#### 1. LTX Studio (LTX-Video)
```bash
# Download model (approx 30GB)
git lfs install
git clone https://huggingface.co/Lightricks/LTX-Video ltx-video

# Or use Python API
python3 << EOF
from diffusers import LTXVideoPipeline
pipeline = LTXVideoPipeline.from_pretrained(
    "Lightricks/LTX-Video",
    cache_dir="./ltx-video"
)
EOF
```

**Requirements:**
- VRAM: 24GB (FP16) / 40GB (FP32)
- Parameters: 13B
- Generation Time: 2-5 min for 5s @ 720p

#### 2. WAN 2.2
```bash
# Download WAN 2.2 model (approx 35GB)
git clone https://huggingface.co/Wan-AI/Wan2.2 wan-2.2
```

**Requirements:**
- VRAM: 24GB (quantized) / 48GB (full)
- Parameters: 14B + MoE
- Generation Time: 3-6 min for 5s @ 720p

#### 3. UniAnimate-DiT
```bash
# Download UniAnimate-DiT (approx 30GB)
git clone https://huggingface.co/ali-vilab/UniAnimate-DiT unianimate-dit
```

**Requirements:**
- VRAM: 24GB (FP16) / 48GB (FP32)
- Parameters: 14B (Wan2.1 base)
- Generation Time: 2-4 min for 5s @ 720p

#### 4. HoloCine
```bash
# Download HoloCine (approx 35GB)
git clone https://huggingface.co/yihao-meng/HoloCine holocine
```

**Requirements:**
- VRAM: 32GB (optimized) / 64GB (full)
- Parameters: 14B
- Generation Time: 4-8 min for multi-shot @ 720p

#### 5. SkyReels V1
```bash
# Download SkyReels (approx 15GB)
git clone https://huggingface.co/SkyworkAI/SkyReels-V1 skyreels
```

**Requirements:**
- VRAM: 16GB (FP16) / 24GB (FP32)
- Parameters: 5B (optimized)
- Generation Time: 2-3 min for 5s @ 720p

#### 6. OVI Video
```bash
# Download OVI (approx 25GB)
git clone https://huggingface.co/character-ai/Ovi ovi-video
```

**Requirements:**
- VRAM: 20GB (optimized) / 32GB (full)
- Parameters: Twin-backbone
- Generation Time: 3-5 min for 5s @ 720p

#### 7. Stable Video Infinite
```bash
# Download Stable Video Infinite (approx 20GB)
git clone https://huggingface.co/vita-epfl/Stable-Video-Infinity stable-video-infinite
```

**Requirements:**
- VRAM: 16GB (FP16) / 24GB (FP32)
- Parameters: Based on SVD
- Generation Time: Variable (depends on length)

#### 8. MoCha
```bash
# Download MoCha (approx 30GB)
git clone https://huggingface.co/Orange-3DV-Team/MoCha mocha
```

**Requirements:**
- VRAM: 24GB (FP16) / 40GB (FP32)
- Parameters: 14B + adapters
- Generation Time: 3-6 min for 5s @ 720p

#### 9. FramePack
```bash
# Download FramePack (approx 18GB)
git clone https://huggingface.co/lllyasviel/FramePack framepack
```

**Requirements:**
- VRAM: 12GB (FP16) / 20GB (FP32)
- Parameters: Variable (optimized)
- Generation Time: 2-4 min for 5s @ 720p

#### 10. Lynx
```bash
# Download Lynx (approx 30GB)
git clone https://huggingface.co/ByteDance/lynx lynx
```

**Requirements:**
- VRAM: 24GB (FP16) / 40GB (FP32)
- Parameters: 14B + ID adapters
- Generation Time: 3-5 min for 5s @ 720p

#### 11. Lucy Edit
```bash
# Download Lucy Edit (approx 15GB)
git clone https://huggingface.co/DecartAI/Lucy-Edit lucy-edit
```

**Requirements:**
- VRAM: 16GB (FP16) / 24GB (FP32)
- Parameters: 5B (based on Wan 2.2)
- Generation Time: 2-4 min for 5s @ 720p

## GPU Configuration

### Check Available VRAM
```bash
rocm-smi --showmeminfo vram
```

### Set GPU Memory Fraction (if needed)
```python
import torch
torch.cuda.set_per_process_memory_fraction(0.9, 0)  # Use 90% of VRAM
```

### Enable Memory Optimizations
```python
import torch
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
```

## Model Details

### Performance Comparison

| Model | VRAM (FP16) | Parameters | Speed | Best For |
|-------|-------------|------------|-------|----------|
| LTX Studio | 24GB | 13B | ⚡⚡⚡ | High-fidelity T2V/I2V |
| WAN 2.2 | 24GB | 14B+MoE | ⚡⚡ | Long videos, audio-driven |
| UniAnimate-DiT | 24GB | 14B | ⚡⚡⚡ | Human animation |
| HoloCine | 32GB | 14B | ⚡⚡ | Multi-shot narratives |
| SkyReels | 16GB | 5B | ⚡⚡⚡⚡ | Facial expressions |
| OVI Video | 20GB | Dual | ⚡⚡⚡ | Audio-video sync |
| Stable Video Infinite | 16GB | SVD | ⚡⚡⚡ | Infinite length |
| MoCha | 24GB | 14B+adapters | ⚡⚡ | Character replacement |
| FramePack | 12GB | Optimized | ⚡⚡⚡⚡ | Image-to-video |
| Lynx | 24GB | 14B+ID | ⚡⚡⚡ | Identity preservation |
| Lucy Edit | 16GB | 5B | ⚡⚡⚡⚡ | Video editing |

### Style Capabilities

- **Realistic**: LTX Studio, WAN 2.2, Lynx, MoCha
- **Anime/Stylized**: HoloCine, FramePack
- **Human-Centric**: UniAnimate-DiT, SkyReels, Lynx
- **Audio-Driven**: WAN S2V, OVI Video
- **Editing**: Lucy Edit
- **Character Transfer**: MoCha

## Troubleshooting

### GPU Not Detected

```bash
# Check ROCm installation
rocminfo

# Check kernel module
lsmod | grep amdgpu

# Reinstall ROCm if needed
sudo apt install --reinstall rocm-dkms
```

### Out of Memory Errors

1. **Reduce resolution**: Use 480p or 720p instead of 1080p/4K
2. **Reduce frames**: Lower num_frames parameter
3. **Enable quantization**: Use FP16 instead of FP32
4. **CPU offloading**: Move VAE/text encoder to CPU

```python
from accelerate import cpu_offload
cpu_offload(model.vae, device="cpu")
```

### Slow Generation

1. **Enable TF32**:
```python
torch.backends.cuda.matmul.allow_tf32 = True
```

2. **Reduce inference steps**: Lower from 50 to 20-25

3. **Use flash attention** (if supported):
```python
model.enable_attention_slicing()
```

### Model Download Failures

```bash
# Use aria2c for faster, resumable downloads
sudo apt install aria2
aria2c -x 16 -s 16 <huggingface_url>
```

### PyTorch Not Detecting GPU

```bash
# Check PyTorch version includes ROCm
python3 -c "import torch; print(torch.__version__)"

# Should output something like: 2.5.0+rocm6.2

# Reinstall if needed
pip3 uninstall torch torchvision torchaudio
pip3 install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/rocm6.2
```

## Integration with CreativeSync

### Configure Backend Service

Edit `/app/backend/services/video_gen_service.py` to point to your model directory:

```python
MODEL_BASE_PATH = "/home/user/models/video-generation"
```

### Test API Endpoints

```bash
# Test model listing
curl http://localhost:8000/api/videogen/models

# Test generation (will return "not installed" until models are set up)
curl -X POST http://localhost:8000/api/videogen/ltx-studio \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A cinematic video of a sunset over mountains",
    "resolution": "720p",
    "num_frames": 121,
    "fps": 24
  }'
```

## Additional Resources

- [ROCm Documentation](https://rocm.docs.amd.com/)
- [PyTorch ROCm Guide](https://pytorch.org/get-started/locally/)
- [Diffusers Documentation](https://huggingface.co/docs/diffusers)
- [HuggingFace Hub](https://huggingface.co/models?pipeline_tag=text-to-video)

## Support

For issues with:
- **ROCm**: Check AMD ROCm GitHub Issues
- **Models**: Check individual model repositories on HuggingFace
- **CreativeSync Integration**: Check project documentation

## License

Each model has its own license. Check the model card on HuggingFace for:
- Commercial use permissions
- Attribution requirements
- Distribution terms

Most models are Apache 2.0 or similar open-source licenses.
