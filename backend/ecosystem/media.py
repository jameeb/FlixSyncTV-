"""CPU media operations for CreatorOne Studios post-production (EasyEdit stage) and PanelVerse Creator.

All ffmpeg / Pillow, no GPU and no paid service:
  final_cut()      join shot clips in plan order into one export, optional music bed (ducked) and burned or side-car subtitles
  make_srt()       subtitle file from dialogue timed by the shot durations
  make_trailer()   short trailer from the highest-energy shots, with fades
  motion_story()   animated graphic novel: each panel held with a slow pan/zoom, narration and music under it
  webtoon_strip()  vertical webtoon strip from panels (one image, fixed width)
The CreatorOne Video Model is not called here; generation happens on the AI worker and comes back as clip assets.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

W, H, FPS = 1280, 720, 24


class MediaError(Exception):
    pass


def media_root() -> Path:
    p = Path(os.environ.get("STUDIO_MEDIA_ROOT", "/tmp/creatorone_studios_media")).resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


def _run(cmd: List[str], timeout: int = 1800) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise MediaError(f"ffmpeg failed: {r.stderr.strip()[-600:]}")


def probe_duration(path: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise MediaError(f"not a readable media file: {path}")
    return float(json.loads(r.stdout)["format"]["duration"])


def _normalise(src: str, dst: str, seconds: Optional[float] = None) -> None:
    """Same size, frame rate and audio layout for every clip so the concat is clean. Adds silence if a clip has none."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    vf = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={FPS},setsar=1"
    cmd += ["-filter_complex", f"[0:v]{vf}[v];[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];"
            f"[a0][1:a]amix=inputs=2:duration=first:dropout_transition=0[a]", "-map", "[v]", "-map", "[a]"]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-shortest", dst]
    try:
        _run(cmd)
    except MediaError:  # source without an audio stream
        cmd2 = ["ffmpeg", "-y", "-v", "error", "-i", src, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                "-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "1:a"]
        if seconds:
            cmd2 += ["-t", f"{seconds:.3f}"]
        cmd2 += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
                 "-b:a", "160k", "-shortest", dst]
        _run(cmd2)


def _srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def make_srt(cues: List[Dict], out: str) -> str:
    """cues: [{start, end, text}]"""
    lines = []
    for i, c in enumerate(cues, 1):
        lines += [str(i), f"{_srt_time(c['start'])} --> {_srt_time(c['end'])}", c["text"].strip(), ""]
    Path(out).write_text("\n".join(lines), encoding="utf-8")
    return out


def final_cut(clips: List[Dict], out: str, music: Optional[str] = None, subtitles: Optional[List[Dict]] = None,
              burn_subtitles: bool = False) -> Dict:
    """clips: [{path, seconds?, shot_id?}] in order. Returns the export and the measured runtime."""
    if not clips:
        raise MediaError("no clips to cut")
    with tempfile.TemporaryDirectory() as td:
        parts = []
        timeline = []
        t = 0.0
        for i, c in enumerate(clips):
            p = os.path.join(td, f"p{i:04d}.mp4")
            _normalise(c["path"], p, c.get("seconds"))
            d = probe_duration(p)
            timeline.append({"shot_id": c.get("shot_id"), "start": round(t, 3), "end": round(t + d, 3)})
            t += d
            parts.append(p)
        lst = os.path.join(td, "list.txt")
        Path(lst).write_text("".join(f"file {shlex.quote(p)}\n" for p in parts))
        joined = os.path.join(td, "joined.mp4")
        _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined])
        srt_path = None
        if subtitles:
            srt_path = str(Path(out).with_suffix(".srt"))
            make_srt(subtitles, srt_path)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", joined]
        filt_a = None
        if music:
            cmd += ["-stream_loop", "-1", "-i", music]
            # music bed under dialogue, ducked by sidechain compression
            filt_a = ("[1:a]volume=0.35,aresample=48000[m];[m][0:a]sidechaincompress=threshold=0.05:ratio=8[mduck];"
                      "[0:a][mduck]amix=inputs=2:duration=first:dropout_transition=0[a]")
        vfilter = None
        if burn_subtitles and srt_path:
            vfilter = f"subtitles={srt_path}"
        if filt_a or vfilter:
            fc = []
            if vfilter:
                fc.append(f"[0:v]{vfilter}[v]")
            if filt_a:
                fc.append(filt_a)
            cmd += ["-filter_complex", ";".join(fc), "-map", "[v]" if vfilter else "0:v", "-map", "[a]" if filt_a else "0:a"]
            cmd += ["-c:v", "libx264" if vfilter else "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{t:.3f}"]
        else:
            cmd += ["-c", "copy"]
        cmd += ["-movflags", "+faststart", out]
        _run(cmd)
    return {"path": out, "runtime_s": round(probe_duration(out), 3), "timeline": timeline, "subtitles": srt_path}


