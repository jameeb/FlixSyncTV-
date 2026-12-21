"""
Report a finished export to FlixSyncTV billing (CreatorOne credit rule:
1 credit = 1 minute of final video, seconds / 60 to two decimals).

Used by renderers that run the export themselves: CreatorOne Cinema Studios
on the creator's PC and CreatorOne GPU stage nodes. Standard library only.

Settings (environment):
    FLIXSYNCTV_BILLING_URL   e.g. https://flixsynctv.com/api/export/worker
    FLIXSYNCTV_WORKER_TOKEN  same value as EXPORT_WORKER_TOKEN on the server
    CREATORONE_ACCOUNT_ID    the creator's FlixSyncTV account id
If the URL or token is missing, nothing is sent (the export itself is unaffected).

The runtime is measured from the finished file with ffprobe. Reports that
can't be delivered are kept in a local queue file and sent again later; the
server never charges the same export_id twice.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Optional

QUEUE_FILE = os.environ.get(
    "CREATORONE_BILLING_QUEUE",
    os.path.join(os.path.expanduser("~"), ".creatorone", "billing_queue.jsonl"),
)
FREE_WORDS = ("trailer", "preview", "draft")


def settings():
    return {
        "url": (os.environ.get("FLIXSYNCTV_BILLING_URL") or "").rstrip("/"),
        "token": os.environ.get("FLIXSYNCTV_WORKER_TOKEN") or "",
        "account": os.environ.get("CREATORONE_ACCOUNT_ID") or "",
    }


def configured() -> bool:
    s = settings()
    return bool(s["url"] and s["token"] and s["account"])


def measure_seconds(path: str) -> float:
    ffprobe = os.environ.get("CREATORONE_FFPROBE") or shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe not found")
    out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                         capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise ValueError(out.stderr.strip()[:200] or "cannot read file")
    dur = float(json.loads(out.stdout)["format"]["duration"])
    if dur <= 0:
        raise ValueError("zero duration")
    return dur


def kind_from_filename(path: str, default: str = "final") -> str:
    """Trailer / preview / draft exports are free; name the file so (e.g. 'Teaser_trailer.mp4')."""
    name = os.path.basename(path or "").lower()
    for w in FREE_WORDS:
        if w in name:
            return w
    return default


def resolution_from_height(height: Optional[int]) -> str:
    return "4K" if height and int(height) >= 2160 else "1080p"


def _post(url, token, body, timeout=20):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Export-Worker-Token": token})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def _queue(body):
    os.makedirs(os.path.dirname(QUEUE_FILE), exist_ok=True)
    with open(QUEUE_FILE, "a") as f:
        f.write(json.dumps(body) + "\n")


def flush_queue() -> int:
    """Send reports that couldn't be delivered earlier. Returns how many went through."""
    s = settings()
    if not (s["url"] and s["token"]) or not os.path.exists(QUEUE_FILE):
        return 0
    with open(QUEUE_FILE) as f:
        pending = [json.loads(l) for l in f if l.strip()]
    left, sent = [], 0
    for body in pending:
        try:
            _post(s["url"] + "/finished", s["token"], body)
            sent += 1
        except urllib.error.HTTPError as e:
            if e.code in (400, 409, 422):  # server refused this report for good; don't loop on it
                continue
            left.append(body)
        except Exception:
            left.append(body)
    with open(QUEUE_FILE, "w") as f:
        f.writelines(json.dumps(b) + "\n" for b in left)
    return sent


def report_export(path: Optional[str], succeeded: bool, engine: str = "creatorone",
                  export_kind: Optional[str] = None, resolution: str = "1080p",
                  title: Optional[str] = None, error: Optional[str] = None,
                  export_id: Optional[str] = None, source: str = "cinema_studios") -> dict:
    """
    Call once when an export ends. Returns the server's answer, or
    {"queued": True} if it couldn't be reached, or {"skipped": reason}.
    """
    s = settings()
    if not configured():
        return {"skipped": "billing not configured"}
    kind = export_kind or kind_from_filename(path or "")
    body = {
        "external_id": export_id or f"{source}:{uuid.uuid4().hex}",
        "creator_id": s["account"],
        "status": "succeeded" if succeeded else "failed",
        "engine": engine,
        "export_kind": kind,
        "resolution": resolution,
        "title": title or (os.path.basename(path) if path else None),
        "source": source,
        "reported_at": time.time(),
    }
    if succeeded:
        try:
            body["duration_seconds"] = round(measure_seconds(path), 3)
        except Exception as e:  # file can't be measured -> it's a failed export, never charged
            body.update(status="failed", error=f"output unreadable: {e}")
    else:
        body["error"] = (error or "export failed")[:500]
    body.pop("reported_at", None)
    try:
        flush_queue()
        return _post(s["url"] + "/finished", s["token"], body)
    except urllib.error.HTTPError as e:
        if e.code in (400, 409, 422):
            return {"error": e.code, "detail": e.read().decode()[:300]}
        _queue(body)
        return {"queued": True, "external_id": body["external_id"]}
    except Exception:
        _queue(body)
        return {"queued": True, "external_id": body["external_id"]}


def balance(resolution: str = "1080p") -> Optional[float]:
    """Credits left for this creator, or None if unknown/offline."""
    s = settings()
    if not configured():
        return None
    q = urllib.parse.urlencode({"creator_id": s["account"], "resolution": resolution})
    req = urllib.request.Request(f"{s['url']}/balance?{q}", headers={"X-Export-Worker-Token": s["token"]})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return float(json.loads(r.read().decode())["credits"])
    except Exception:
        return None

