"""
services/vod_media_service.py — FlixSyncTV on-demand video engine (CPU).

Takes an uploaded film or episode and makes it streamable:

  1. probe      ffprobe: must have a video stream and a real duration
  2. ladder     renditions at 1080p / 720p / 480p / 360p, never above the
                source's own height (no upscaling)
  3. transcode  ffmpeg, software x264 + AAC (CPU only, no NVENC/CUDA),
                6-second HLS segments with keyframes forced on segment
                boundaries so every rendition switches cleanly
  4. master     master.m3u8 listing every rendition with its measured
                resolution and bandwidth, for adaptive playback in hls.js

Jobs run one at a time on a background thread (transcoding saturates the
CPU; running several at once only makes each slower). Job state is written
to disk so a restart reports interrupted jobs instead of losing them.
`run_job()` is a plain function, so a Celery task can call it instead.

Design adapted from homehost's Go media engine (ridhwaans/homehost, MIT):
probe -> range streaming -> FFmpeg HLS, path confinement to the media root.
Rebuilt in Python for FlixSyncTV's FastAPI stack; no homehost code copied.
"""

import json
import logging
import math
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# (height, video kbps) — a standard streaming ladder
LADDER = [(1080, 5000), (720, 2800), (480, 1400), (360, 800)]
AUDIO_KBPS = 128
SEGMENT_SECONDS = 6


class VODMediaError(Exception):
    pass


@dataclass
class Rendition:
    name: str
    height: int
    width: int = 0
    video_kbps: int = 0
    playlist: str = ""


@dataclass
class VODJob:
    id: str
    source_path: str
    content_id: Optional[str] = None
    status: str = "queued"          # queued | running | completed | failed
    progress: float = 0.0           # 0..1
    error: str = ""
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    source: Dict = field(default_factory=dict)
    renditions: List[Dict] = field(default_factory=list)
    master_playlist: str = ""


