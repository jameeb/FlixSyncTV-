"""Runs the CreatorOne Video Generation Model for one request. Its own process, so a crash or out-of-memory never takes VISTA down.
python3 -m creatorone_model.worker request.json reply.json"""
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback

from .contract import VERSION, Request, check_reply


def _sha(path, n=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(n), b""): h.update(b)
    return h.hexdigest()


def _load():
    for p in reversed([p for p in os.environ.get("CREATORONE_MODEL_PATHS", "").split(":") if p]): sys.path.insert(0, p)
    bundle = os.environ.get("CREATORONE_MODEL_BUNDLE", "")
    if not os.path.isfile(bundle): raise RuntimeError("CREATORONE_MODEL_BUNDLE is not set to a trained model file")
    import torch
    torch.set_num_threads(int(os.environ.get("CREATORONE_MODEL_THREADS", os.cpu_count() or 2)))
    from services.creatorone_video import studio
    return studio.Bundle(bundle), bundle


def _frames(path, w, h, fps, start, n):
    """n frames at the model's rate, cropped to the model's shape (centre), RGB uint8."""
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(path); src = cap.get(cv2.CAP_PROP_FPS) or fps; total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); out = []
    for i in range(n):
        k = int(round((start + i / fps) * src))
        if k >= total: break
        cap.set(cv2.CAP_PROP_POS_FRAMES, k); ok, f = cap.read()
        if not ok: break
        H, W = f.shape[:2]; a = w / h
        if W / H > a: c = int(H * a); f = f[:, (W - c) // 2:(W - c) // 2 + c]
        else: c = int(W / a); f = f[(H - c) // 2:(H - c) // 2 + c]
        out.append(cv2.cvtColor(cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
    return np.stack(out) if out else np.zeros((0, h, w, 3), np.uint8)


def _write(frames, path, fps, w, h):
    import cv2
    import numpy as np
    if w and h and (w, h) != frames.shape[2:0:-1]: frames = np.stack([cv2.resize(f, (w, h), interpolation=cv2.INTER_LANCZOS4) for f in frames])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (frames.shape[2], frames.shape[1]), "-r", str(fps), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    p.stdin.write(np.ascontiguousarray(frames).tobytes()); p.stdin.close()
    if p.wait(): raise RuntimeError("could not write the video")
    return frames.shape[2], frames.shape[1]


def _held(b, start_rgb, n_frames, caption, ref, hole, req):
    """studio_pipeline.generate with the guide's pull kept through every step (floor) and a choice of how fine it steers (pool)."""
    import cv2
    import numpy as np
    import torch
    from studio_reference import StudioReferenceConditioner
    from position_policy import PositionPolicy
    from services.creatorone_video.long_video import sample_chunk, patchify, depatchify
    enc = lambda fr: b.vae.encode(torch.from_numpy(np.ascontiguousarray(fr)).permute(0, 3, 1, 2).float() / 127.5 - 1) / b.latent_scale
    with torch.no_grad():
        first = enc(start_rgb[None]).unsqueeze(0); C, H, W = first.shape[-3:]; vc = b.model.config; rl = rv = None
        if ref is not None:
            rl = torch.cat([enc(ref[i:i + 32]) for i in range(0, len(ref), 32)])
            rv = torch.from_numpy(1 - cv2.resize(hole.transpose(1, 2, 0).astype(np.float32), (W, H), interpolation=cv2.INTER_AREA).reshape(H, W, -1).transpose(2, 0, 1))
        hook = StudioReferenceConditioner(first[0, 0], C, H, W, vc.spatial_patch_size, req.steps, depatchify, patchify, rl, rv,
                                          strength=req.guide_strength, floor=req.guide_strength * req.guide_hold, pool=req.guide_pool)
        m, lv = b.model, b.lv; g = torch.Generator().manual_seed(req.seed); pp = PositionPolicy('absolute'); frames = [first[:, 0]]; emb = b.embed(caption)
        while len(frames) < n_frames:
            s0 = len(frames); h_from = max(0, s0 - lv.history_window); fidx, keep, hidx = pp.apply(s0, lv.chunk_frames, h_from)
            anchor = frames[0].unsqueeze(1) if (lv.use_anchor_frame and h_from > 0) else None
            ht = m.encode_history(torch.stack(frames[keep:s0], 1), hidx, anchor); hook.reset()
            frames.extend(sample_chunk(m, emb, b.ns, fidx, ht, req.steps, g, b.latent_clip, None, 1.0, 0.0, None, None, hook).unbind(1))
        return b.decode(torch.stack(frames[:n_frames], 1))[:n_frames]


def _mix(video, tracks, seconds):
    """Lay the given music / dialogue / ambience / effects under the finished video (the model makes no sound of its own)."""
    args, parts = [], []
    for i, a in enumerate(tracks):
        args += ["-i", a["path"]]; d = int(1000 * float(a.get("start", 0)))
        parts.append("[%d]adelay=%d|%d,volume=%gdB[a%d]" % (i + 1, d, d, float(a.get("gain_db", 0)), i))
    flt = ";".join(parts) + ";" + "".join("[a%d]" % i for i in range(len(tracks))) + "amix=inputs=%d:normalize=0,atrim=0:%g[m]" % (len(tracks), seconds)
    t = video + ".mix.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video] + args + ["-filter_complex", flt, "-map", "0:v", "-map", "[m]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", t], check=True)
    os.replace(t, video); return "mixed in (%d tracks: %s); the model itself makes no sound" % (len(tracks), ", ".join(a.get("kind", "audio") for a in tracks))


def run(req):
    import cv2
    import numpy as np
    t0 = time.time(); b, bundle = _load(); t1 = time.time()
    from studio_pipeline import generate as _plain
    w, h, fps = b.vc.frame_width, b.vc.frame_height, b.fps
    if req.task == "video_to_video" and not req.seconds:                              # the 3D scene's own length
        import cv2 as _c; c = _c.VideoCapture(req.guide_video); dur = c.get(_c.CAP_PROP_FRAME_COUNT) / (c.get(_c.CAP_PROP_FPS) or fps) - req.guide_start
        n = int(dur * fps) + 1
    else: n = int(round(req.seconds * fps)) + 1
    used, ignored = {"prompt": bool(req.prompt)}, {}
    words = ". ".join(x for x in (req.prompt, req.camera, req.motion) if x)
    if req.camera: used["camera"] = "as words in the prompt (the model has no camera input)"
    if req.motion: used["motion"] = "as words in the prompt"
    if req.dialogue: ignored["dialogue"] = "the model has no sound or mouth input"
    for r in req.references: ignored.setdefault("references", []).append({"kind": r["kind"], "path": r.get("path", ""), "why": "the model has no input for %s references; identity and look come only from the start frame and the guide video" % r["kind"]})
    guide = hole = None
    if req.task == "video_to_video":
        guide = _frames(req.guide_video, w, h, fps, req.guide_start, n)
        if len(guide) < 2: raise RuntimeError("the guide video gave fewer than 2 frames")
        n = len(guide); hole = np.zeros((n, h, w), np.float32); used["guide_video"] = {"frames": n, "strength": req.guide_strength}
    if req.start_image: start = cv2.resize(cv2.cvtColor(cv2.imread(req.start_image), cv2.COLOR_BGR2RGB), (w, h), interpolation=cv2.INTER_AREA); used["start_image"] = True
    elif guide is not None: start = guide[0]; used["start_image"] = "the guide video's first frame"
    else: raise RuntimeError("this model cannot start without a picture: give start_image or guide_video (text_to_video is not supported yet)")
    if req.guide_hold or req.guide_pool != 2: frames = _held(b, start, n, words, guide, hole, req)
    else: frames = _plain(b, start, n, words, guide, hole, strength=req.guide_strength, seed=req.seed, steps=req.steps)
    if guide is not None: used["guide_video"].update(hold=req.guide_hold, pool=req.guide_pool)
    t2 = time.time(); ow, oh = _write(frames, req.output, fps, req.out_width, req.out_height)
    if req.audio: used["audio"] = _mix(req.output, req.audio, (len(frames) - 1) / fps)
    t3 = time.time()
    return dict(status="ok", video=os.path.abspath(req.output), frames=int(len(frames)), fps=fps, seconds=round((len(frames) - 1) / fps, 3), width=ow, height=oh,
                native_width=w, native_height=h, frame_times=[round(i / fps, 4) for i in range(len(frames))],
                timings=dict(load=round(t1 - t0, 2), generate=round(t2 - t1, 2), write=round(t3 - t2, 2), per_second_of_video=round((t2 - t1) / max((len(frames) - 1) / fps, 1e-6), 2)),
                model=dict(bundle=os.path.basename(bundle), sha256=_sha(bundle), steps=req.steps, seed=req.seed, upscaled=bool(req.out_width and (ow, oh) != (w, h))),
                used=used, ignored=ignored, version=VERSION)


def main(argv):
    rq, rp = argv[1], argv[2]
    try: reply = run(Request.from_dict(json.load(open(rq))))
    except Exception as e: reply = dict(status="error", error="%s: %s" % (type(e).__name__, e), version=VERSION, timings={"trace": traceback.format_exc()[-1500:]})
    check_reply(reply) if reply["status"] == "ok" else None
    json.dump(reply, open(rp, "w"), indent=1); return 0 if reply["status"] == "ok" else 1


if __name__ == "__main__": sys.exit(main(sys.argv))
