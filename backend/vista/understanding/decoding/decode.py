"""
CPU video decoding with ffmpeg. Frames stream one at a time through a pipe, so a
two-hour film never sits in RAM. Replaces the original's cv2/decord + moviepy reads.
"""

import json
import subprocess
from dataclasses import dataclass
from typing import Iterator, List, Optional, Tuple

import numpy as np


class DecodeError(Exception):
    pass


@dataclass
class VideoInfo:
    path: str
    duration: float
    fps: float
    width: int
    height: int
    frames: int
    has_audio: bool
    codec: str


def probe(path: str) -> VideoInfo:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise DecodeError(f"ffprobe could not read {path}: {p.stderr.strip()[-300:]}")
    j = json.loads(p.stdout)
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    if v is None:
        raise DecodeError(f"{path} has no video stream")
    num, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1").split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    dur = float(j.get("format", {}).get("duration") or v.get("duration") or 0)
    frames = int(v.get("nb_frames") or 0) or int(round(dur * fps))
    return VideoInfo(path=path, duration=dur, fps=fps, width=int(v["width"]), height=int(v["height"]),
                     frames=frames, has_audio=any(s.get("codec_type") == "audio" for s in j.get("streams", [])),
                     codec=v.get("codec_name", ""))


def _scaled(info: VideoInfo, short_side: int) -> Tuple[int, int]:
    if short_side <= 0 or min(info.width, info.height) <= short_side:
        w, h = info.width, info.height
    elif info.width <= info.height:
        w, h = short_side, int(round(info.height * short_side / info.width))
    else:
        w, h = int(round(info.width * short_side / info.height)), short_side
    return w - w % 2, h - h % 2


def iter_frames(path: str, fps: float, short_side: int = 384, start: float = 0.0,
                end: Optional[float] = None, info: Optional[VideoInfo] = None) -> Iterator[Tuple[float, np.ndarray]]:
    """Yield (timestamp_seconds, RGB uint8 HxWx3) at `fps`, decoded on CPU, one frame in memory at a time. round=up: a frame
    stamped t shows the film at t (the default shows up to half a step later)."""
    info = info or probe(path)
    w, h = _scaled(info, short_side)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-threads", "0"]
    if start > 0:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", path]
    if end is not None:
        cmd += ["-t", f"{max(0.0, end - start):.3f}"]
    cmd += ["-vf", f"fps={fps}:round=up,scale={w}:{h}", "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    size = w * h * 3
    i = 0
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield start + i / fps, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            i += 1
    finally:
        proc.stdout.close()
        err = proc.stderr.read().decode(errors="replace")
        proc.wait()
        if proc.returncode not in (0, None) and i == 0:
            raise DecodeError(f"ffmpeg could not decode {path}: {err[-300:]}")


def frames_at(path: str, times: List[float], short_side: int = 384,
              info: Optional[VideoInfo] = None) -> List[np.ndarray]:
    """Grab single frames at given timestamps (fast seek per frame)."""
    info = info or probe(path)
    w, h = _scaled(info, short_side)
    out = []
    for t in times:
        t = min(max(0.0, t), max(0.0, info.duration - 0.05))
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1",
                            "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if len(p.stdout) >= w * h * 3:
            out.append(np.frombuffer(p.stdout[: w * h * 3], np.uint8).reshape(h, w, 3))
        else:
            out.append(np.zeros((h, w, 3), np.uint8))
    return out


def cut_clip(path: str, start: float, end: float, out_path: str) -> str:
    """Write a sub-clip (re-encoded, so cuts are frame-exact). Replaces moviepy subclip."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", path, "-t", f"{end - start:.3f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", out_path], capture_output=True)
    if p.returncode != 0:
        raise DecodeError(p.stderr.decode(errors="replace")[-300:])
    return out_path
