"""The one CreatorOne 3D Runtime: adapter registry, job queue, workers, provenance.

* One queue, one job at a time by default (CREATORONE_3D_PARALLEL), so a small machine is never
  asked to run two heavy models at once.
* Every job runs in its own child process: a crash or a model's memory never stays in the web
  server, and "cancel" really stops the work (the process is ended).
* Each person sees only their own jobs; each job keeps a JSON record on disk, so status
  survives a restart (unfinished jobs are marked interrupted, never silently re-run).
* Every finished job carries provenance: adapter, licences, model file fingerprints, input
  fingerprints, settings, timings and machine.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
import uuid
from typing import Optional

from .adapters import Adapter, local_adapters

CONTRACT_VERSION = "1.0"
RUNTIME_NAME = "creatorone-3d-runtime"
STATES = ("queued", "running", "completed", "failed", "cancelled", "interrupted")
_FINGERPRINTS: dict[str, str] = {}


def fingerprint(path: str, big: int = 64 << 20) -> str:
    """sha256 of a file; for very large files, of its size plus first and last 64 MB."""
    st = os.stat(path)
    key = f"{path}:{st.st_size}:{int(st.st_mtime)}"
    if key in _FINGERPRINTS:
        return _FINGERPRINTS[key]
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if st.st_size <= 2 * big:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
            out = h.hexdigest()
        else:
            h.update(str(st.st_size).encode()); h.update(f.read(big)); f.seek(-big, 2); h.update(f.read(big))
            out = "partial:" + h.hexdigest()
    _FINGERPRINTS[key] = out
    return out


class Runtime:
    def __init__(self, folder: Optional[str] = None, adapters: Optional[list[Adapter]] = None,
                 per_person: int = 2, parallel: Optional[int] = None):
        self.folder = os.path.abspath(folder or os.environ.get("CREATORONE_3D_DATA", "/tmp/creatorone_3d"))
        os.makedirs(os.path.join(self.folder, "jobs"), exist_ok=True)
        self.adapters = {a.id: a for a in (adapters if adapters is not None else local_adapters())}
        self.per_person = per_person
        self.parallel = max(1, parallel or int(os.environ.get("CREATORONE_3D_PARALLEL", "1")))
        self.jobs: dict[str, dict] = {}
        self.procs: dict[str, subprocess.Popen] = {}
        self.lock = threading.RLock()
        self.wake = threading.Condition(self.lock)
        self.threads: list[threading.Thread] = []
        self._load()

    # ---------------------------------------------------------------- records
    def _record(self, job_id: str) -> str:
        return os.path.join(self.folder, "jobs", job_id, "job.json")

    def _save(self, job: dict) -> None:
        p = self._record(job["job_id"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w") as f:
            json.dump(job, f, indent=1)
        os.replace(tmp, p)

    def _load(self) -> None:
        root = os.path.join(self.folder, "jobs")
        for jid in os.listdir(root):
            p = self._record(jid)
            if not os.path.isfile(p):
                continue
            try:
                job = json.load(open(p))
            except (OSError, ValueError):
                continue
            if job.get("status") in ("queued", "running"):
                job["status"] = "interrupted"; job["error"] = "the runtime restarted before this job finished"
                self._save(job)
            self.jobs[job["job_id"]] = job

    # ---------------------------------------------------------------- contract
    def health(self) -> dict:
        ready = [a.id for a in self.adapters.values() if not a.missing()]
        return {"runtime": RUNTIME_NAME, "contract_version": CONTRACT_VERSION, "status": "healthy" if ready else "degraded",
                "providers": ready, "hardware": {"cpu": True, "gpu": _has_gpu(), "cores": os.cpu_count()}}

    def capabilities(self) -> list[dict]:
        return [a.describe() for a in self.adapters.values()]

    def adapter_for(self, task: str, wanted: Optional[str] = None) -> Adapter:
        if wanted:
            a = self.adapters.get(wanted)
            if not a:
                raise ValueError(f"this runtime has no adapter called {wanted}")
            if task not in a.tasks:
                raise ValueError(f"{wanted} does not do {task}; it does: {', '.join(a.tasks)}")
            miss = a.missing()
            if miss:
                raise RuntimeError(f"{wanted} is not ready on this machine: missing " + "; ".join(miss))
            return a
        able = [a for a in self.adapters.values() if task in a.tasks]
        ready = [a for a in able if not a.missing()]
        if ready:
            return ready[0]
        if able:
            raise RuntimeError(f"no adapter for {task} is ready on this machine: " +
                               "; ".join(f"{a.id} needs {', '.join(a.missing())}" for a in able))
        raise ValueError(f"no adapter in this runtime does {task}")

    # ---------------------------------------------------------------- jobs
    def submit(self, owner: str, task: str, inputs: list[str], prompt: str = "", options: Optional[dict] = None,
               provider: Optional[str] = None, project_id: str = "", job_id: Optional[str] = None) -> dict:
        a = self.adapter_for(task, provider)
        for p in inputs:
            if not os.path.isfile(p):
                raise ValueError("an input file is missing")
        with self.lock:
            active = sum(1 for j in self.jobs.values() if j["owner"] == owner and j["status"] in ("queued", "running"))
            if active >= self.per_person:
                raise ValueError(f"only {self.per_person} 3D jobs at a time per person")
            jid = job_id or uuid.uuid4().hex
            if jid in self.jobs:
                raise ValueError("job id already used")
            work = os.path.join(self.folder, "jobs", jid)
            os.makedirs(work, exist_ok=True)
            job = {"job_id": jid, "owner": owner, "project_id": project_id, "task": task, "provider": a.id,
                   "inputs": list(inputs), "prompt": prompt, "options": dict(options or {}), "status": "queued",
                   "progress": 0.0, "message": "waiting", "error": None, "artifacts": [], "metadata": {},
                   "created_at": time.time(), "started_at": None, "finished_at": None, "cancel": False}
            self.jobs[jid] = job
            self._save(job)
            self._start_threads()
            self.wake.notify_all()
            return self.view(owner, jid)

    def view(self, owner: Optional[str], job_id: str) -> Optional[dict]:
        j = self.jobs.get(job_id)
        if not j or (owner is not None and j["owner"] != owner):
            return None
        keys = ("job_id", "project_id", "task", "provider", "status", "progress", "message", "error", "metadata",
                "created_at", "started_at", "finished_at")
        out = {k: j.get(k) for k in keys}
        out["artifacts"] = [{k: a[k] for k in ("type", "name", "role", "bytes", "sha256") if k in a} for a in j.get("artifacts", [])]
        return out

    def list(self, owner: str, project_id: Optional[str] = None) -> list[dict]:
        return [self.view(owner, i) for i, j in sorted(self.jobs.items(), key=lambda kv: -kv[1]["created_at"])
                if j["owner"] == owner and (project_id is None or j["project_id"] == project_id)]

    def artifact_path(self, owner: str, job_id: str, name: str) -> Optional[str]:
        j = self.jobs.get(job_id)
        if not j or j["owner"] != owner or j["status"] != "completed":
            return None
        for a in j["artifacts"]:
            if a["name"] == name:
                return a["path"]
        return None

    def cancel(self, owner: Optional[str], job_id: str) -> Optional[dict]:
        with self.lock:
            j = self.jobs.get(job_id)
            if not j or (owner is not None and j["owner"] != owner):
                return None
            if j["status"] == "queued":
                j["status"], j["message"], j["finished_at"] = "cancelled", "cancelled before it started", time.time()
                self._save(j)
            elif j["status"] == "running":
                j["cancel"] = True
                p = self.procs.get(job_id)
                if p and p.poll() is None:
                    p.terminate()
            return self.view(owner, job_id)

    def wait(self, job_id: str, timeout: float = 3600) -> dict:
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:                      # the finished state and its saved record change together under this lock
                if self.jobs[job_id]["status"] not in ("queued", "running"):
                    return self.view(None, job_id)
            time.sleep(.5)
        raise TimeoutError(job_id)

    # ---------------------------------------------------------------- workers
    def _start_threads(self):
        self.threads = [t for t in self.threads if t.is_alive()]
        while len(self.threads) < self.parallel:
            t = threading.Thread(target=self._loop, daemon=True, name="creatorone-3d-worker"); t.start(); self.threads.append(t)

    def _loop(self):
        while True:
            with self.lock:
                j = next((q for q in sorted(self.jobs.values(), key=lambda q: q["created_at"]) if q["status"] == "queued"), None)
                if j is None:
                    self.wake.wait(timeout=30)
                    continue
                j["status"], j["started_at"], j["message"] = "running", time.time(), "starting"
                self._save(j)
            self._execute(j)

    def _execute(self, j: dict):
        work = os.path.dirname(self._record(j["job_id"]))
        progress_file = os.path.join(work, "progress.json")
        result_file = os.path.join(work, "result.json")
        spec = {k: j[k] for k in ("job_id", "task", "provider", "inputs", "prompt", "options")}
        with open(os.path.join(work, "spec.json"), "w") as f:
            json.dump(spec, f)
        env = dict(os.environ)
        pkg_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        env["PYTHONPATH"] = os.pathsep.join(x for x in (pkg_root, env.get("PYTHONPATH")) if x)
        log = open(os.path.join(work, "worker.log"), "w")
        p = subprocess.Popen([sys.executable, "-m", "creatorone_3d_generation.runtime.worker", work],
                             stdout=log, stderr=subprocess.STDOUT, env=env, cwd=work)
        with self.lock:
            self.procs[j["job_id"]] = p
        limit = float(j["options"].get("timeout_s", os.environ.get("CREATORONE_3D_TIMEOUT_S", 3600)))
        start = time.time()
        while p.poll() is None:
            if time.time() - start > limit:
                p.kill(); break
            try:
                pr = json.load(open(progress_file))
                j["progress"], j["message"] = float(pr.get("progress", 0)), str(pr.get("message", ""))[:200]
            except (OSError, ValueError):
                pass
            time.sleep(.5)
        p.wait(); log.close()
        with self.lock:
            self.procs.pop(j["job_id"], None)
            j["finished_at"] = time.time()
            if j.get("cancel"):
                j["status"], j["message"] = "cancelled", "cancelled while running"
            elif p.returncode == 0 and os.path.isfile(result_file):
                res = json.load(open(result_file))
                arts = []
                for a in res.get("artifacts", []):
                    if os.path.isfile(a["path"]):
                        arts.append({**a, "bytes": os.path.getsize(a["path"]), "sha256": fingerprint(a["path"])})
                j["artifacts"], j["metadata"] = arts, res.get("metadata", {})
                j["metadata"]["provenance"] = self._provenance(j)
                j["status"], j["progress"], j["message"] = "completed", 1.0, "done"
            else:
                err = ""
                try:
                    err = json.load(open(result_file)).get("error", "")
                except (OSError, ValueError):
                    pass
                if not err:
                    tail = open(os.path.join(work, "worker.log")).read()[-500:]
                    err = "timed out" if time.time() - start > limit else (tail.strip().splitlines() or ["the worker stopped"])[-1]
                j["status"], j["error"] = "failed", err[:500]
            self._save(j)

    def _provenance(self, j: dict) -> dict:
        a = self.adapters[j["provider"]]
        return {"runtime": RUNTIME_NAME, "contract_version": CONTRACT_VERSION, "adapter": a.id, "origin": a.origin,
                "code_license": a.code_license, "weights_license": a.weights_license,
                "model_files": {os.path.basename(f): fingerprint(f) for f in a.files() if f and os.path.isfile(f)},
                "inputs": [fingerprint(p) for p in j["inputs"] if os.path.isfile(p)],
                "options": j["options"], "machine": {"python": platform.python_version(), "system": platform.system(),
                                                     "cpu": platform.processor() or platform.machine(), "cores": os.cpu_count()},
                "seconds": round((j["finished_at"] or time.time()) - (j["started_at"] or time.time()), 1)}

    def purge(self, owner: str, job_id: str) -> bool:
        with self.lock:
            j = self.jobs.get(job_id)
            if not j or j["owner"] != owner or j["status"] in ("queued", "running"):
                return False
            shutil.rmtree(os.path.dirname(self._record(job_id)), ignore_errors=True)
            del self.jobs[job_id]
            return True


def _has_gpu() -> bool:
    try:
        import torch
        return bool(torch.cuda.is_available())
    except Exception:
        return False


_RUNTIME: Optional[Runtime] = None


def get_runtime() -> Runtime:
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = Runtime()
    return _RUNTIME
