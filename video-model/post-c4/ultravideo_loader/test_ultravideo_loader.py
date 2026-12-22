"""Tests for ultravideo_loader.py with generated 4K clips (the real dataset is not downloaded here).
Run: python test_ultravideo_loader.py"""
import csv, json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ultravideo_loader import UltraVideoIndex, decode_clip, iter_samples, map_columns, motion_score, probe

res = []
def check(name, ok, detail=""):
    res.append(ok); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"))

d = tempfile.mkdtemp(prefix="uv_"); vids = os.path.join(d, "clips"); os.makedirs(vids)
def make(name, src, secs=3):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{src}{':' if '=' in src else '='}size=3840x2160:rate=30", "-t", str(secs),
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", os.path.join(vids, name)], check=True)
make("moving.mp4", "testsrc2"); make("static.mp4", "color=c=gray")
caps = {"Brief Description": "A test pattern.", "Detailed Description": "Colour bars move.", "Background": "Studio.",
        "Theme Description": "Test.", "Style": "Graphic.", "Shot Type": "Wide shot.", "Camera Movement": "Static camera, pattern scrolls.",
        "Lighting": "Flat.", "Video Atmosphere": "Neutral.", "Summarized Description": "Scrolling colour test pattern in 4K."}
# 1) nested JSON with the paper's caption names
json.dump([{"clip_id": "moving", "video_path": "moving.mp4", "captions": caps},
           {"clip_id": "static", "video_path": "static.mp4", "captions": caps},
           {"clip_id": "gone", "video_path": "missing.mp4", "captions": caps}], open(os.path.join(d, "meta.json"), "w"))
idx = UltraVideoIndex(os.path.join(d, "meta.json"), vids)
check("reads nested JSON, finds 2 clips, notes 1 missing", len(idx) == 2 and len(idx.missing) == 1, f"{len(idx)} {idx.missing}")
check("all 10 caption types mapped", len(idx.records[0].captions) == 10, str(idx.columns))
check("training caption = summary + camera + shot", idx.records[0].training_caption.startswith("Scrolling colour test pattern in 4K.") and "Camera Movement:" in idx.records[0].training_caption)
check("every record carries the non-commercial licence", all(r.provenance["commercial_use_allowed"] is False and "Non" not in "" for r in idx.records)
      and idx.provenance_manifest()["licence"]["commercial_use"] is False)
# 2) flat CSV with different column names
with open(os.path.join(d, "meta.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["video_id", "file", "summarized_caption", "camera_motion", "lighting_desc"])
    w.writerow(["moving", "moving.mp4", "Summary text", "Pan left", "Soft"])
idx2 = UltraVideoIndex(os.path.join(d, "meta.csv"), vids)
check("reads flat CSV with other column names", len(idx2) == 1 and idx2.records[0].captions.get("camera_movement") == "Pan left", str(idx2.columns))
# 3) licence gate
try:
    UltraVideoIndex(os.path.join(d, "meta.json"), vids, policy="STRICT", purpose="commercial"); check("STRICT refuses commercial without a licence grant", False)
except PermissionError:
    check("STRICT refuses commercial without a licence grant", True)
idx3 = UltraVideoIndex(os.path.join(d, "meta.json"), vids, purpose="commercial")
check("REPORT_ONLY warns on commercial purpose", any("non-commercial" in w for w in idx3.warnings()))
# 4) decoding on CPU
info = probe(os.path.join(vids, "moving.mp4"))
check("probe reads 3840x2160 @30", (info["width"], info["height"], round(info["fps"])) == (3840, 2160, 30), str(info))
t0 = time.perf_counter(); fr = decode_clip(os.path.join(vids, "moving.mp4"), 16, size=(256, 448), stride=2, seed=1); t_scale = time.perf_counter() - t0
check("4K -> 256x448, 16 frames, stride 2", fr.shape == (16, 256, 448, 3), str(fr.shape))
t0 = time.perf_counter(); cr = decode_clip(os.path.join(vids, "moving.mp4"), 8, crop=(2160, 3840), stride=1, seed=1); t_crop = time.perf_counter() - t0
check("native 4K full-frame crop for the 4K stage", cr.shape == (8, 2160, 3840, 3), str(cr.shape))
check("motion score separates moving from static",
      motion_score(fr) > 1.0 and motion_score(decode_clip(os.path.join(vids, "static.mp4"), 16, stride=2, seed=1)) < 0.5)
out = list(iter_samples(idx, num_frames=16, min_motion=1.0))
check("static clip skipped, moving clip kept", sum("frames" in o for o in out) == 1 and any("static" in o.get("skipped", "") for o in out), str([o.get("skipped") for o in out]))
try:
    decode_clip(os.path.join(vids, "moving.mp4"), 4, crop=(4320, 7680)); check("crop larger than video refused", False)
except ValueError:
    check("crop larger than video refused", True)
print(f"MEASURED cpu={os.cpu_count()} decode 16 frames 4K->256x448: {t_scale:.2f} s ; 8 native 4K frames: {t_crop:.2f} s")
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
