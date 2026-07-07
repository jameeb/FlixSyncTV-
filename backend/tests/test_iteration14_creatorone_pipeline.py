"""
Iteration 14 — CreatorOne v4.0 Internal Routing Pipeline (Director Engine)
==========================================================================
Tests the vendor-neutral Motion Engine simulation path:

* /api/director/info            → pipeline of 10 stages, no vendor names
* /api/director/generate        → standard (async, queued) and fast (sync)
* /api/director/jobs/{job_id}   → live stage progress, final completed doc
* /api/director/jobs            → recent job listing, 404 for bad id
* /api/director/output/<file>   → served MP4 (real bytes)
"""

from __future__ import annotations

import os
import re
import time

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://blender-pipeline.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api/director"

# Proprietary vendor names that must NOT appear. "Open-Sora" (hpcaitech OSS
# project) is explicitly permitted — it is the self-hosted, swappable GPU
# executor documented in motion_engine.py, not a proprietary vendor.
PROPRIETARY_VENDORS = ["sora 2", "sora2", "openai sora", "veo 2", "veo 3", "runway gen", "pika labs", "kling ai"]


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ── /info ───────────────────────────────────────────────────────────
class TestDirectorInfo:
    def test_info_returns_pipeline_of_10_stages(self, session):
        r = session.get(f"{API}/info", timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "pipeline" in data
        pipeline = data["pipeline"]
        assert isinstance(pipeline, list)
        assert len(pipeline) == 10, f"Expected 10 stages, got {len(pipeline)}: {pipeline}"
        assert data.get("gpu_node_attached") is False
        assert data.get("engine") == "Director Engine"

    def test_info_has_no_proprietary_vendor_names(self, session):
        r = session.get(f"{API}/info", timeout=15)
        assert r.status_code == 200
        body = r.text.lower()
        for vendor in PROPRIETARY_VENDORS:
            assert vendor not in body, f"Proprietary vendor '{vendor}' leaked into /info: {r.text}"


# ── /generate standard (async pipeline) ─────────────────────────────
class TestStandardPipeline:
    @pytest.fixture(scope="class")
    def queued_job(self, session):
        payload = {
            "prompt": "TEST_iter14 A neon-lit rain-slicked alley, slow dolly-in",
            "aspect_ratio": "16:9",
            "resolution": "720p",
            "duration_seconds": 4,
            "mode": "standard",
        }
        r = session.post(f"{API}/generate", json=payload, timeout=20)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("status") == "queued"
        assert isinstance(data.get("job_id"), str) and len(data["job_id"]) > 10
        return data

    def test_generate_returns_queued_immediately(self, queued_job):
        assert queued_job["status"] == "queued"
        assert queued_job["mode"] == "standard"
        assert queued_job["aspect_ratio"] == "16:9"
        assert queued_job["resolution"] == "720p"
        assert queued_job["duration_seconds"] == 4

    def test_polling_shows_stage_progression(self, session, queued_job):
        job_id = queued_job["job_id"]
        deadline = time.monotonic() + 40
        seen_rendering = False
        seen_stage_names: set[str] = set()
        seen_pending_running_done = {"pending": False, "running": False, "done": False}
        final_doc = None
        while time.monotonic() < deadline:
            r = session.get(f"{API}/jobs/{job_id}", timeout=15)
            assert r.status_code == 200, r.text
            doc = r.json()
            status = doc.get("status")
            if status == "rendering":
                seen_rendering = True
                assert doc.get("stage_total") == 10
                assert 1 <= doc.get("stage_index", 0) <= 10
                assert isinstance(doc.get("current_stage"), str) and doc["current_stage"]
                seen_stage_names.add(doc["current_stage"])
                stages = doc.get("stages") or []
                assert len(stages) == 10
                for s in stages:
                    st = s.get("status")
                    if st in seen_pending_running_done:
                        seen_pending_running_done[st] = True
            if status == "completed":
                final_doc = doc
                break
            time.sleep(1.0)

        assert seen_rendering, "Never observed status='rendering' during polling"
        assert final_doc is not None, "Pipeline did not complete within 40s"
        # We should have observed multiple different current_stage names
        assert len(seen_stage_names) >= 2, f"Only saw stages: {seen_stage_names}"
        # We should have seen at least running and done across the polling window
        assert seen_pending_running_done["running"], "Never saw a stage in 'running' state"
        assert seen_pending_running_done["done"], "Never saw a stage transition to 'done'"

    def test_final_job_document(self, session, queued_job):
        job_id = queued_job["job_id"]
        # ensure completed
        for _ in range(30):
            r = session.get(f"{API}/jobs/{job_id}", timeout=15)
            doc = r.json()
            if doc.get("status") == "completed":
                break
            time.sleep(1)
        else:
            pytest.fail("Job did not complete in time")

        assert doc["status"] == "completed"
        assert doc.get("engine") == "CreatorOne Motion Engine"
        assert doc.get("engine_mode") == "simulated"
        note = (doc.get("note") or "").lower()
        assert "simulation" in note or "gpu" in note or "routing" in note, f"note lacks simulation/gpu/routing context: {note}"
        video_url = doc.get("video_url") or ""
        assert video_url.startswith("/api/director/output/") and video_url.endswith(".mp4"), video_url
        # No proprietary vendors in the whole doc payload.  "Open-Sora"
        # (hpcaitech OSS project) is the intentional self-hosted executor
        # and is allowed to appear in notes / stage details.
        body = str(doc).lower()
        for vendor in PROPRIETARY_VENDORS:
            assert vendor not in body, f"Proprietary vendor '{vendor}' leaked into job doc: {doc}"

    def test_video_url_serves_real_mp4(self, session, queued_job):
        job_id = queued_job["job_id"]
        r = session.get(f"{API}/jobs/{job_id}", timeout=15)
        doc = r.json()
        video_url = doc.get("video_url")
        assert video_url
        full = f"{BASE_URL}{video_url}"
        v = session.get(full, timeout=30)
        assert v.status_code == 200, v.text
        ctype = v.headers.get("content-type", "")
        assert "video/mp4" in ctype or ctype.startswith("video/"), ctype
        assert len(v.content) > 200_000, f"MP4 unexpectedly small: {len(v.content)} bytes"


# ── /generate fast (sync placeholder) ───────────────────────────────
class TestFastMode:
    def test_fast_completes_synchronously(self, session):
        payload = {
            "prompt": "TEST_iter14 fast-mode smoke test",
            "aspect_ratio": "16:9",
            "resolution": "720p",
            "duration_seconds": 4,
            "mode": "fast",
        }
        r = session.post(f"{API}/generate", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["status"] == "completed"
        assert data["video_url"].startswith("/api/director/output/")
        assert data["video_url"].endswith(".mp4")
        v = session.get(f"{BASE_URL}{data['video_url']}", timeout=30)
        assert v.status_code == 200
        assert len(v.content) > 10_000


# ── /jobs listing + 404 ─────────────────────────────────────────────
class TestJobsListing:
    def test_list_jobs_returns_recent(self, session):
        r = session.get(f"{API}/jobs?limit=5", timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert "jobs" in data and isinstance(data["jobs"], list)
        assert data.get("count") == len(data["jobs"])

    def test_bad_job_id_returns_404(self, session):
        r = session.get(f"{API}/jobs/does-not-exist-xyz-123", timeout=15)
        assert r.status_code == 404
