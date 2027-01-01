"""ACE-Step 1.5 (ACE Studio + StepFun, MIT) as CreatorOne's music engine, on CPU.
Runs ACE-Step's own handler and generate_music() (text-to-music, lyrics/vocals, instrumental, BPM, key, time signature,
duration, seed, reference audio, cover, repaint). CPU changes: bf16 instead of fp32 (ACESTEP_CPU_BF16), the DiT's large layers
held as int8 (quant.py) and dequantised one layer at a time, weights memory-mapped. The optional 1.7B planning LM is off
(does not fit 8 GB next to the DiT); BPM/key/duration come from the request instead.
python3 -m creatorone_music.acestep_engine request.json reply.json   (own process: a crash never takes CreatorOne down)"""
import json
import os
import sys
import time


def _install_q8_loader():
    import torch
    import transformers
    from .quant import load_into
    import vector_quantize_pytorch as vq                       # its quantisers compute numbers while being built: build them for real (tiny)
    for n in ("ResidualFSQ", "FSQ", "ResidualVQ", "VectorQuantize"):
        c = getattr(vq, n, None)
        if c is None or getattr(c, "_co1_cpu", False): continue
        def wrap(init):
            def __init__(self, *a, **k):
                with torch.device("cpu"): init(self, *a, **k)
            return __init__
        c.__init__ = wrap(c.__init__); c._co1_cpu = True
    orig = transformers.AutoModel.from_pretrained.__func__ if hasattr(transformers.AutoModel.from_pretrained, "__func__") else None

    def from_pretrained(cls, path, *a, **k):
        q = os.path.join(str(path), "q8")
        if os.path.isfile(os.path.join(q, "index.json")):
            cfg = transformers.AutoConfig.from_pretrained(path, trust_remote_code=True)
            k2 = {x: k[x] for x in ("attn_implementation",) if x in k}
            with torch.device("meta"): m = transformers.AutoModel.from_config(cfg, trust_remote_code=True, dtype=k.get("dtype", torch.bfloat16), **k2)
            load_into(m, q, k.get("dtype", torch.bfloat16)); return m.eval()
        return orig(cls, path, *a, **k)
    transformers.AutoModel.from_pretrained = classmethod(from_pretrained)


def run(req):
    root = os.environ.get("ACESTEP_ROOT", "/dev/shm/ace15"); sys.path.insert(0, root); os.environ["ACESTEP_CPU_BF16"] = "1"
    import torch
    torch.set_num_threads(int(os.environ.get("CREATORONE_MUSIC_THREADS", os.cpu_count() or 2)))
    _install_q8_loader()
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    AceStepHandler._get_auto_decode_chunk_size = lambda self: int(os.environ.get("CREATORONE_MUSIC_VAE_CHUNK", 48))   # small audio-decoder tiles: fits 8 GB
    AceStepHandler._ensure_models_present = lambda self, **k: None   # CreatorOne manages the weights (setup_acestep.py); never auto-download 10 GB here
    t0 = time.time(); h = AceStepHandler()
    h.initialize_service(project_root=root, config_path="acestep-v15-turbo", device="cpu", use_flash_attention=False, compile_model=False, offload_to_cpu=False, offload_dit_to_cpu=False)
    t1 = time.time()
    p = GenerationParams(task_type=req.get("task", "text2music"), caption=req.get("caption", ""), lyrics=req.get("lyrics", "") or ("[Instrumental]" if req.get("instrumental") else ""),
                         instrumental=bool(req.get("instrumental")), vocal_language=req.get("language", "en" if req.get("lyrics") else "unknown"),
                         bpm=req.get("bpm"), keyscale=req.get("key", ""), timesignature=str(req.get("time_signature", "")), duration=float(req.get("seconds", 30)),
                         seed=int(req.get("seed", 0)), inference_steps=int(req.get("steps", 8)), reference_audio=req.get("reference_audio"), src_audio=req.get("src_audio"),
                         repainting_start=float(req.get("repaint_start", 0)), repainting_end=float(req.get("repaint_end", -1)), audio_cover_strength=float(req.get("cover_strength", 1.0)),
                         thinking=False, use_cot_metas=False, use_cot_caption=False, use_cot_language=False)
    c = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[int(req.get("seed", 0))], audio_format="wav")
    out_dir = os.path.dirname(os.path.abspath(req["output"])); os.makedirs(out_dir, exist_ok=True)
    r = generate_music(h, None, p, c, save_dir=out_dir)
    t2 = time.time()
    if not getattr(r, "success", True) or not r.audios: raise RuntimeError(getattr(r, "error", None) or getattr(r, "status_message", "no audio"))
    src = r.audios[0].get("path") if isinstance(r.audios[0], dict) else r.audios[0]
    os.replace(src, req["output"])
    return {"status": "ok", "audio": req["output"], "seconds": float(req.get("seconds", 30)), "seed": int(req.get("seed", 0)), "timings": {"load": round(t1 - t0, 1), "generate": round(t2 - t1, 1)},
            "engine": "ace-step-1.5-turbo int8 (CPU)", "license": "MIT (ACE-Step)"}


def main(a):
    try: rep = run(json.load(open(a[1])))
    except Exception as e:
        import traceback; rep = {"status": "error", "error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()[-2500:]}
    json.dump(rep, open(a[2], "w"), indent=1); return 0 if rep["status"] == "ok" else 1


if __name__ == "__main__": sys.exit(main(sys.argv))