class VODMediaService:
    def __init__(self, media_root: Optional[str] = None, start_worker: bool = True):
        root = media_root or os.environ.get("VOD_MEDIA_ROOT", "/mnt/encrypted_data/vod")
        self.root = Path(root).resolve()
        self.uploads = self.root / "uploads"
        self.hls = self.root / "hls"
        self.jobs_dir = self.root / "jobs"
        for p in (self.uploads, self.hls, self.jobs_dir):
            p.mkdir(parents=True, exist_ok=True)
        self.jobs: Dict[str, VODJob] = {}
        self._lock = threading.Lock()
        self._queue: "queue.Queue[str]" = queue.Queue()
        self._load_jobs()
        if start_worker:
            threading.Thread(target=self._worker, name="vod-transcode", daemon=True).start()

    # ------------------------------------------------------------ paths
    def safe_upload_path(self, rel_or_abs: str) -> Path:
        """Resolve a path and refuse anything outside the uploads folder (incl. ../ and symlink escapes)."""
        p = Path(rel_or_abs)
        p = (p if p.is_absolute() else self.uploads / p).resolve()
        if self.uploads != p and self.uploads not in p.parents:
            raise VODMediaError("path is outside the media uploads folder")
        if not p.is_file():
            raise VODMediaError("source file not found")
        return p

    def safe_hls_path(self, job_id: str, rel: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", job_id or ""):
            raise VODMediaError("bad job id")
        base = (self.hls / job_id).resolve()
        p = (base / rel).resolve()
        if base not in p.parents or not p.is_file():
            raise VODMediaError("not found")
        return p

    def save_upload(self, filename: str, fileobj) -> Path:
        stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename or "upload").name)[:120] or "upload"
        dest = self.uploads / f"{uuid.uuid4().hex[:12]}_{stem}"
        with open(dest, "wb") as out:
            shutil.copyfileobj(fileobj, out, length=1024 * 1024)
        return dest

    # ------------------------------------------------------------ probe
    @staticmethod
    def probe(path: str) -> Dict:
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                               capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise VODMediaError(f"ffprobe failed: {e}")
        if r.returncode != 0:
            raise VODMediaError("not a readable video file: " + (r.stderr.strip()[:200] or "ffprobe error"))
        info = json.loads(r.stdout)
        v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
        if v is None:
            raise VODMediaError("file has no video stream")
        dur = float(info.get("format", {}).get("duration") or 0)
        if dur <= 0:
            raise VODMediaError("file has no measurable duration")
        num, den = (v.get("avg_frame_rate") or "0/1").split("/")
        fps = float(num) / float(den) if float(den) else 0.0
        return {"duration": round(dur, 3), "width": int(v["width"]), "height": int(v["height"]),
                "fps": round(fps, 3), "video_codec": v.get("codec_name"),
                "has_audio": any(s.get("codec_type") == "audio" for s in info.get("streams", [])),
                "size_bytes": int(info.get("format", {}).get("size") or os.path.getsize(path))}

    @staticmethod
    def plan_ladder(src_height: int) -> List[Rendition]:
        rungs = [Rendition(f"{h}p", h, video_kbps=k) for h, k in LADDER if h <= src_height]
        if not rungs:  # tiny source: one rendition at its own (even) height
            h = max(2, src_height - src_height % 2)
            rungs = [Rendition(f"{h}p", h, video_kbps=600)]
        return rungs

    # ------------------------------------------------------------- jobs
    def submit(self, source_path: str, content_id: Optional[str] = None) -> VODJob:
        src = self.safe_upload_path(source_path)
        info = self.probe(str(src))  # reject bad files before queueing
        job = VODJob(id=uuid.uuid4().hex, source_path=str(src), content_id=content_id, source=info)
        with self._lock:
            self.jobs[job.id] = job
        self._save(job)
        self._queue.put(job.id)
        return job

    def get(self, job_id: str) -> Optional[VODJob]:
        return self.jobs.get(job_id)

    def _save(self, job: VODJob):
        tmp = self.jobs_dir / f"{job.id}.json.tmp"
        tmp.write_text(json.dumps(asdict(job)))
        tmp.replace(self.jobs_dir / f"{job.id}.json")

    def _load_jobs(self):
        for f in self.jobs_dir.glob("*.json"):
            try:
                job = VODJob(**json.loads(f.read_text()))
            except Exception as e:
                logger.warning(f"skipping unreadable job file {f}: {e}")
                continue
            if job.status in ("queued", "running"):
                job.status, job.error = "failed", "interrupted by a server restart — submit again"
                self._save(job)
            self.jobs[job.id] = job

    def _worker(self):
        while True:
            job_id = self._queue.get()
            try:
                self.run_job(job_id)
            except Exception as e:  # never let one job kill the worker
                logger.exception(f"VOD job {job_id} crashed: {e}")

    # -------------------------------------------------------- transcode
    def run_job(self, job_id: str) -> VODJob:
        job = self.jobs[job_id]
        job.status, job.started_at, job.progress, job.error = "running", time.time(), 0.0, ""
        self._save(job)
        out_dir = self.hls / job.id
        try:
            if out_dir.exists():
                shutil.rmtree(out_dir)
            out_dir.mkdir(parents=True)
            src = job.source
            rungs = self.plan_ladder(src["height"])
            for i, r in enumerate(rungs):
                self._transcode_rendition(job, r, out_dir, i, len(rungs))
                meas = self.probe(str(out_dir / r.name / "index.m3u8"))
                r.width, r.height = meas["width"], meas["height"]
                r.playlist = f"{r.name}/index.m3u8"
            self._write_master(out_dir, rungs, src["has_audio"])
            job.renditions = [asdict(r) for r in rungs]
            job.master_playlist = "master.m3u8"
            job.status, job.progress = "completed", 1.0
        except Exception as e:
            job.status, job.error = "failed", str(e)[:500]
            logger.error(f"VOD job {job.id} failed: {e}")
        job.finished_at = time.time()
        self._save(job)
        return job

    def _transcode_rendition(self, job: VODJob, r: Rendition, out_dir: Path, idx: int, total: int):
        rdir = out_dir / r.name
        rdir.mkdir()
        src = job.source
        cmd = ["ffmpeg", "-v", "error", "-nostats", "-progress", "pipe:1", "-y", "-i", job.source_path,
               "-map", "0:v:0", "-vf", f"scale=-2:{r.height}",
               "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "main", "-pix_fmt", "yuv420p",
               "-b:v", f"{r.video_kbps}k", "-maxrate", f"{int(r.video_kbps * 1.07)}k", "-bufsize", f"{int(r.video_kbps * 1.5)}k",
               "-force_key_frames", f"expr:gte(t,n_forced*{SEGMENT_SECONDS})", "-sc_threshold", "0"]
        if src["has_audio"]:
            cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k", "-ac", "2"]
        cmd += ["-f", "hls", "-hls_time", str(SEGMENT_SECONDS), "-hls_playlist_type", "vod",
                "-hls_segment_filename", str(rdir / "seg_%05d.ts"), str(rdir / "index.m3u8")]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        dur_us = src["duration"] * 1e6
        last_save = 0.0
        for line in proc.stdout:
            if line.startswith("out_time_us="):
                try:
                    frac = min(1.0, max(0.0, int(line.split("=", 1)[1]) / dur_us))
                except ValueError:
                    continue
                job.progress = round((idx + frac) / total, 4)
                if time.time() - last_save > 1.0:
                    self._save(job); last_save = time.time()
        err = proc.stderr.read()
        if proc.wait() != 0:
            raise VODMediaError(f"ffmpeg failed on {r.name}: {err.strip()[:300]}")

    @staticmethod
    def _write_master(out_dir: Path, rungs: List[Rendition], has_audio: bool):
        lines = ["#EXTM3U", "#EXT-X-VERSION:3"]
        for r in rungs:
            peak = int((r.video_kbps * 1.07 + (AUDIO_KBPS if has_audio else 0)) * 1000)
            avg = int((r.video_kbps + (AUDIO_KBPS if has_audio else 0)) * 1000)
            lines.append(f"#EXT-X-STREAM-INF:BANDWIDTH={peak},AVERAGE-BANDWIDTH={avg},RESOLUTION={r.width}x{r.height}")
            lines.append(f"{r.name}/index.m3u8")
        (out_dir / "master.m3u8").write_text("\n".join(lines) + "\n")


_service: Optional[VODMediaService] = None


def get_vod_media_service() -> VODMediaService:
    global _service
    if _service is None:
        _service = VODMediaService()
    return _service
