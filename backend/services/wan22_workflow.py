"""
CreatorOne — real WAN 2.2 T2V workflow_api.json builder.

Produces a ComfyUI workflow graph (`/prompt` payload format) that turns a
text prompt into an MP4 using WAN 2.2's node set.

The graph:

  PositiveText ──┐
                 ├─▶ WanVideoTextEncode ──┐
  NegativeText ──┘                        │
                                          ▼
  WanVideoModelLoader (ckpt from /kaggle/input/) ──▶ WanVideoSampler
  WanVideoVAELoader                             ──▶
                                          │
                                          ▼
                                 WanVideoDecode
                                          │
                                          ▼
                                    VHS_VideoCombine  ──▶  /kaggle/working/{filename}.mp4

Node IDs are stable strings so `/history/{prompt_id}` output paths are
deterministic. If the WAN 2.2 node pack ships under a different node name
in the future, only the node "class_type" strings need updating below.
"""
from __future__ import annotations

import json
from typing import Any


def build_workflow_api(
    prompt: str,
    *,
    negative_prompt: str = "low quality, blurry, distorted, watermark, text",
    width: int = 832,
    height: int = 480,
    num_frames: int = 41,
    steps: int = 20,
    cfg: float = 6.0,
    seed: int = 0,
    fps: int = 16,
    ckpt_filename: str = "wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors",
    vae_filename: str = "wan2.2_vae.safetensors",
    output_prefix: str = "creatorone_wan22",
) -> dict[str, Any]:
    """Return the workflow_api graph (dict) that ComfyUI's /prompt endpoint accepts."""
    return {
        "1": {
            "class_type": "WanVideoModelLoader",
            "inputs": {
                "model": ckpt_filename,
                "base_precision": "fp8_e4m3fn",
                "quantization": "fp8_e4m3fn",
                "load_device": "offload_device",
                "attention_mode": "sdpa",
            },
        },
        "2": {
            "class_type": "WanVideoVAELoader",
            "inputs": {"model_name": vae_filename, "precision": "fp16"},
        },
        "3": {
            "class_type": "WanVideoTextEncode",
            "inputs": {
                "positive_prompt": prompt,
                "negative_prompt": negative_prompt,
                "t5_model": "umt5-xxl-enc-bf16.safetensors",
                "precision": "bf16",
            },
        },
        "4": {
            "class_type": "WanVideoSampler",
            "inputs": {
                "model": ["1", 0],
                "text_embeds": ["3", 0],
                "width": width,
                "height": height,
                "num_frames": num_frames,
                "steps": steps,
                "cfg": cfg,
                "shift": 5.0,
                "seed": seed,
                "scheduler": "unipc",
                "riflex_freq_index": 0,
                "denoise_strength": 1.0,
            },
        },
        "5": {
            "class_type": "WanVideoDecode",
            "inputs": {
                "vae": ["2", 0],
                "samples": ["4", 0],
                "enable_vae_tiling": True,
                "tile_x": 272,
                "tile_y": 272,
                "tile_stride_x": 144,
                "tile_stride_y": 128,
            },
        },
        "6": {
            "class_type": "VHS_VideoCombine",
            "inputs": {
                "images": ["5", 0],
                "frame_rate": fps,
                "filename_prefix": output_prefix,
                "format": "video/h264-mp4",
                "pix_fmt": "yuv420p",
                "crf": 19,
                "save_metadata": True,
                "pingpong": False,
                "save_output": True,
            },
        },
    }


def as_prompt_payload(workflow: dict[str, Any], client_id: str = "creatorone") -> dict:
    """Wrap the graph in ComfyUI's /prompt POST body."""
    return {"prompt": workflow, "client_id": client_id}


if __name__ == "__main__":
    # Quick smoke test for local devs.
    wf = build_workflow_api(prompt="a cat walking on a beach at sunset")
    print(json.dumps(as_prompt_payload(wf), indent=2))
