# CreativeSync AI Tools Integration Guide

## Overview
Complete integration of 20+ open-source AI models for video, image, audio, and 3D generation.

## Model Categories

### 1. Video & Animation Models

#### FramePack (Core Video Diffusion)
- **Repository**: https://github.com/FramePack/FramePack
- **Purpose**: Core video diffusion backbone
- **GPU Requirements**: 16GB+ VRAM
- **Integration**: Base model for all video operations

```python
from framepack import FramePackModel

model = FramePackModel.from_pretrained(
    "/models/framepack",
    device="cuda:0",
    dtype=torch.float16
)

video = model.generate(
    prompt="cinematic scene",
    num_frames=64,
    fps=24
)
```

#### WAN 2.2 (Scene Generation & Lighting)
- **Repository**: https://github.com/Wan-Video/Wan-2.2
- **Purpose**: Advanced lighting and scene generation
- **Combines with**: FramePack for enhanced quality

```python
from wan import WAN22Model

wan = WAN22Model.from_pretrained("/models/wan-2.2")
video = wan.enhance_lighting(video, style="cinematic")
```

#### WAN-Animate
- **Purpose**: Motion animation layer
- **Use**: Add realistic motion to static scenes

#### UniAnimate-DiT (Human Motion)
- **Repository**: https://github.com/ali-vilab/UniAnimate
- **Purpose**: Human character animation
- **Specialty**: Natural human movements, expressions

```python
from unianimate import UniAnimateDiT

animator = UniAnimateDiT.from_pretrained("/models/unianimate")
animated_video = animator.animate_character(
    character_image=char_img,
    motion_sequence=motion_data,
    duration=5.0
)
```

#### LTX Studio + LTX-2
- **Repository**: https://github.com/Lightricks/LTX-Video
- **Purpose**: Cinematic video generation (anime, realistic, hybrid)
- **Versions**: LTX Studio (base), LTX-2 (enhanced)

```python
from ltx import LTXStudio, LTX2

# Base model
ltx = LTXStudio.from_pretrained("/models/ltx-studio")

# Enhanced model
ltx2 = LTX2.from_pretrained("/models/ltx-2")

video = ltx2.generate(
    prompt="anime fight scene",
    style="anime_modern",
    resolution="1024x576",
    duration=10
)
```

#### SkyReel + LongLive (Infinite Video)
- **Repositories**: 
  - SkyReel: https://github.com/SkyReel/SkyReel-v2
  - LongLive: https://github.com/LongLive/LongLive
- **Purpose**: Generate infinitely long consistent videos
- **Combination**: SkyReel handles generation, LongLive ensures consistency

```python
from skyreel import SkyReelV2
from longlive import LongLive

skyreel = SkyReelV2.from_pretrained("/models/skyreel-v2")
longlive = LongLive.from_pretrained("/models/longlive")

# Infinite video generation
for chunk in skyreel.generate_infinite(
    prompt="endless ocean waves",
    chunk_duration=5,
    consistency_model=longlive
):
    # Process each 5-second chunk
    yield chunk
```

#### OVI Video
- **Purpose**: Open-source text-to-video with audio
- **Features**: Synchronized audio generation

#### Stable Video Infinite
- **Purpose**: Alternative infinite video generator
- **Use**: Fallback for SkyReel

#### HoloCine
- **Repository**: https://github.com/yihao-meng/HoloCine
- **Purpose**: Holographic multi-depth rendering
- **Specialty**: Multi-shot cinematic sequences

### 2. Image & Graphics

#### Qwen / Nano-Banana Image Editor 2509
- **Purpose**: AI-powered image editing
- **Features**: Intelligent inpainting, object removal, style transfer

```python
from qwen import NanoBananaEditor

editor = NanoBananaEditor.from_pretrained("/models/nano-banana-2509")
edited = editor.edit(
    image=input_img,
    instruction="remove background and add sunset",
    strength=0.8
)
```

#### Dream OmniGen2
- **Repository**: https://github.com/VectorSpaceLab/OmniGen
- **Purpose**: Unified image generation and editing
- **Features**: Text-to-image, image-to-image, inpainting

```python
from omnigen import DreamOmniGen2

omnigen = DreamOmniGen2.from_pretrained("/models/omnigen2")
image = omnigen.generate(
    prompt="cyberpunk cityscape at night",
    style="cinematic",
    resolution="2048x2048"
)
```

