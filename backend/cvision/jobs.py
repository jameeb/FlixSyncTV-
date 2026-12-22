"""The one CVision job manager. Every generation (text-to-image, image-to-image, inpaint, outpaint,
variations, reference edits, layer blending, AI upscale refine) is a job here.

Jobs are stored in MongoDB (cvision_jobs) so the UI can poll them; workers are asyncio tasks that run
the blocking engine call in a thread, so the API stays responsive while the CPU works.
"""
from __future__ import annotations

import asyncio
import logging
import time
import traceback
from typing import Dict, List, Optional

from db import db
from ecosystem.common import clean, new_id, now_iso

from . import config, library, registry
from .adapters.base import EngineError, GenerationRequest

log = logging.getLogger("cvision.jobs")


class JobError(Exception):
    def __init__(self, message: str, status: int = 400, code: str = "job_error"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


class JobManager:
    def __init__(self):
        self.queue: Optional[asyncio.Queue] = None
        self.workers: List[asyncio.Task] = []
        self._loop = None
        self._cancel: set = set()

    def _ensure(self):
        loop = asyncio.get_running_loop()
        if self.queue is None or self._loop is not loop or all(w.done() for w in self.workers):
            self._loop = loop
            self.queue = asyncio.Queue()
            self.workers = [loop.create_task(self._worker(i)) for i in range(config.worker_count())]

    async def submit(self, owner_id: str, kind: str, spec: Dict, prepared: Dict) -> Dict:
        """spec: what the person asked for (saved as-is). prepared: the resolved GenerationRequest fields plus
        PIL images (not saved)."""
        self._ensure()
        jid = new_id("job_")
        doc = {"id": jid, "owner_id": owner_id, "kind": kind, "status": "queued", "spec": spec,
               "engine": prepared["engine"], "created_at": now_iso(), "progress": 0.0, "image_ids": [],
               "timings": {}, "error": None, "notes": prepared.get("notes", {})}
        await db.cvision_jobs.insert_one(dict(doc))
        await self.queue.put((jid, owner_id, prepared))
        return clean(doc)

    async def get(self, owner_id: str, jid: str) -> Dict:
        doc = clean(await db.cvision_jobs.find_one({"id": jid, "owner_id": owner_id}))
        if not doc:
            raise JobError("Job not found", 404)
        if doc.get("image_ids"):
            doc["images"] = [await library.get(owner_id, i) for i in doc["image_ids"]]
        return doc

    async def list(self, owner_id: str, limit: int = 30) -> List[Dict]:
        cur = db.cvision_jobs.find({"owner_id": owner_id}).sort("created_at", -1).limit(max(1, min(limit, 200)))
        return [clean(d) async for d in cur]

    async def cancel(self, owner_id: str, jid: str) -> Dict:
        doc = await self.get(owner_id, jid)
        if doc["status"] == "queued":
            self._cancel.add(jid)
            await db.cvision_jobs.update_one({"id": jid}, {"$set": {"status": "cancelled", "finished_at": now_iso()}})
        elif doc["status"] == "running":
            raise JobError("This job is already running and will finish its current image.", 409)
        return await self.get(owner_id, jid)

    async def wait(self, owner_id: str, jid: str, timeout: float = 600) -> Dict:
        end = time.time() + timeout
        while time.time() < end:
            doc = await self.get(owner_id, jid)
            if doc["status"] in ("done", "failed", "cancelled"):
                return doc
            await asyncio.sleep(0.25)
        raise JobError("Timed out waiting for the job", 504)

    async def _worker(self, n: int):
        while True:
            jid, owner_id, prepared = await self.queue.get()
            try:
                if jid in self._cancel:
                    self._cancel.discard(jid)
                    continue
                await self._run(jid, owner_id, prepared)
            except Exception as e:   # never let one job kill the worker
                log.error("job %s crashed: %s\n%s", jid, e, traceback.format_exc())
                await db.cvision_jobs.update_one({"id": jid}, {"$set": {"status": "failed", "error": str(e),
                                                                        "finished_at": now_iso()}})
            finally:
                self.queue.task_done()

    async def _run(self, jid: str, owner_id: str, prepared: Dict):
        started = time.perf_counter()
        await db.cvision_jobs.update_one({"id": jid}, {"$set": {"status": "running", "started_at": now_iso()}})
        engine = registry.get(prepared["engine"])
        req: GenerationRequest = prepared["request"]
        total = max(1, int(req.batch))
        per_call = max(1, min(total, engine.capabilities().max_batch))
        results, call_times = [], []
        base_seed = req.seed
        done = 0
        try:
            while done < total:
                n = min(per_call, total - done)
                sub = GenerationRequest(**{**req.__dict__, "batch": n,
                                           "seed": (base_seed + done) if base_seed is not None else None})
                t0 = time.perf_counter()
                out = await asyncio.to_thread(engine.generate, sub)
                call_times.append(round(time.perf_counter() - t0, 3))
                results.extend(out[:n])
                done += n
                await db.cvision_jobs.update_one({"id": jid}, {"$set": {"progress": round(done / total, 3)}})
        except EngineError as e:
            await db.cvision_jobs.update_one({"id": jid}, {"$set": {
                "status": "failed", "error": e.message, "error_code": e.code, "finished_at": now_iso(),
                "timings": {"engine_calls_s": call_times}}})
            return
        post = prepared.get("postprocess")
        ids = []
        for i, g in enumerate(results):
            img = post(g.image) if post else g.image
            recipe = {**prepared["recipe"], "seed": g.seed, "engine_meta": g.meta, "job_id": jid, "index": i}
            saved = await library.save_image(owner_id, img, recipe, parent_id=prepared.get("parent_id"),
                                             source="generated" if not prepared.get("parent_id") else "edited")
            ids.append(saved["id"])
        total_s = round(time.perf_counter() - started, 3)
        await db.cvision_jobs.update_one({"id": jid}, {"$set": {
            "status": "done", "image_ids": ids, "progress": 1.0, "finished_at": now_iso(),
            "timings": {"total_s": total_s, "engine_calls_s": call_times,
                        "per_image_s": round(sum(call_times) / max(1, len(results)), 3)}}})


manager = JobManager()


async def recover_after_restart():
    """Jobs that were queued or running when the server stopped can't resume (their images were in memory)."""
    await db.cvision_jobs.update_many({"status": {"$in": ["queued", "running"]}},
                                      {"$set": {"status": "failed", "error": "The server restarted; run it again.",
                                                "finished_at": now_iso()}})
