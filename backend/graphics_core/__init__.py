"""CreatorOne Graphics Core: image work for the render bridge and OmniRender on whatever graphics hardware a machine
has, through wgpu (github.com/gfx-rs/wgpu, MIT or Apache-2.0; Python binding wgpu-py, BSD-2-Clause).

  * a real graphics card (Vulkan, Metal, DirectX 12, OpenGL - any maker; no NVIDIA or CUDA needed), when the server
    allows it with CREATORONE_GPU=1
  * a software adapter (e.g. Mesa llvmpipe: runs the same shaders on the processor) when asked for with
    CREATORONE_GRAPHICS=software - mostly to prove a shader gives the same picture as the card would
  * plain NumPy otherwise - always there, and on a machine without a card it is the fastest choice

Every operation has one shader and one NumPy version with the same math, and the tests hold them to each other.
Blender, MoonRay and the other renderers are untouched: this only does the work around them (compositing frames,
colour matching, blur).

  over(rgba, background)        straight-alpha layer over a background (uint8 or float, H x W x 4 / H x W x 3)
  match(image, mask, ref_mean, ref_std, amount)   per-colour brightness/contrast toward a reference
  blur(image, sigma)            Gaussian blur
  info()                        which backend is in use and why
"""
import os

import numpy as np

_STATE = {}


def _mode():
    m = os.environ.get("CREATORONE_GRAPHICS", "auto").lower()
    return m if m in ("auto", "numpy", "software", "gpu") else "auto"


def _adapter():
    """-> (device, description) or (None, reason)"""
    key = (_mode(), os.environ.get("CREATORONE_GPU"))
    if key in _STATE: return _STATE[key]
    mode = key[0]; res = (None, "NumPy (set CREATORONE_GPU=1 to use a graphics card)")
    if mode != "numpy" and (mode in ("software", "gpu") or os.environ.get("CREATORONE_GPU") == "1"):
        try:
            import wgpu
            ads = wgpu.gpu.enumerate_adapters_sync()
            real = [a for a in ads if a.info.get("adapter_type") in ("DiscreteGPU", "IntegratedGPU", "VirtualGPU")]
            soft = [a for a in ads if a.info.get("adapter_type") == "CPU"]
            want = soft if mode == "software" else (real or ([] if mode == "gpu" else []))
            if want:
                a = sorted(want, key=lambda a: a.info.get("backend_type") != "Vulkan")[0]
                res = (a.request_device_sync(), "%s (%s, %s)" % (a.info.get("device"), a.info.get("adapter_type"), a.info.get("backend_type")))
            else:
                res = (None, "NumPy (no %s adapter found)" % ("software" if mode == "software" else "graphics card"))
        except Exception as e:
            res = (None, "NumPy (wgpu not usable: %s)" % type(e).__name__)
    _STATE[key] = res
    return res


def info():
    dev, what = _adapter()
    return {"backend": "wgpu" if dev else "numpy", "device": what, "mode": _mode()}


def _run(dev, shader, inputs, n_out, uniforms, groups):
    """one compute pass: storage buffers in binding order (inputs, then output), uniforms as binding after them"""
    import wgpu
    bufs = [dev.create_buffer_with_data(data=np.ascontiguousarray(a, np.float32).tobytes(), usage=wgpu.BufferUsage.STORAGE) for a in inputs]
    out = dev.create_buffer(size=n_out * 4, usage=wgpu.BufferUsage.STORAGE | wgpu.BufferUsage.COPY_SRC)
    uni = dev.create_buffer_with_data(data=np.asarray(uniforms, np.float32).tobytes(), usage=wgpu.BufferUsage.UNIFORM)
    cs = dev.create_shader_module(code=shader)
    pipe = dev.create_compute_pipeline(layout="auto", compute={"module": cs, "entry_point": "main"})
    ents = [{"binding": i, "resource": {"buffer": b, "offset": 0, "size": b.size}} for i, b in enumerate(bufs + [out, uni])]
    bg = dev.create_bind_group(layout=pipe.get_bind_group_layout(0), entries=ents)
    enc = dev.create_command_encoder(); p = enc.begin_compute_pass(); p.set_pipeline(pipe); p.set_bind_group(0, bg)
    p.dispatch_workgroups(*groups); p.end(); dev.queue.submit([enc.finish()])
    return np.frombuffer(dev.queue.read_buffer(out), np.float32)


_OVER = """
@group(0) @binding(0) var<storage, read> fg: array<f32>;
@group(0) @binding(1) var<storage, read> bg: array<f32>;
@group(0) @binding(2) var<storage, read_write> o: array<f32>;
@group(0) @binding(3) var<uniform> u: vec4<f32>;
@compute @workgroup_size(256) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let i = g.x + g.y * 65535u * 256u; let n = u32(u.x); if (i >= n) { return; }
  let a = clamp(fg[i * 4u + 3u] / 255.0, 0.0, 1.0);
  for (var c = 0u; c < 3u; c++) { o[i * 3u + c] = fg[i * 4u + c] * a + bg[i * 3u + c] * (1.0 - a); }
}"""


