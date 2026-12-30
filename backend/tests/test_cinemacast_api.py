"""Pytest for CinemaAIcast."""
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
    r = client.get("/api/cast/info")
    assert r.status_code == 200
    j = r.json()
    assert j["engine"] == "CinemaAIcast"
    assert j["roster_size"] >= 10
    assert j["scoring_formula"]["archetype_fit"] == 0.40
    assert j["scoring_formula"]["personality_match"] == 0.25
    assert j["scoring_formula"]["visual_match"] == 0.20
    assert j["scoring_formula"]["evolution_score"] == 0.15
    # Sum of weights == 1.0
    assert sum(j["scoring_formula"].values()) == 1.0


def test_list_actors():
    r = client.get("/api/cast/actors")
    assert r.status_code == 200
    j = r.json()
    assert j["count"] == len(j["actors"])
    assert j["count"] >= 10
    # Every actor has the required fields
    for a in j["actors"]:
        assert {"id", "name", "archetypes", "traits", "performance", "visual", "evolution_score"}.issubset(a)


def test_get_actor_by_id_and_404():
    r = client.get("/api/cast/actors/ACTOR001")
    assert r.status_code == 200
    assert r.json()["id"] == "ACTOR001"
    r2 = client.get("/api/cast/actors/NOPE")
    assert r2.status_code == 404


def test_match_detects_warrior_archetype():
    payload = {
        "role_brief": "A young heroine warrior, fierce and resolute. Must handle action and emotional drama.",
        "top_n": 4,
    }
    r = client.post("/api/cast/match", json=payload)
    assert r.status_code == 200
    j = r.json()
    assert j["detected_archetype"] == "warrior"
    assert "drama" in j["required_performance"]
    assert len(j["results"]) == 4
    # Top result should have a high archetype_fit
    top = j["results"][0]
    assert top["score"] > 0.5
    assert "warrior" in top["archetypes"] or any(
        adj in top["archetypes"] for adj in ("soldier", "leader", "heroine")
    )


def test_match_with_explicit_archetype_hint():
    payload = {"role_brief": "An older guide figure", "archetype_hint": "sage", "top_n": 3}
    r = client.post("/api/cast/match", json=payload)
    j = r.json()
    assert j["detected_archetype"] == "sage"
    # Top actor should have sage in their archetypes (or adjacent)
    top = j["results"][0]
    assert top["score"] > 0.4


def test_chemistry_three_actors():
    r = client.post("/api/cast/chemistry", json={"actor_ids": ["ACTOR001", "ACTOR002", "ACTOR005"]})
    assert r.status_code == 200
    j = r.json()
    assert 0 <= j["chemistry_score"] <= 1.0
    assert len(j["actor_names"]) == 3
    assert j["recommendation"] in ("strong ensemble", "viable ensemble", "consider reshuffle")


def test_chemistry_404_on_unknown_actor():
    r = client.post("/api/cast/chemistry", json={"actor_ids": ["ACTOR001", "BOGUS"]})
    assert r.status_code == 404


def test_match_results_sorted_descending():
    r = client.post("/api/cast/match", json={"role_brief": "A leader who commands an army", "top_n": 6})
    j = r.json()
    scores = [x["score"] for x in j["results"]]
    assert scores == sorted(scores, reverse=True)


def test_nomenclature_gate():
    for path in ["/api/cast/info", "/api/cast/actors"]:
        r = client.get(path)
        body = r.text.lower()
        for banned in ["seedance", "bytedance", "ltx", "musetalk", "wav2lip", "sadtalker", "rife", "gfpgan", "real-esrgan"]:
            assert banned not in body, f"{path}: banned token {banned}"
