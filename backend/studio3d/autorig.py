"""CreatorOne Auto-Rigging Core: skeleton for any mesh (people, animals, creatures), skin weights, checks, export.

  skeleton   UniRig (VAST-AI-Research, MIT code and MIT weights) skeleton model, run unmodified through its own scripts with a CPU
             shim: the skinning network's GPU-only imports (flash_attn, spconv, torch_scatter) are stubbed because that path is not
             used, torch_cluster.fps is replaced by a CPU farthest-point sampler, the weights are memory-mapped (no second copy in RAM),
             3 beams and 16k surface samples instead of 15 / 65k (measured: 38 s, 3.6 GB peak on 2 cores). The GPU path is unchanged
             and used when UNIRIG_GPU=1.
  skin       our own, on CPU: each vertex is weighted to its 4 nearest bone segments (smooth falloff), in Blender. UniRig's 4.4 GB
             skinning model does not fit 8 GB of RAM; Blender's bone heat is tried first and used when it succeeds.
  check      every vertex weighted, weights sum to 1, no NaN, joints inside or on the mesh, a test pose really deforms the mesh.
             A rig that fails is not exported.
  export     .glb with the skeleton and weights; the original mesh file is never changed, and re-rigging starts from it again.
Environment: UNIRIG_DIR (UniRig checkout with experiments/skeleton/articulation-xl_quantization_256/model.ckpt), UNIRIG_PYTHONPATH
(its extra packages), BPY_DIR (Blender as a Python module)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SHIM = '''
import sys, types, importlib.machinery as im, torch
import transformers.utils.import_utils as iu
_o = iu._is_package_available
iu._is_package_available = lambda n, *a, **k: (False, "N/A") if a or k else (False if n == "flash_attn" else _o(n))
for n in ["flash_attn", "flash_attn.modules", "flash_attn.modules.mha", "spconv", "spconv.pytorch", "torch_scatter", "torch_cluster", "open3d"]:
    m = types.ModuleType(n); m.__spec__ = None if n.startswith("flash_attn") else im.ModuleSpec(n, None); sys.modules[n] = m
sys.modules["flash_attn.modules.mha"].MHA = object
sp = sys.modules["spconv.pytorch"]; sp.SparseModule = object; sp.SparseConvTensor = object; sp.modules = types.SimpleNamespace(is_spconv_module=lambda m: False); sys.modules["spconv"].pytorch = sp
def fps(src, batch=None, ratio=0.5, random_start=True, batch_size=None):
    if batch is None: batch = torch.zeros(src.shape[0], dtype=torch.long)
    out = []
    for b in torch.unique(batch):
        idx = (batch == b).nonzero().flatten(); p = src[idx].float(); n = p.shape[0]; k = max(1, int(-(-n * float(ratio) // 1)))
        sel = torch.empty(k, dtype=torch.long); d = torch.full((n,), float("inf")); cur = int(torch.randint(n, (1,))) if random_start else 0
        for i in range(k): sel[i] = cur; d = torch.minimum(d, ((p - p[cur]) ** 2).sum(1)); cur = int(torch.argmax(d))
        out.append(idx[sel])
    return torch.cat(out)
sys.modules["torch_cluster"].fps = fps
'''


class RigError(RuntimeError):
    pass


def _env():
    e = dict(os.environ); paths = [p for p in (os.environ.get("UNIRIG_PYTHONPATH", ""), os.environ.get("BPY_DIR", ""), os.environ["UNIRIG_DIR"]) if p]
    e["PYTHONPATH"] = ":".join(paths + [e.get("PYTHONPATH", "")]); e.setdefault("HF_HUB_OFFLINE", "1"); e["UNIRIG_MMAP"] = "1"; return e


def _cpu_configs(u):
    """CPU copies of UniRig's inference configs (the originals are left as they are)."""
    import re
    def copy(src, dst, subs):
        t = open(os.path.join(u, src)).read()
        for a, b in subs: t = re.sub(a, b, t)
        open(os.path.join(u, dst), "w").write(t)
    copy("configs/model/unirig_ar_350m_1024_81920_float32.yaml", "configs/model/creatorone_ar_cpu.yaml", [("flash_attention_2", "sdpa"), ("flash: True", "flash: False")])
    copy("configs/system/ar_inference_articulationxl.yaml", "configs/system/creatorone_ar_cpu.yaml", [("num_beams: 15", "num_beams: 3")])
    copy("configs/transform/inference_ar_transform.yaml", "configs/transform/creatorone_ar_cpu.yaml", [("num_samples: 65536", "num_samples: 16384"), ("vertex_samples: 8192", "vertex_samples: 4096")])
    copy("configs/task/quick_inference_skeleton_articulationxl_ar_256.yaml", "configs/task/creatorone_skeleton_cpu.yaml",
         [("unirig_ar_350m_1024_81920_float32", "creatorone_ar_cpu"), ("ar_inference_articulationxl", "creatorone_ar_cpu"), ("inference_ar_transform", "creatorone_ar_cpu"),
          ("bf16-mixed", "32"), ("accelerator: gpu", "accelerator: cpu")])
    r = open(os.path.join(u, "run.py")).read()
    r = r.replace("        trainer.predict(system, datamodule=data, ckpt_path=resume_from_checkpoint, return_predictions=False)",
                  "        if os.environ.get('UNIRIG_MMAP'):\n            sd = torch.load(resume_from_checkpoint, map_location='cpu', mmap=True, weights_only=False)['state_dict']\n"
                  "            system.load_state_dict(sd, strict=False, assign=True); del sd\n            trainer.predict(system, datamodule=data, return_predictions=False)\n"
                  "        else: trainer.predict(system, datamodule=data, ckpt_path=resume_from_checkpoint, return_predictions=False)")
    open(os.path.join(u, "creatorone_run.py"), "w").write(("import os\n" if "import os" not in r else "") + r)


