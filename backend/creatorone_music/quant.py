"""Weight-only int8 for big models on small machines.

stream_convert(url, out_dir): reads a .safetensors file straight off the network, tensor by tensor, and writes every large
2-D weight as int8 + one bf16 scale per output row; everything else stays as it was. The full-precision file never exists on
this machine, so a 4.8 GB model needs only ~2.4 GB to store. Files are .npy, loaded memory-mapped (no copy in RAM).
load_into(model, out_dir): puts the weights into a model built on the meta device; nn.Linear layers keep int8 and
dequantise one layer at a time while running (QLinear)."""
import json
import os
import struct

import numpy as np
import torch
import torch.nn.functional as F

BIG = 1 << 20                     # quantise 2-D weights with at least this many values
DT = {"BF16": torch.bfloat16, "F16": torch.float16, "F32": torch.float32, "I64": torch.int64, "I32": torch.int32, "U8": torch.uint8, "I8": torch.int8, "BOOL": torch.bool}


def _safe(k): return k.replace("/", "_")


def _save(out, name, t):
    if t.dtype == torch.bfloat16: np.save(os.path.join(out, name + ".bf16.npy"), t.view(torch.int16).numpy())
    else: np.save(os.path.join(out, name + ".npy"), t.numpy())


def stream_convert(url, out_dir, chunk=1 << 22, log=print):
    import requests
    os.makedirs(out_dir, exist_ok=True); r = requests.get(url, stream=True, timeout=120); r.raise_for_status(); it = r.iter_content(chunk); buf = bytearray()
    def need(n):
        while len(buf) < n: buf.extend(next(it))
    need(8); n = struct.unpack("<Q", bytes(buf[:8]))[0]; need(8 + n); head = json.loads(bytes(buf[8:8 + n])); del buf[:8 + n]
    meta = head.pop("__metadata__", None); pos = 0; index = {}; done = 0
    for k, v in sorted(head.items(), key=lambda kv: kv[1]["data_offsets"][0]):
        b, e = v["data_offsets"]; need(b - pos + (e - b)); del buf[:b - pos]
        t = torch.frombuffer(bytearray(buf[:e - b]), dtype=DT[v["dtype"]]).reshape(v["shape"]) if e > b else torch.empty(v["shape"], dtype=DT[v["dtype"]])
        del buf[:e - b]; pos = e; name = _safe(k)
        if t.dim() == 2 and t.numel() >= BIG and t.is_floating_point():
            w = t.float(); s = (w.abs().amax(1, keepdim=True) / 127).clamp_min(1e-8); q = torch.round(w / s).clamp(-127, 127).to(torch.int8)
            np.save(os.path.join(out_dir, name + ".q8.npy"), q.numpy()); _save(out_dir, name + ".scale", s.to(torch.bfloat16)); index[k] = "q8"
        else: _save(out_dir, name, t); index[k] = "plain"
        done += e - b
        if len(index) % 100 == 0: log("converted %d tensors, %.2f GB read" % (len(index), done / 1e9))
    json.dump({"index": index, "metadata": meta}, open(os.path.join(out_dir, "index.json"), "w"))
    return index


def _load(out_dir, name):
    p = os.path.join(out_dir, name + ".bf16.npy")
    if os.path.exists(p): return torch.from_numpy(np.load(p, mmap_mode="r")).view(torch.bfloat16)
    return torch.from_numpy(np.load(os.path.join(out_dir, name + ".npy"), mmap_mode="r"))


class QLinear(torch.nn.Module):
    def __init__(self, q, scale, bias):
        super().__init__(); self.in_features, self.out_features = q.shape[1], q.shape[0]
        self.register_buffer("q", q, persistent=False); self.register_buffer("scale", scale, persistent=False); self.bias = bias

    def forward(self, x):
        w = self.q.to(x.dtype) * self.scale.to(x.dtype)
        return F.linear(x, w, None if self.bias is None else self.bias.to(x.dtype))


def load_into(model, out_dir, dtype=torch.bfloat16):
    """Fill a meta-device model. Returns counts. Keys the model has but the files lack raise."""
    idx = json.load(open(os.path.join(out_dir, "index.json")))["index"]; mods = dict(model.named_modules()); nq = npl = 0
    for k, kind in idx.items():
        mod_name, _, p = k.rpartition("."); m = mods.get(mod_name)
        if m is None: continue
        name = _safe(k)
        if kind == "q8":
            q = torch.from_numpy(np.load(os.path.join(out_dir, name + ".q8.npy"), mmap_mode="r")); s = _load(out_dir, name + ".scale")
            if isinstance(m, torch.nn.Linear) and p == "weight":
                b = None
                if m.bias is not None:
                    bk = mod_name + ".bias"; b = torch.nn.Parameter(_load(out_dir, _safe(bk)).to(dtype), requires_grad=False) if bk in idx else None
                parent, _, child = mod_name.rpartition("."); setattr(mods[parent] if parent else model, child, QLinear(q, s, b)); nq += 1; continue
            t = (q.to(torch.float32) * s.to(torch.float32)).to(dtype)
        else:
            t = _load(out_dir, name)
            if t.is_floating_point(): t = t.to(dtype)
        if isinstance(m, QLinear) and p == "bias": continue
        target = m._parameters if p in m._parameters else m._buffers
        target[p] = torch.nn.Parameter(t, requires_grad=False) if p in m._parameters else t; npl += 1
    for m in model.modules():                                   # rotary tables are computed, not stored: compute them on the CPU
        if any(b is not None and b.is_meta for b in m._buffers.values()) and hasattr(m, "rope_init_fn") and hasattr(m, "config"):
            with torch.device("cpu"): inv, sc = m.rope_init_fn(m.config, torch.device("cpu"))
            m._buffers["inv_freq"] = inv
            if "original_inv_freq" in m._buffers or hasattr(m, "original_inv_freq"): m.original_inv_freq = inv
            if hasattr(m, "attention_scaling"): m.attention_scaling = sc
    left = [n for n, t in list(model.named_parameters()) + list(model.named_buffers()) if t.is_meta]
    if left: raise RuntimeError("weights missing for %d tensors, e.g. %s" % (len(left), left[:3]))
    return {"int8_linear": nq, "plain": npl}
