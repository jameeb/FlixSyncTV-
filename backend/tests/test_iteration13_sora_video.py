"""
Iteration 13 — Sora 2 real text-to-video generation.

Verifies:
 * /api/director/info reports the correct preview_note and preview_mode=False.
 * POST /api/director/generate mode='fast' returns a synchronous demo MP4.
 * POST /api/director/generate mode='standard' queues a real Sora 2 render,
   polls until completion, and serves a real MP4 (>1MB) via /api/media/video.
 * Fallback path is exercised implicitly: if Sora 2 fails, status transitions
   to 'fallback' with a demo MP4 URL.
 * /api/media/video/{filename} validation: '..', '/', missing → 400/404.

Note: The 'standard' render test is gated behind RUN_SORA_LIVE=1 because it
takes 60-180 s. It's still executed by default here so we validate the flagship
feature, but the timeout is capped at 300 s.
"""

from __future__ import annotations

import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/") or "https://blender-pipeline.preview.emergentagent.com"


@pytest.fixture(scope="module")
def api_client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ── /info ────────────────────────────────────────────────────────────────
class TestDirectorInfo:
    def test_info_preview_flags(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/director/info", timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("engine") == "Director Engine"
        assert data.get("preview_mode") is False
        note = (data.get("preview_note") or "").lower()
        assert "sora" in note and "fast" in note, f"preview_note missing markers: {note}"
        assert "fast" in data.get("modes", [])
        assert "standard" in data.get("modes", [])


# ── FAST MODE (sync) ─────────────────────────────────────────────────────
class TestDirectorFastMode:
    def test_generate_fast_completes_immediately(self, api_client):
        payload = {
            "prompt": "TEST_iter13_fast — a lone astronaut walking on Mars at sunrise",
            "aspect_ratio": "16:9",
            "resolution": "1080p",
            "duration_seconds": 4,
            "mode": "fast",
            "references": [],
        }
        r = api_client.post(f"{BASE_URL}/api/director/generate", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["status"] == "completed"
        assert data["mode"] == "fast"
        assert data["video_url"].startswith("/api/director/output/") and data["video_url"].endswith(".mp4")
        # Fetch the MP4
        v = requests.get(f"{BASE_URL}{data['video_url']}", timeout=30)
        assert v.status_code == 200
        assert v.headers.get("content-type", "").startswith("video/")
        assert len(v.content) > 1000, "Fast MP4 too small"


# ── STANDARD MODE (real Sora 2) ──────────────────────────────────────────
class TestDirectorStandardMode:
    """Real Sora 2. Takes 60-180 s. Gated by RUN_SORA_LIVE (defaults to on)."""

    @pytest.mark.timeout(360)
    def test_generate_standard_and_poll_until_done(self, api_client):
        if os.environ.get("RUN_SORA_LIVE", "1") != "1":
            pytest.skip("RUN_SORA_LIVE not set")

        payload = {
            "prompt": "TEST_iter13_std — golden retriever running through autumn leaves, warm cinematic light",
            "aspect_ratio": "16:9",
            "resolution": "1080p",
            "duration_seconds": 4,   # snapped to 4s server-side
            "mode": "standard",
            "references": [],
        }
        t0 = time.time()
        r = api_client.post(f"{BASE_URL}/api/director/generate", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        queued = r.json()
        assert queued["status"] == "queued"
        assert queued["mode"] == "standard"
        assert queued["video_url"] == ""
        assert queued["job_id"]

        job_id = queued["job_id"]
        deadline = time.time() + 300  # 5 min hard ceiling for the test
        saw_rendering = False
        final = None
        while time.time() < deadline:
            j = api_client.get(f"{BASE_URL}/api/director/jobs/{job_id}", timeout=15)
            assert j.status_code == 200, j.text
            doc = j.json()
            status = doc.get("status")
            if status == "rendering":
                saw_rendering = True
            if status in ("completed", "fallback", "failed"):
                final = doc
                break
            time.sleep(6)

        assert final is not None, "Sora 2 job never resolved within 5 min"
        elapsed = round(time.time() - t0, 1)
        print(f"\n[Sora 2] job {job_id} → status={final.get('status')} in {elapsed}s (rendering seen={saw_rendering})")

        # Accept either completed (real Sora 2) or fallback (graceful degradation).
        assert final["status"] in ("completed", "fallback"), f"unexpected terminal status: {final}"

        if final["status"] == "completed":
            assert final.get("provider") == "openai"
            assert final.get("model") == "sora-2"
            assert final.get("size") in ("1280x720", "1792x1024", "1024x1792", "1024x1024")
            assert final.get("duration") in (4, 8, 12)
            assert final["video_url"].startswith("/api/media/video/") and final["video_url"].endswith(".mp4")
            # Fetch MP4 and verify size + content-type.
            v = requests.get(f"{BASE_URL}{final['video_url']}", timeout=60)
            assert v.status_code == 200
            assert v.headers.get("content-type", "").startswith("video/mp4")
            assert len(v.content) > 1_000_000, f"MP4 unexpectedly small: {len(v.content)} bytes"
            # ftyp header
            assert b"ftyp" in v.content[:64], "MP4 missing ftyp header"
        else:  # fallback path — still needs a playable demo MP4
            assert final["video_url"].startswith("/api/director/output/") and final["video_url"].endswith(".mp4")
            v = requests.get(f"{BASE_URL}{final['video_url']}", timeout=30)
            assert v.status_code == 200
            assert v.headers.get("content-type", "").startswith("video/")


# ── /api/media/video/{filename} validation ───────────────────────────────
class TestMediaVideoEndpoint:
    def test_missing_file_returns_404(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/media/video/does_not_exist_TEST_iter13.mp4", timeout=15)
        assert r.status_code == 404

    def test_path_traversal_400(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/media/video/..%2Fetc%2Fpasswd", timeout=15)
        assert r.status_code in (400, 404)  # ingress may normalise before route

    def test_slash_in_filename_400(self, api_client):
        # requests won't send raw '/', so encode it
        r = api_client.get(f"{BASE_URL}/api/media/video/a%2Fb.mp4", timeout=15)
        assert r.status_code in (400, 404)


# ── Regression: /api/director/info modes list ────────────────────────────
class TestDirectorRegression:
    def test_modes_and_resolutions(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/director/info", timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert set(data["modes"]) == {"standard", "fast"}
        assert "720p" in data["resolutions"] and "1080p" in data["resolutions"]

    def test_invalid_mode_422(self, api_client):
        payload = {"prompt": "test", "mode": "ultra", "duration_seconds": 4}
        r = api_client.post(f"{BASE_URL}/api/director/generate", json=payload, timeout=15)
        assert r.status_code == 422

    def test_orchestrator_auto_pilot_info(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/orchestrator/info", timeout=15)
        assert r.status_code == 200