def _groups(n, per=256):
    w = (n + per - 1) // per
    return (min(w, 65535), (w + 65534) // 65535, 1)


def over(rgba, background):
    """straight-alpha RGBA over a background (same size, or one colour). Returns uint8 H x W x 3."""
    rgba = np.asarray(rgba, np.float32); H, W = rgba.shape[:2]
    bg = np.asarray(background, np.float32)
    bg = np.broadcast_to(bg, (H, W, 3)) if bg.ndim == 1 else bg
    dev, _ = _adapter()
    if dev is None:
        a = np.clip(rgba[..., 3:] / 255.0, 0, 1)
        return np.clip(rgba[..., :3] * a + bg * (1 - a) + 1e-4, 0, 255).astype(np.uint8)
    n = H * W; o = _run(dev, _OVER, [rgba.reshape(-1), np.ascontiguousarray(bg).reshape(-1)], n * 3, [n, 0, 0, 0], _groups(n))
    return np.clip(o.reshape(H, W, 3) + 1e-4, 0, 255).astype(np.uint8)


_MATCH = """
@group(0) @binding(0) var<storage, read> im: array<f32>;
@group(0) @binding(1) var<storage, read> k: array<f32>;
@group(0) @binding(2) var<storage, read_write> o: array<f32>;
@group(0) @binding(3) var<uniform> u: vec4<f32>;
@compute @workgroup_size(256) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let i = g.x + g.y * 65535u * 256u; let n = u32(u.x); if (i >= n) { return; }
  let c = i % 3u; o[i] = clamp(im[i] * k[c] + k[3u + c], 0.0, 255.0);
}"""


def match(image, mask, ref_mean, ref_std, amount=1.0):
    """move the masked pixels' per-colour mean and spread toward ref_mean / ref_std (amount 0..1); the whole image
    gets the same straight-line change, so edges stay smooth. Returns uint8."""
    im = np.asarray(image, np.float32); m = np.asarray(mask, bool)
    px = im[m] if m.any() else im.reshape(-1, 3)
    mu, sd = px.mean(0), px.std(0) + 1e-3
    t = float(np.clip(amount, 0, 1)); tsd = sd * (1 - t) + np.asarray(ref_std, np.float32) * t; tmu = mu * (1 - t) + np.asarray(ref_mean, np.float32) * t
    scale = tsd / sd; shift = tmu - mu * scale                        # out = im * scale + shift, per colour
    dev, _ = _adapter()
    if dev is None:
        return np.clip(im * scale + shift + 1e-4, 0, 255).astype(np.uint8)
    n = im.size; o = _run(dev, _MATCH, [im.reshape(-1), np.r_[scale, shift]], n, [n, 0, 0, 0], _groups(n))
    return np.clip(o.reshape(im.shape) + 1e-4, 0, 255).astype(np.uint8)


_BLUR = """
@group(0) @binding(0) var<storage, read> im: array<f32>;
@group(0) @binding(1) var<storage, read> k: array<f32>;
@group(0) @binding(2) var<storage, read_write> o: array<f32>;
@group(0) @binding(3) var<uniform> u: vec4<f32>;   // W, H, C, radius ; pass along x when u.w > 0, along y when < 0
@compute @workgroup_size(256) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let W = i32(u.x); let H = i32(u.y); let C = i32(u.z); let r = i32(abs(u.w));
  let i = i32(g.x + g.y * 65535u * 256u); if (i >= W * H * C) { return; }
  let c = i % C; let p = i / C; let x = p % W; let y = p / W; var s = 0.0;
  for (var d = -r; d <= r; d++) {
    var xx = x; var yy = y;
    if (u.w > 0.0) { xx = clamp(x + d, 0, W - 1); } else { yy = clamp(y + d, 0, H - 1); }
    s += im[(yy * W + xx) * C + c] * k[d + r];
  }
  o[i] = s;
}"""


def _kernel(sigma):
    r = max(1, int(round(3 * sigma))); x = np.arange(-r, r + 1, dtype=np.float64); k = np.exp(-x * x / (2 * sigma * sigma)); return (k / k.sum()).astype(np.float32), r


def blur(image, sigma):
    """Gaussian blur (edges repeat the border pixel). Returns float32, same shape."""
    im = np.asarray(image, np.float32); sh = im.shape; im3 = im.reshape(sh[0], sh[1], -1); H, W, C = im3.shape
    k, r = _kernel(float(sigma)); dev, _ = _adapter()
    if dev is None:
        out = im3
        for ax in (1, 0):
            pad = [(0, 0)] * 3; pad[ax] = (r, r); P = np.pad(out, pad, mode="edge"); acc = np.zeros_like(out)
            for j in range(2 * r + 1):
                acc += k[j] * (P[:, j:j + W] if ax == 1 else P[j:j + H])
            out = acc
        return out.reshape(sh)
    n = H * W * C
    a = _run(dev, _BLUR, [im3.reshape(-1), k], n, [W, H, C, r], _groups(n))
    b = _run(dev, _BLUR, [a, k], n, [W, H, C, -r], _groups(n))
    return b.reshape(sh)
