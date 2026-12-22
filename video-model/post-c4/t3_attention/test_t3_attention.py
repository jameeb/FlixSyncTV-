"""
Tests for t3_attention.py on CPU. The reference below repeats the einops rearranges of
T3-Video's SelfAttention.forward (Apache-2.0, zhangzjn/T3-Video @09454d4) so the port is
checked against the original layout, not against itself.
Run: python test_t3_attention.py
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import torch, torch.nn.functional as F
from einops import rearrange
from t3_attention import t3_attention, layer_schedule, T3SelfAttention

torch.manual_seed(0); torch.set_num_threads(os.cpu_count())
res = []
def check(name, ok, detail=""):
    res.append(ok); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"))

def naive(q, k, v, h):
    q, k, v = (rearrange(x, "b s (n d) -> b n s d", n=h) for x in (q, k, v))
    return rearrange(F.scaled_dot_product_attention(q, k, v), "b n s d -> b s (n d)", n=h)

def t3_reference(q, k, v, T, H, W, n_t, n_h, n_w, h, use_remote=True, use_close=True):
    w_t, w_h, w_w = T // n_t, H // n_h, W // n_w
    q, k, v = (rearrange(x, 'b (t h w) d -> b t h w d', t=T, h=H, w=W) for x in (q, k, v))
    outs = []
    if use_remote:
        g = lambda x: rearrange(x, 'b (w_t n_t) (w_h n_h) (w_w n_w) d -> (b n_t n_h n_w) (w_t w_h w_w) d', w_t=w_t, w_h=w_h, w_w=w_w)
        r = naive(g(q), g(k), g(v), h)
        outs.append(rearrange(r, '(b n_t n_h n_w) (w_t w_h w_w) d -> b (w_t n_t) (w_h n_h) (w_w n_w) d', n_t=n_t, n_h=n_h, n_w=n_w, w_t=w_t, w_h=w_h, w_w=w_w))
    if use_close:
        g = lambda x: rearrange(x, 'b (n_t w_t) (n_h w_h) (n_w w_w) d -> (b n_t n_h n_w) (w_t w_h w_w) d', w_t=w_t, w_h=w_h, w_w=w_w)
        c = naive(g(q), g(k), g(v), h)
        outs.append(rearrange(c, '(b n_t n_h n_w) (w_t w_h w_w) d -> b (n_t w_t) (n_h w_h) (n_w w_w) d', n_t=n_t, n_h=n_h, n_w=n_w, w_t=w_t, w_h=w_h, w_w=w_w))
    x = outs[0] if len(outs) == 1 else (outs[0] + outs[1]) / 2
    return rearrange(x, 'b t h w d -> b (t h w) d')

B, T, H, W, D, h = 2, 6, 8, 12, 64, 4
q, k, v = (torch.randn(B, T * H * W, D) for _ in range(3))
for parts in [(1, 1, 1), (3, 2, 4), (6, 1, 1), (1, 8, 12), (2, 4, 3)]:
    for mode in [(True, True), (True, False), (False, True)]:
        out = t3_attention(q, k, v, (T, H, W), parts, h, use_close=mode[0], use_remote=mode[1])
        ref = t3_reference(q, k, v, T, H, W, *parts, h, use_remote=mode[1], use_close=mode[0])
        err = (out - ref).abs().max().item()
        check(f"matches T3 original layout, parts={parts} close={mode[0]} remote={mode[1]}", err < 1e-5, f"max err {err}")
full = naive(q, k, v, h)
check("one group equals full attention", (t3_attention(q, k, v, (T, H, W), (1, 1, 1), h) - full).abs().max() < 1e-5)
try:
    t3_attention(q, k, v, (T, H, W), (4, 1, 1), h); check("bad split refused", False)
except ValueError:
    check("bad split refused", True)
sched = layer_schedule((21, 136, 240), 30)
check("schedule divides the T3 4K grid on every layer", all(21 % a == 0 and 136 % b == 0 and 240 % c == 0 for a, b, c in sched), str(sched[:5]))
sched2 = layer_schedule((8, 30, 54), 10)
check("schedule works on a non-T3 grid (CreatorOne-size latent)", all(8 % a == 0 and 30 % b == 0 and 54 % c == 0 for a, b, c in sched2), str(sched2[:5]))
blk = T3SelfAttention(D, h, (T, H, W), (3, 2, 4))
y = blk(q); y.sum().backward()
check("module forward + backward on CPU", y.shape == q.shape and blk.q.weight.grad is not None)

# Measured CPU speed and memory: full attention vs T3 split on a mid-size grid
T, H, W, D, h = 8, 32, 48, 128, 8          # 12,288 tokens
q, k, v = (torch.randn(1, T * H * W, D) for _ in range(3))
parts = (2, 4, 6)                           # 48 groups
def timeit(fn, n=3):
    fn(); t0 = time.perf_counter()
    for _ in range(n): fn()
    return (time.perf_counter() - t0) / n
tf = timeit(lambda: naive(q, k, v, h))
tt = timeit(lambda: t3_attention(q, k, v, (T, H, W), parts, h))
print(f"MEASURED cpu_threads={torch.get_num_threads()} tokens={T*H*W} full={tf*1000:.0f} ms  t3(close+remote, {parts[0]*parts[1]*parts[2]} groups)={tt*1000:.0f} ms  speedup={tf/tt:.1f}x")
check("T3 split is faster than full attention on CPU", tt < tf, f"{tt} vs {tf}")
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
