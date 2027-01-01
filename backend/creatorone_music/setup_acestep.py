"""Rebuild the ACE-Step 1.5 engine for CreatorOne on this machine from scratch (shared memory is wiped on restarts):
code (MIT, pinned), our two-line bf16-on-CPU change, Python packages, text encoder + VAE, and the DiT converted to int8 while
it streams in (the full 4.8 GB file is never stored). python3 -m creatorone_music.setup_acestep [root]"""
import os
import subprocess
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ACESTEP_ROOT", "/dev/shm/ace15")
PKG = os.environ.get("ACESTEP_PYTHONPATH", "/dev/shm/apkg")
HF = "https://huggingface.co/ACE-Step/Ace-Step1.5/resolve/main/"
PATCH = [("acestep/core/generation/handler/init_service_orchestrator.py",
          'self.dtype = torch.bfloat16 if resolved_device == "xpu" else torch.float32',
          'self.dtype = torch.bfloat16 if (resolved_device == "xpu" or __import__("os").environ.get("ACESTEP_CPU_BF16") == "1") else torch.float32  # CreatorOne: bf16 on CPU'),
         ("acestep/core/generation/handler/init_service_loader_components.py",
          "self.text_encoder = AutoModel.from_pretrained(text_encoder_path)",
          "self.text_encoder = AutoModel.from_pretrained(text_encoder_path, dtype=self.dtype)  # CreatorOne: load in the run dtype")]


def sh(*a, **k): subprocess.run(a, check=True, **k)


def main():
    env = dict(os.environ, TMPDIR="/dev/shm", PIP_CACHE_DIR="/dev/shm/pipc")
    if not os.path.isdir(os.path.join(ROOT, "acestep")):
        sh("git", "clone", "-q", "--depth", "1", "https://github.com/ACE-Step/ACE-Step-1.5.git", ROOT)
    for f, a, b in PATCH:
        p = os.path.join(ROOT, f); s = open(p).read()
        if b not in s:
            if a not in s: raise SystemExit("ACE-Step changed upstream: %s no longer has the line we patch" % f)
            open(p, "w").write(s.replace(a, b))
    if not os.path.isdir(os.path.join(PKG, "diffusers")):
        sh(sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "--target", PKG, "--no-deps", "accelerate",
           "vector-quantize-pytorch", "einx", "loguru", "toml", "diskcache", "soundfile", "cffi", "frozendict", "torch_einops_utils", env=env)
        sh(sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "--target", PKG, "--no-deps", "--upgrade", "diffusers==0.35.2", env=env)   # newer diffusers needs a newer huggingface_hub
        sh(sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "--target", PKG, "--no-deps", "torchaudio==2.9.0", "--index-url", "https://download.pytorch.org/whl/cpu", env=env)
    ck = os.path.join(ROOT, "checkpoints"); os.makedirs(ck, exist_ok=True)
    files = ["vae/config.json", "vae/diffusion_pytorch_model.safetensors"] + ["Qwen3-Embedding-0.6B/" + f for f in
             ("added_tokens.json", "chat_template.jinja", "config.json", "merges.txt", "model.safetensors", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.json")] + \
            ["acestep-v15-turbo/" + f for f in ("config.json", "configuration_acestep_v15.py", "modeling_acestep_v15_turbo.py", "silence_latent.pt")]
    for f in files:
        p = os.path.join(ck, f); os.makedirs(os.path.dirname(p), exist_ok=True)
        if not os.path.exists(p): sh("curl", "-sS", "-L", "--retry", "5", "--retry-delay", "10", "-C", "-", "-o", p, HF + f)
    q = os.path.join(ck, "acestep-v15-turbo", "q8")
    if not os.path.exists(os.path.join(q, "index.json")):
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from creatorone_music.quant import stream_convert
        stream_convert(HF + "acestep-v15-turbo/model.safetensors", q, log=lambda *a: None)
    print("ACE-Step ready at", ROOT)


if __name__ == "__main__": main()
