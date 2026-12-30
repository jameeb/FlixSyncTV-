"""Pytest for Script Intelligence + AI Budget Engine."""
from fastapi.testclient import TestClient

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server import app  # noqa: E402

# These tests check the engine's answers. Who may call it is tested in test_route_policy.py;
# here the central "signed in for changes" check stands in a signed-in caller.
from security import route_policy as _rp  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _signed_in_stand_in():
    app.dependency_overrides[_rp.signed_in_for_changes] = lambda: None
    yield
    app.dependency_overrides.pop(_rp.signed_in_for_changes, None)


client = TestClient(app)


def test_info():
    r = client.get("/api/script-intel/info")
    assert r.status_code == 200
    j = r.json()
    assert j["engine"] == "Script Intelligence"
    assert j["budget_tiers"] == ["Low", "Medium", "High", "Ultra"]
    # Nomenclature gate
    body = r.text.lower()
    for banned in ["seedance", "bytedance", "ltx", "wan ", "musetalk", "wav2lip", "sadtalker"]:
        assert banned not in body, f"banned token: {banned}"


def test_analyze_empty_script_returns_422():
    # Pydantic v2 returns 422 for min_length violation
    r = client.post("/api/script-intel/analyze", json={"script": ""})
    assert r.status_code in (422, 400)


def test_analyze_returns_full_schema():
    payload = {
        "title": "The Bamboo Pact",
        "script": (
            "Scene: A quiet morning. Rain drifted. Hana stood by the door.\n\n"
            "Scene: \"You came,\" Ren said. Hana did not answer.\n\n"
            "Scene: Hana lunged. Ren parried. Hana struck. Fists fight.\n\n"
            "Scene: Hana SCREAMED. Explosions rippled. Light unleashed."
        ),
    }
    r = client.post("/api/script-intel/analyze", json=payload)
    assert r.status_code == 200
    j = r.json()
    assert j["title"] == "The Bamboo Pact"
    assert j["scene_count"] == 4
    assert j["primary_genre"] in ("Action", "Drama", "Horror")  # action dominates
    assert "Hana" in [c["name"] for c in j["characters"]]
    assert "Ren" in [c["name"] for c in j["characters"]]
    # Scene must NOT be a character
    assert "Scene" not in [c["name"] for c in j["characters"]]
    assert j["budget"]["tier"] in ("Low", "Medium", "High", "Ultra")
    assert j["format"] in ("Short", "Episode", "Film", "Series", "Anthology")


def test_budget_tier_scales_with_complexity():
    # Compact = Low
    small = client.post("/api/script-intel/analyze", json={
        "script": "Scene: A quiet morning. The cat slept. Scene: She left."
    }).json()
    assert small["budget"]["tier"] == "Low"

    # Heavy VFX + crowds = should escalate
    heavy_script = (
        "Scene: The army marched. " * 5
        + "Explosions ripped through the sky. " * 6
        + "Magic spells, portals, fire, smoke, lasers, shockwaves. " * 4
        + "The crowd of civilians screamed. " * 4
        + "Battalion charged. " * 3
    )
    heavy = client.post("/api/script-intel/analyze", json={"script": heavy_script}).json()
    assert heavy["budget"]["tier"] in ("Medium", "High", "Ultra")


def test_nomenclature_gate_on_analyze_response():
    payload = {"script": "Scene: A monster appeared. Hana fought. The end."}
    r = client.post("/api/script-intel/analyze", json=payload)
    body = r.text.lower()
    for banned in ["seedance", "bytedance", "musetalk", "wav2lip", "sadtalker", "rife", "gfpgan", "real-esrgan"]:
        assert banned not in body, f"banned token leaked: {banned}"
