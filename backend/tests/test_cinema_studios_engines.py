"""Pytest for the 5 new Creator One Cinema Studios engines."""
from fastapi.testclient import TestClient

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server import app  # noqa: E402

# Who may call these engines is tested in test_route_policy.py; here the central
# "signed in for changes" check stands in a signed-in caller.
from security import route_policy as _rp  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _signed_in_stand_in():
    app.dependency_overrides[_rp.signed_in_for_changes] = lambda: None
    yield
    app.dependency_overrides.pop(_rp.signed_in_for_changes, None)

client = TestClient(app)

BANNED = ["seedance", "bytedance", "ltx", "musetalk", "wav2lip", "sadtalker", "rife", "gfpgan", "real-esrgan", "codeformer", "blendergpt"]


def _nomenclature_check(response):
    body = response.text.lower()
    for term in BANNED:
        assert term not in body, f"banned: {term}"


# ─── Cinematic Brain ────────────────────────────────────────────────────

def test_cinematic_brain_info():
    r = client.get("/api/cinematic-brain/info")
    assert r.status_code == 200
    j = r.json()
    assert j["engine"] == "Cinematic Brain"
    assert len(j["lens_system"]) == 5
    assert "Action" in j["genre_camera_rules"]
    _nomenclature_check(r)


def test_cinematic_brain_kaiju_picks_wide_lens():
    r = client.post("/api/cinematic-brain/plan", json={
        "scene_text": "The titan rises above the skyline.",
        "genre": "Kaiju", "emotion": "awe", "scale": "epic"
    })
    assert r.status_code == 200
    j = r.json()
    assert j["recommended_lens"]["range"] == "18-24mm"
    assert "ground POV" in j["camera_rules"]["movement"] or "low angle pan" in j["camera_rules"]["movement"]
    assert len(j["shots"]) >= 3


def test_cinematic_brain_drama_intimate_picks_close_lens():
    r = client.post("/api/cinematic-brain/plan", json={
        "scene_text": "She wept quietly.",
        "genre": "Drama", "emotion": "sadness", "scale": "intimate"
    })
    j = r.json()
    assert j["recommended_lens"]["range"] == "50-85mm"
    assert "static" in j["camera_rules"]["movement"] or "slow push-in" in j["camera_rules"]["movement"]


def test_cinematic_brain_action_picks_action_lens():
    r = client.post("/api/cinematic-brain/plan", json={
        "scene_text": "She lunged and struck.", "genre": "Action", "emotion": "rage", "scale": "personal"
    })
    j = r.json()
    assert j["recommended_lens"]["range"] in ("24-35mm",)
    # Action coverage should include an Action Beat shot
    labels = [s["shot_label"] for s in j["shots"]]
    assert any("Action" in la for la in labels)


# ─── PictureBoardus ─────────────────────────────────────────────────────

def test_pictureboardus_info():
    r = client.get("/api/storyboard/info")
    assert r.status_code == 200
    _nomenclature_check(r)
    assert "5120x2160" in r.json()["supported_resolutions"]


def test_pictureboardus_default_breakdown():
    r = client.post("/api/storyboard/breakdown", json={
        "scene_title": "Final Battle",
        "scene_text": "Hana faces the kaiju as the city burns.",
    })
    assert r.status_code == 200
    j = r.json()
    assert j["frame_count"] == 4
    assert j["frames"][0]["shot_label"] == "Establishing"
    for f in j["frames"]:
        assert f["image_url"].startswith("http")
        assert f["prompt"]


# ─── Enhancement ────────────────────────────────────────────────────────

def test_enhance_info():
    r = client.get("/api/enhance/info")
    assert r.status_code == 200
    j = r.json()
    assert j["engine"] == "Enhancement System"
    assert any(x["label"] == "5K Cinema" for x in j["resolutions"]["21:9"])
    _nomenclature_check(r)


def test_enhance_5k_cinema():
    r = client.post("/api/enhance/process", json={
        "source_url": "/video/test.mp4", "target_label": "5K Cinema", "aspect": "21:9", "quality": "cinematic"
    })
    assert r.status_code == 200
    j = r.json()
    assert j["output_resolution"] == "5120x2160"
    assert j["aspect"] == "21:9"
    assert j["estimated_seconds"] > 0


def test_enhance_rejects_bad_label():
    r = client.post("/api/enhance/process", json={
        "source_url": "x", "target_label": "10K Imagination", "aspect": "16:9"
    })
    assert r.status_code == 422


def test_enhance_resolutions_endpoint():
    r = client.get("/api/enhance/resolutions?aspect=16:9")
    assert r.status_code == 200
    assert len(r.json()["resolutions"]) == 3
    r2 = client.get("/api/enhance/resolutions?aspect=invalid")
    assert r2.status_code == 422


# ─── Crowd ──────────────────────────────────────────────────────────────

def test_crowd_info_has_5_types_and_4_scales():
    r = client.get("/api/crowd/info")
    assert r.status_code == 200
    j = r.json()
    assert len(j["types"]) == 5
    assert set(j["scales"].keys()) == {"small", "medium", "large", "massive"}
    _nomenclature_check(r)


def test_crowd_configure_military_large():
    r = client.post("/api/crowd/configure", json={
        "crowd_id": "CROWD002", "scale": "large", "environment": "battlefield", "behavior": "formation"
    })
    assert r.status_code == 200
    j = r.json()
    assert j["name"] == "Military"
    assert 200 <= j["estimated_count"] <= 1000
    assert len(j["placement_grid"]) == 3
    assert len(j["placement_grid"][0]) == 6


def test_crowd_configure_unknown_id_404():
    r = client.post("/api/crowd/configure", json={"crowd_id": "CROWD999", "scale": "small"})
    assert r.status_code in (404, 422)


# ─── Evolution Memory ───────────────────────────────────────────────────

def test_evolution_info_and_empty_insights():
    # Reset to known state
    client.delete("/api/evolution/reset")
    r = client.get("/api/evolution/info")
    assert r.status_code == 200
    assert r.json()["engine"] == "Evolution Memory"
    ins = client.get("/api/evolution/insights").json()
    assert ins["record_count"] == 0


def test_evolution_record_and_insights():
    client.delete("/api/evolution/reset")
    payload = {
        "project_id": "P-TEST",
        "project_title": "Test Project",
        "actor_scores": [{"actor_id": "ACTOR001", "name": "Caleb", "score": 0.8}],
        "chemistry": [{"actor_ids": ["ACTOR001", "ACTOR002"], "chemistry": 0.85}],
        "camera_success": 0.9,
        "audience_response": 0.75,
    }
    r = client.post("/api/evolution/record", json=payload)
    assert r.status_code == 200
    assert r.json()["total_records"] == 1
    ins = client.get("/api/evolution/insights").json()
    assert ins["record_count"] == 1
    assert ins["avg_camera_success"] == 0.9
    assert ins["top_actors"][0]["actor_id"] == "ACTOR001"
    hist = client.get("/api/evolution/actor/ACTOR001/history").json()
    assert hist["appearances"] == 1


def test_evolution_actor_404():
    client.delete("/api/evolution/reset")
    r = client.get("/api/evolution/actor/UNKNOWN/history")
    assert r.status_code == 404
