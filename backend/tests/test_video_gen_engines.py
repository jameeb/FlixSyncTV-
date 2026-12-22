"""
The five engines that could never finish a job (OVI Video, HoloCine, Lynx, MoCha, Stable Video Infinite), each run on its own
through the real queue, worker, base class and file writer. The GPU and the model are stand-ins: this proves the CreatorOne side
works. It says nothing about the real models, which need a GPU and their weights.
Run:  python tests/test_video_gen_engines.py      (needs numpy, opencv, ffprobe; torch and diffusers are replaced)
"""
import asyncio, os, shutil, subprocess, sys, tempfile, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
TMP = tempfile.mkdtemp(prefix="engines-"); os.environ["VIDEO_GEN_MODELS_PATH"] = TMP + "/models"
GPU = [False]; CALLS = []
props = types.SimpleNamespace(total_memory=24 << 30)
sys.modules["torch"] = types.SimpleNamespace(float16="f16", dtype=object, Tensor=object, manual_seed=lambda s: None, cuda=types.SimpleNamespace(
    is_available=lambda: GPU[0], get_device_name=lambda i: "TEST GPU", device_count=lambda: 1, get_device_properties=lambda i: props,
    memory_allocated=lambda i: 0, memory_reserved=lambda i: 0, empty_cache=lambda: None))
class Pipe:
    @classmethod
    def from_pretrained(cls, path, **k): p = cls(); p.path = path; return p
    def to(self, d): self.device = d; return self
    def __call__(self, **k): CALLS.append((self.path, self.device, k)); return types.SimpleNamespace(frames=[[np.full((48, 64, 3), i * 5, np.uint8) for i in range(24)]], audio=None)
sys.modules["diffusers"] = types.SimpleNamespace(DiffusionPipeline=Pipe)
import io; from PIL import Image
_png = io.BytesIO(); Image.new("RGB", (8, 8)).save(_png, "PNG")
sys.modules["requests"] = types.SimpleNamespace(get=lambda u, **k: types.SimpleNamespace(content=_png.getvalue()))
results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"), flush=True)

import importlib
from services import video_gen_base as B
from services.video_gen_queue import JobStatus, VideoGenQueue
B.VideoGenBaseService.generate_output_filename = lambda self, extension="mp4": os.path.join(TMP, "out_%d.%s" % (len(CALLS), extension))
ENGINES = {"ovi_video": ("OVIVideoService", "OVI Video", dict(prompt="x", num_frames=24)), "holocine": ("HoloCineService", "HoloCine", dict(shots=["a", "b"], shot_descriptions=["a", "b"], prompts=["a", "b"], global_prompt="x", scene_description="x", prompt="x")),
           "lynx": ("LynxService", "Lynx", dict(prompt="x", reference_image_url="a.png", identity_image_url="a.png", reference_image="a.png", reference_image_urls=["a.png"])), "mocha": ("MoChaService", "MoCha", dict(source_video_url="a.mp4", reference_image_urls=["a.png"], first_frame_mask_url="m.png")),
           "stable_video_infinite": ("StableVideoInfiniteService", "Stable Video Infinite", dict(prompt="x", image_url="a.png"))}
OTHERS = "ltx_studio:LTXStudio wan:WAN skyreels:SkyReels framepack:FramePack lucy_edit:LucyEdit unianimate:UniAnimate".split()
for o in OTHERS:
    f, n = o.split(":"); sys.modules["services.%s_service" % f] = types.SimpleNamespace(**{n + "Service": lambda: None})
import inspect
from services import video_gen_worker as W

async def main():
    for mod, (cls, name, params) in ENGINES.items():
        S = getattr(importlib.import_module("services.%s_service" % mod), cls)
        need = [k for k, p in inspect.signature(S.generate).parameters.items() if p.default is p.empty and p.kind == p.POSITIONAL_OR_KEYWORD and k != "self"]
        params = {k: v for k, v in params.items() if k in inspect.signature(S.generate).parameters}
        check(f"{name}: test covers its required inputs", all(k in params for k in need), need)
        q = VideoGenQueue(TMP + "/q_" + mod); w = W.VideoGenWorker.__new__(W.VideoGenWorker); w.queue = q
        async def job():
            j = await q.create_job(name, dict(params)); w.model_services = {name: S()}; await w.process_job(j); return q.get_job(j), w.model_services[name]
        GPU[0] = False; j, _ = await job(); check(f"{name}: without a GPU the job fails with that reason", j.status == JobStatus.FAILED and "GPU" in (j.error_message or ""), j.error_message)
        GPU[0] = True; j, _ = await job(); check(f"{name}: without the model the job says it is not installed", j.status == JobStatus.FAILED and "not installed" in (j.error_message or ""), j.error_message)
        d = os.path.join(TMP, "models", name.lower().replace(" ", "-")); os.makedirs(d); open(d + "/m.safetensors", "w").close()
        n = len(CALLS); j, s = await job(); path = j.output_path or ""
        frames = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip() if path else ""
        check(f"{name}: with both, the job finishes and leaves a playable video", j.status == JobStatus.COMPLETED and frames == "24", (j.status, j.error_message, frames))
        check(f"{name}: the model was loaded from the folder that was checked, onto the GPU", len(CALLS) == n + 1 and CALLS[-1][0] == d and CALLS[-1][1] == "cuda:0", CALLS[-1:])
        check(f"{name}: details reach the job", isinstance(j.metadata, dict) and "video_path" not in j.metadata and "resolution" in j.metadata, j.metadata)
        s.unload_model(); check(f"{name}: it can be unloaded and loaded again", s.model is None and not s.is_loaded and s.load_model() and s.model is not None)
asyncio.run(main())
# the website's own requests must carry what each engine needs
import ast, re
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "routes", "video_gen_routes.py"), encoding="utf-8").read()
for ep, mod in (("ovi", "ovi_video"), ("holocine", "holocine"), ("lynx", "lynx"), ("mocha", "mocha"), ("stable-video-infinite", "stable_video_infinite")):
    body = src[src.index('@router.post("/%s")' % ep):]; body = body[body.index("params = {"):]; keys = re.findall(r'"(\w+)":', body[:body.index("}")])
    sig = inspect.signature(getattr(sys.modules["services.%s_service" % mod], ENGINES[mod][0]).generate).parameters
    need = [k for k, p in sig.items() if p.default is p.empty and p.kind == p.POSITIONAL_OR_KEYWORD and k != "self"]
    check(f"{ENGINES[mod][1]}: the site's request carries every required input", all(k in keys for k in need), (need, keys))
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