def make_trailer(clips: List[Dict], out: str, max_seconds: float = 30.0, per_shot: float = 3.0) -> Dict:
    """clips sorted by the caller (e.g. by planned motion energy). Takes up to per_shot seconds of each."""
    picked, total = [], 0.0
    for c in clips:
        if total >= max_seconds:
            break
        take = min(per_shot, max_seconds - total, probe_duration(c["path"]))
        if take < 0.5:
            continue
        picked.append({"path": c["path"], "seconds": take, "shot_id": c.get("shot_id")})
        total += take
    res = final_cut(picked, out)
    res["shots"] = [p["shot_id"] for p in picked]
    return res


def motion_story(panels: List[Dict], out: str, narration: Optional[str] = None, music: Optional[str] = None,
                 vertical: bool = False) -> Dict:
    """panels: [{path, seconds?, move?: 'in'|'out'|'pan'}]. Each panel is held with a slow camera move."""
    if not panels:
        raise MediaError("no panels")
    w, h = (720, 1280) if vertical else (W, H)
    with tempfile.TemporaryDirectory() as td:
        clips = []
        for i, p in enumerate(panels):
            secs = float(p.get("seconds", 4.0))
            n = max(2, int(secs * FPS))
            move = p.get("move", ["in", "out", "pan"][i % 3])
            if move == "in":
                z, x, y = "min(zoom+0.0015,1.3)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
            elif move == "out":
                z, x, y = "if(eq(on,0),1.3,max(zoom-0.0015,1.0))", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
            else:
                z, x, y = "1.15", f"(iw-iw/zoom)*on/{n}", "ih/2-(ih/zoom/2)"
            c = os.path.join(td, f"c{i:03d}.mp4")
            _run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", p["path"], "-filter_complex",
                  f"[0:v]scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
                  f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={w}x{h}:fps={FPS},setsar=1[v]",
                  "-map", "[v]", "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", c])
            clips.append(c)
        lst = os.path.join(td, "l.txt")
        Path(lst).write_text("".join(f"file {shlex.quote(c)}\n" for c in clips))
        silent = os.path.join(td, "silent.mp4")
        _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
        dur = probe_duration(silent)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", silent]
        inputs = []
        if narration:
            cmd += ["-i", narration]
            inputs.append("narr")
        if music:
            cmd += ["-stream_loop", "-1", "-i", music]
            inputs.append("music")
        if not inputs:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v", "-map", "1:a"]
        else:
            fc = []
            labels = []
            for k, name in enumerate(inputs, 1):
                vol = "1.0" if name == "narr" else ("0.3" if "narr" in inputs else "0.8")
                fc.append(f"[{k}:a]aresample=48000,volume={vol}[{name}]")
                labels.append(f"[{name}]")
            fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:dropout_transition=0[a]")
            cmd += ["-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]"]
        cmd += ["-t", f"{dur:.3f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
        _run(cmd)
    return {"path": out, "runtime_s": round(probe_duration(out), 3), "panels": len(panels),
            "format": "vertical" if vertical else "widescreen"}


def webtoon_strip(panel_paths: List[str], out: str, width: int = 800, gap: int = 40) -> Dict:
    from PIL import Image
    imgs = []
    for p in panel_paths:
        im = Image.open(p).convert("RGB")
        r = width / im.width
        imgs.append(im.resize((width, max(1, int(im.height * r)))))
    total_h = sum(i.height for i in imgs) + gap * (len(imgs) - 1)
    strip = Image.new("RGB", (width, total_h), (255, 255, 255))
    y = 0
    for im in imgs:
        strip.paste(im, (0, y))
        y += im.height + gap
    strip.save(out, quality=92)
    return {"path": out, "width": width, "height": total_h, "panels": len(imgs)}