def skeleton(mesh, work, seed=12345):
    """mesh (.obj/.glb/.fbx) -> skeleton in the mesh's own space (UniRig predict + UniRig merge). Returns the merged .glb path."""
    u = os.environ.get("UNIRIG_DIR", "")
    if not os.path.isfile(os.path.join(u, "experiments/skeleton/articulation-xl_quantization_256/model.ckpt")): raise RigError("UniRig skeleton model not found under UNIRIG_DIR")
    os.makedirs(work, exist_ok=True); src = os.path.join(work, "input" + os.path.splitext(mesh)[1]); shutil.copyfile(mesh, src)
    gpu = os.environ.get("UNIRIG_GPU") == "1"
    if not gpu: _cpu_configs(u); open(os.path.join(work, "creatorone_shim.py"), "w").write(SHIM)
    e = _env(); e["PYTHONPATH"] = work + ":" + e["PYTHONPATH"]; pre = "" if gpu else "import creatorone_shim, torch; torch.set_num_threads(%d); " % (os.cpu_count() or 2)
    def py(code): 
        p = subprocess.run([sys.executable, "-c", pre + code], cwd=u, env=e, capture_output=True, text=True, timeout=3600)
        if p.returncode: raise RigError((p.stderr or p.stdout)[-1500:])
    suf = os.path.splitext(mesh)[1][1:]
    py("import sys, runpy; sys.argv=['x','--config=configs/data/quick_inference.yaml','--require_suffix=%s','--force_override=true','--num_runs=1','--faces_target_count=50000','--input=%s','--output_dir=%s','--id=0','--time=x']; runpy.run_module('src.data.extract', run_name='__main__')" % (suf, src, work))
    task = "configs/task/quick_inference_skeleton_articulationxl_ar_256.yaml" if gpu else "configs/task/creatorone_skeleton_cpu.yaml"
    sk = os.path.join(work, "skeleton.fbx")
    py("import sys, runpy; sys.argv=['run.py','--task=%s','--seed=%d','--input=%s','--output=%s','--npz_dir=%s']; runpy.run_path('%s', run_name='__main__')" % (task, seed, src, sk, work, "run.py" if gpu else "creatorone_run.py"))
    if not os.path.isfile(sk): raise RigError("UniRig gave no skeleton")
    merged = os.path.join(work, "merged.glb")
    py("import sys, runpy; sys.argv=['merge','--require_suffix=obj,fbx,glb','--num_runs=1','--id=0','--source=%s','--target=%s','--output=%s']; runpy.run_module('src.inference.merge', run_name='__main__')" % (sk, src, merged))
    if not os.path.isfile(merged): raise RigError("UniRig merge gave no file")
    return merged


def skin_check_export(rigged, out, falloff=0.04, keep_weights=False):
    """In Blender: (re)skin the mesh to the skeleton, check the rig, export. Returns the check report; raises RigError on a failed check."""
    rep = os.path.join(tempfile.mkdtemp(dir=os.environ.get("TMPDIR")), "report.json")
    e = _env() if os.environ.get("UNIRIG_DIR") else dict(os.environ, PYTHONPATH=os.environ.get("BPY_DIR", ""))
    p = subprocess.run([sys.executable, os.path.join(HERE, "autorig_blender.py"), rigged, out, rep, str(falloff)] + (["keep"] if keep_weights else []), env=e, capture_output=True, text=True, timeout=3600)
    if not os.path.isfile(rep): raise RigError("Blender step failed: " + (p.stderr or p.stdout)[-1500:])
    r = json.load(open(rep))
    if not r["ok"]: raise RigError("rig failed its checks: " + "; ".join(r["failed"]))
    return r