#### OmniPaint
- **Purpose**: AI painting and editing framework
- **Use**: Professional image manipulation

#### GIMP + PhotoGIMP
- **Type**: Traditional image editor (AppImage)
- **Integration**: Launch via subprocess for manual editing
- **Download**: https://github.com/Diolinux/PhotoGIMP

```python
import subprocess

# Launch GIMP for manual editing
subprocess.Popen([
    "/opt/PhotoGIMP.AppImage",
    "--no-interface",
    "--batch-interpreter", "python-fu-eval",
    "--batch", f"pdb.gimp_file_load('{image_path}')"
])
```

### 3. AI Agents & Controllers

#### MiniMax Agent M2
- **Purpose**: Uncensored AI orchestration agent
- **Role**: Coordinates all AI tools, auto-updates models, manages jobs
- **Features**:
  - Tool routing and selection
  - GPU job scheduling
  - Model versioning
  - Stremio integration
  - Uncensored prompt handling

```python
from minimax import AgentM2

agent = AgentM2(
    tools=[ltx, wan, unianimate, skyreel, omnigen],
    gpu_scheduler=gpu_scheduler,
    uncensored=True
)

result = agent.execute(
    prompt="Create a 30-second anime fight scene with dynamic camera",
    auto_select_tools=True,
    optimize_pipeline=True
)
```

### 4. Audio & TTS

#### Kan TTS
- **Purpose**: Text-to-speech generation
- **Features**: Natural voice synthesis

```python
from kan_tts import KanTTS

tts = KanTTS.from_pretrained("/models/kan-tts")
audio = tts.synthesize(
    text="Welcome to CreativeSync",
    voice="natural_male",
    emotion="excited"
)
```

#### VibeVoice TTS
- **Purpose**: Emotional voice synthesis
- **Features**: Voice cloning, emotion control

### 5. Other Specialized Tools

#### Lucy Edit
- **Purpose**: Video editing automation

#### Hunyuan 3D 3.0
- **Repository**: https://github.com/Tencent/Hunyuan3D
- **Purpose**: 3D model generation from text/images

```python
from hunyuan3d import Hunyuan3DModel

model_3d = Hunyuan3DModel.from_pretrained("/models/hunyuan3d")
mesh = model_3d.generate(
    prompt="a fantasy sword",
    texture=True,
    format="obj"
)
```

#### Tencent SRPO
- **Purpose**: Super-resolution for images/video

#### Bytedance UMO
- **Purpose**: Universal model optimizer

#### Lynx
- **Purpose**: Video understanding and analysis

#### WAN S2V (Scene-to-Video)
- **Purpose**: Convert static scenes to dynamic videos

## Combined Pipelines

### Pipeline 1: LTX + WAN + UniAnimate + SkyReel
**Use Case**: High-quality character animation with infinite extension

```python
# Stage 1: Base generation with LTX-2
base_video = ltx2.generate(prompt, style="realistic")

# Stage 2: Enhance lighting with WAN 2.2
enhanced = wan.enhance_lighting(base_video)

# Stage 3: Add character animation with UniAnimate
if has_characters:
    enhanced = unianimate.animate_characters(enhanced)

# Stage 4: Extend to infinite length with SkyReel + LongLive
infinite_video = skyreel.extend_video(
    enhanced,
    consistency_model=longlive,
    target_duration=300  # 5 minutes
)
```

### Pipeline 2: FramePack + OmniGen + Mocha
**Use Case**: Custom character design with motion transfer

```python
# Stage 1: Design character with OmniGen
character = omnigen.generate("anime warrior character")

# Stage 2: Generate base motion with FramePack
base_motion = framepack.generate("fighting sequence")

# Stage 3: Apply character with Mocha transfer
final_video = mocha.transfer_character(
    source_video=base_motion,
    target_character=character
)
```

### Pipeline 3: HoloCine + LTX + Audio
**Use Case**: Complete cinematic scene with audio

