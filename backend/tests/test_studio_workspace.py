"""Studio Workspace backend regression — verifies the 3 APIs that power /creator/studio."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://blender-pipeline.preview.emergentagent.com").rstrip("/")


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def creator_token(session):
    r = session.post(f"{BASE_URL}/api/auth/login",
                     json={"email": "creator@test.com", "password": "password123"})
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    data = r.json()
    assert "access_token" in data
    assert data.get("user", {}).get("role") == "creator"
    return data["access_token"]


# ── /api/cast/actors used by AssetLibrary ──
class TestAssetLibrary:
    def test_actors_roster(self, session):
        r = session.get(f"{BASE_URL}/api/cast/actors")
        assert r.status_code == 200
        data = r.json()
        actors = data.get("actors", [])
        assert isinstance(actors, list)
        assert len(actors) >= 8, f"expected >=8 default actors, got {len(actors)}"
        # field shape used by AssetLibrary
        a = actors[0]
        assert "id" in a
        assert "name" in a


# ── /api/storyboard/breakdown used by ShotTimeline AI Break Down ──
class TestStoryboardBreakdown:
    def test_breakdown_returns_frames(self, session):
        payload = {
            "scene_title": "Opening Scene",
            "scene_text": "A lone protagonist walks through a rain-soaked alley at dusk. Neon signs reflect off puddles. A shadow follows from the rooftops.",
            "resolution": "3840x2160",
            "art_style": "cinematic, photoreal, film grain",
        }
        r = session.post(f"{BASE_URL}/api/storyboard/breakdown", json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        frames = data.get("frames", [])
        assert isinstance(frames, list) and len(frames) >= 1
        f = frames[0]
        # ShotTimeline expects these fields
        for k in ("shot_label", "lens_mm", "movement", "emotion"):
            assert k in f, f"missing {k} in frame: {f}"


# ── /api/director/generate used by CinemaPreview Render ──
class TestDirectorGenerate:
    def test_generate_valid_params(self, session):
        payload = {
            "prompt": "Shot 1: Rain-soaked alley · 24mm · Tracking · Cinematic · neutral",
            "aspect_ratio": "16:9",
            "resolution": "1080p",
            "duration_seconds": 8,
            "mode": "standard",
            "references": [],
        }
        r = session.post(f"{BASE_URL}/api/director/generate", json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "job_id" in data or "id" in data
        # demo MP4 should be present
        assert "video_url" in data or "url" in data or "output_url" in data, \
            f"no video url in response: {list(data.keys())}"

    def test_generate_invalid_resolution_returns_422_with_detail_array(self, session):
        """Regression: error toast must handle Pydantic detail array without crashing React."""
        payload = {
            "prompt": "test",
            "resolution": "4k",  # invalid
            "duration_seconds": 5,
            "mode": "standard",
        }
        r = session.post(f"{BASE_URL}/api/director/generate", json=payload)
        assert r.status_code in (400, 422), r.text
        if r.status_code == 422:
            data = r.json()
            assert "detail" in data
            # Pydantic returns a list of error objects with .msg
            if isinstance(data["detail"], list):
                assert all(isinstance(e, dict) for e in data["detail"])

    def test_generate_invalid_duration(self, session):
        payload = {
            "prompt": "test",
            "resolution": "1080p",
            "duration_seconds": 60,  # > 15s limit
            "mode": "standard",
        }
        r = session.post(f"{BASE_URL}/api/director/generate", json=payload)
        assert r.status_code in (400, 422), r.text


# ── Regression from iteration_7 ──
class TestRebrandRegressions:
    def test_creator_plans_info_service_name(self, session):
        r = session.get(f"{BASE_URL}/api/creator-plans/info")
        assert r.status_code == 200
        data = r.json()
        assert data.get("service") == "Creator One Cinema Studios Subscriptions"