SKT_SHIM_EXTRA = '''
import torch.nn.functional as F
def flash_attn_func(q, k, v, *a, causal=False, **kw):
    return F.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), is_causal=causal).transpose(1, 2), None
fa = types.ModuleType("flash_attn_interface"); fa.flash_attn_func = flash_attn_func; fa.__spec__ = im.ModuleSpec("flash_attn_interface", None); sys.modules["flash_attn_interface"] = fa
for n in ("gradio", "open3d"):
    m = types.ModuleType(n); m.__spec__ = im.ModuleSpec(n, None); sys.modules[n] = m
import transformers
_fc = transformers.AutoModelForCausalLM.from_config
transformers.AutoModelForCausalLM.from_config = lambda *a, **k: _fc(*a, **dict(k, attn_implementation="sdpa"))
def _dev(x): return "cpu" if (isinstance(x, str) and x.startswith("cuda")) or (isinstance(x, torch.device) and x.type == "cuda") else x
_tt, _mt = torch.Tensor.to, torch.nn.Module.to
torch.Tensor.to = lambda self, *a, **k: _tt(self, *[_dev(x) for x in a], **{kk: _dev(v) for kk, v in k.items()})
torch.nn.Module.to = lambda self, *a, **k: _mt(self, *[_dev(x) for x in a], **{kk: _dev(v) for kk, v in k.items()})
torch.Tensor.cuda = lambda self, *a, **k: self
torch.nn.Module.cuda = lambda self, *a, **k: self
torch.cuda.get_device_name = lambda *a, **k: "cpu"
_ac = torch.autocast
class _CpuAutocast(_ac):
    def __init__(self, device_type="cpu", *a, **k): super().__init__("cpu" if device_type == "cuda" else device_type, *a, **k)
torch.autocast = _CpuAutocast; torch.amp.autocast = _CpuAutocast
_tl = torch.load
def _load(f, *a, **k):
    if isinstance(f, (str, bytes)) or hasattr(f, "__fspath__"): k.setdefault("mmap", True)
    return _tl(f, *a, **k)
torch.load = _load
'''


def skintokens(inputs, outputs, beams=3):
    """SkinTokens (VAST-AI-Research, MIT code and weights): skeleton AND skin weights from one model, run unmodified through its own
    demo.py with a CPU shim loaded in every process (sitecustomize): flash-attention -> standard attention, CUDA -> CPU, bf16 CUDA
    autocast -> CPU autocast, checkpoints memory-mapped. Measured on the drakehorse: 150 s, 3.3 GB peak, 2 cores.
    inputs/outputs: one file each, or one folder each (batch). Needs SKINTOKENS_DIR (checkout with experiments/ and models/)."""
    d = os.environ.get("SKINTOKENS_DIR", "")
    if not os.path.isfile(os.path.join(d, "experiments/articulation_xl_quantization_256_token_4/grpo_1400.ckpt")): raise RigError("SkinTokens model not found under SKINTOKENS_DIR")
    e = dict(os.environ); shim = None
    if os.environ.get("SKINTOKENS_GPU") != "1":
        shim = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); open(os.path.join(shim, "creatorone_cpu.py"), "w").write(SHIM.split("def fps")[0].split("for n in")[0] + SKT_SHIM_EXTRA)
        open(os.path.join(shim, "sitecustomize.py"), "w").write("import creatorone_cpu\n")
    paths = [p for p in (shim, os.environ.get("UNIRIG_PYTHONPATH", ""), os.environ.get("BPY_DIR", ""), d) if p]
    e["PYTHONPATH"] = ":".join(paths + [e.get("PYTHONPATH", "")]); e.setdefault("HF_HUB_OFFLINE", "1")
    p = subprocess.run([sys.executable, "demo.py", "--input", inputs, "--output", outputs, "--num_beams", str(beams)], cwd=d, env=e, capture_output=True, text=True, timeout=7200)
    if p.returncode or not os.path.exists(outputs): raise RigError("SkinTokens failed: " + (p.stderr or p.stdout)[-1500:])
    return outputs


def rig(mesh, out, work=None, prefer="skintokens"):
    """The whole path: SkinTokens when its model is installed (skeleton + its own weights), otherwise UniRig (skeleton) + our skinning.
    Every rig goes through the same checks before export. The original mesh is only read."""
    work = work or tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
    if prefer == "skintokens" and os.path.isdir(os.environ.get("SKINTOKENS_DIR", "")):
        src = os.path.join(work, "input" + os.path.splitext(mesh)[1]); shutil.copyfile(mesh, src)
        r = skin_check_export(skintokens(src, os.path.join(work, "skintokens.glb")), out, keep_weights=True); r["engine"] = "skintokens"; return r
    r = skin_check_export(skeleton(mesh, work), out); r["engine"] = "unirig"; return r