```python
# Stage 1: Multi-shot sequence with HoloCine
shots = holocine.generate_sequence(
    script=[
        "Wide shot: Hero stands on cliff",
        "Medium shot: Hero draws sword",
        "Close-up: Determined expression"
    ]
)

# Stage 2: Enhance each shot with LTX-2
enhanced_shots = [ltx2.enhance(shot) for shot in shots]

# Stage 3: Add audio with Kan TTS + OVI
voiceover = kan_tts.synthesize(narration)
sound_effects = ovi.generate_audio_for_video(enhanced_shots)

final = combine_video_audio(enhanced_shots, voiceover, sound_effects)
```

## Installation Script

```bash
#!/bin/bash
# Download and install all AI models

MODELS_DIR="/mnt/encrypted_data/models"
mkdir -p $MODELS_DIR

echo "Downloading AI models (this may take several hours)..."

# Video models
git clone https://github.com/FramePack/FramePack.git $MODELS_DIR/framepack
git clone https://github.com/Wan-Video/Wan-2.2.git $MODELS_DIR/wan-2.2
git clone https://github.com/Wan-Video/Wan-Animate.git $MODELS_DIR/wan-animate
git clone https://github.com/ali-vilab/UniAnimate.git $MODELS_DIR/unianimate
git clone https://github.com/Lightricks/LTX-Video.git $MODELS_DIR/ltx-studio
git clone https://github.com/SkyReel/SkyReel-v2.git $MODELS_DIR/skyreel-v2
git clone https://github.com/LongLive/LongLive.git $MODELS_DIR/longlive
git clone https://github.com/yihao-meng/HoloCine.git $MODELS_DIR/holocine

# Image models
git clone https://github.com/QwenLM/Qwen2-VL.git $MODELS_DIR/qwen
git clone https://github.com/VectorSpaceLab/OmniGen.git $MODELS_DIR/omnigen2

# 3D and other tools
git clone https://github.com/Tencent/Hunyuan3D.git $MODELS_DIR/hunyuan3d

# Audio models
wget -P $MODELS_DIR/kan-tts https://huggingface.co/KAN-TTS/models/resolve/main/model.pth

# Download PhotoGIMP AppImage
wget -O /opt/PhotoGIMP.AppImage https://github.com/Diolinux/PhotoGIMP/releases/download/latest/PhotoGIMP.AppImage
chmod +x /opt/PhotoGIMP.AppImage

echo "All models downloaded to $MODELS_DIR"
echo "Total size: $(du -sh $MODELS_DIR | cut -f1)"
```

## Model Size Estimates

| Model | Size | VRAM | Purpose |
|-------|------|------|----------|
| FramePack | 8GB | 16GB | Video diffusion |
| WAN 2.2 | 4GB | 12GB | Lighting |
| UniAnimate-DiT | 6GB | 14GB | Character animation |
| LTX Studio | 12GB | 20GB | Cinematic video |
| LTX-2 | 15GB | 24GB | Enhanced cinematic |
| SkyReel v2 | 10GB | 18GB | Infinite video |
| LongLive | 5GB | 10GB | Consistency |
| HoloCine | 8GB | 16GB | Multi-shot |
| OmniGen2 | 7GB | 14GB | Image gen/edit |
| Hunyuan 3D | 9GB | 16GB | 3D generation |
| **Total** | **~100GB** | **24GB peak** | Full suite |

## Performance Targets

### Single AMD MI250X
- **LTX-2**: 10-15s per 5s clip (1024x576)
- **WAN enhancement**: +2-3s
- **UniAnimate**: +5-7s for character animation
- **Total pipeline**: 17-25s per 5s clip

### 4-GPU Cluster
- **Parallel processing**: 4 clips simultaneously
- **Throughput**: 48-60 clips/minute
- **Infinite video**: Real-time generation (1x speed)

## MiniMax Agent M2 Architecture

The agent acts as an intelligent orchestrator:

```
User Prompt → Agent M2 → Decision Tree:
                           ├─ Simple video? → LTX-2 only
                           ├─ Character animation? → LTX + UniAnimate
                           ├─ Long video? → SkyReel + LongLive
                           ├─ Multi-shot? → HoloCine
                           └─ Custom? → Full pipeline
```

## Next Steps

1. **Install GPU Infrastructure** (see GPU_INFRASTRUCTURE.md)
2. **Run model download script**
3. **Configure Agent M2** with model paths
4. **Test individual models** before combining
5. **Benchmark performance** on your hardware
6. **Integrate with CreatorHub API**
