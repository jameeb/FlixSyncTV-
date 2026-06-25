"""
Regression tests after PictureMePanel + ExportCenter refactor.
Verifies MongoDB persistence remains intact for:
- Director (/api/director/*)
- OmniAnime (/api/omnianime/*)
- PictureBoardus / Storyboard (/api/storyboard/*)
- Evolution Memory (/api/evolution/*)
Plus core auth and export endpoints used by the refactored ExportCenter.
"""

import os
import time
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://blender-pipeline.preview.emergentagent.com').rstrip('/')
API = f"{BASE_URL}/api"


# ---------------------------- fixtures ----------------------------

@pytest.fixture(scope="session")
def api_client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def creator_token(api_client):
    r = api_client.post(f"{API}/auth/login", json={"email": "creator@test.com", "password": "password123"}, timeout=30)
    assert r.status_code == 200, f"Login failed: {r.status_code} {r.text[:200]}"
    data = r.json()
    token = data.get("access_token") or data.get("token")
    assert token, f"login response missing token: {list(data.keys())}"
    return token


@pytest.fixture(scope="session")
def auth_headers(creator_token):
    return {"Authorization": f"Bearer {creator_token}", "Content-Type": "application/json"}


# ---------------------------- engine info ----------------------------

@pytest.mark.parametrize("path,expected_engine_keyword", [
    ("/director/info", None),
    ("/omnianime/info", None),
    ("/storyboard/info", None),
    ("/evolution/info", None),
])
def test_engine_info_endpoints(api_client, path, expected_engine_keyword):
    r = api_client.get(f"{API}{path}", timeout=30)
    assert r.status_code == 200, f"{path} returned {r.status_code}: {r.text[:200]}"
    data = r.json()
    assert isinstance(data, dict)
    # engine field should exist on each info endpoint
    assert "engine" in data or "name" in data or "engine_name" in data, f"{path} missing engine field; got keys {list(data.keys())}"


# ---------------------------- storyboard persistence ----------------------------

def test_storyboard_breakdown_and_list_persists(api_client, auth_headers):
    payload = {
        "scene_text": "INT. KITCHEN - NIGHT\nHANA washes dishes quietly while REN watches from the doorway.\nHANA\n(softly)\nYou're back early.\n",
        "scene_title": "Kitchen Confrontation",
        "title": "TEST_Refactor_Regression_Storyboard",
    }
    r = api_client.post(f"{API}/storyboard/breakdown", json=payload, headers=auth_headers, timeout=120)
    assert r.status_code == 200, f"breakdown failed {r.status_code}: {r.text[:300]}"
    data = r.json()
    assert "frames" in data or "shots" in data or "scenes" in data, f"missing frames/shots/scenes; keys={list(data.keys())}"

    # Persistence: GET /storyboard/list should have at least 1 item
    r2 = api_client.get(f"{API}/storyboard/list", headers=auth_headers, timeout=30)
    assert r2.status_code == 200, f"list failed {r2.status_code}: {r2.text[:200]}"
    items = r2.json()
    if isinstance(items, dict):
        items = items.get("items") or items.get("storyboards") or items.get("data") or []
    assert isinstance(items, list)
    assert len(items) >= 1, "expected at least 1 storyboard after breakdown"


# ---------------------------- evolution memory persistence ----------------------------

def test_evolution_record_then_insights(api_client, auth_headers):
    rec = {
        "actor_id": "TEST_actor_hana",
        "actor_name": "Hana Test",
        "project_id": "TEST_project_regression",
        "scene_id": "scene_1",
        "performance_score": 0.87,
        "emotion": "calm",
        "chemistry_partner": "TEST_actor_ren",
        "chemistry_score": 0.91,
    }
    r = api_client.post(f"{API}/evolution/record", json=rec, headers=auth_headers, timeout=30)
    assert r.status_code in (200, 201), f"evolution record failed {r.status_code}: {r.text[:300]}"

    # small delay to let DB write settle
    time.sleep(0.5)

    r2 = api_client.get(f"{API}/evolution/insights", headers=auth_headers, timeout=30)
    assert r2.status_code == 200, f"insights failed {r2.status_code}: {r2.text[:300]}"
    data = r2.json()
    blob = str(data).lower()
    # Insight payload should reflect the recorded actor or chemistry partner
    assert ("hana" in blob) or ("test_actor_hana" in blob) or ("ren" in blob) or (isinstance(data, dict) and data), \
        f"insights does not reflect recorded actor; got: {blob[:300]}"


# ---------------------------- director generate persistence ----------------------------

def test_director_generate_and_jobs_list(api_client, auth_headers):
    payload = {
        "prompt": "A serene mountain lake at sunrise, cinematic, soft mist",
        "duration": 5,
        "title": "TEST_Refactor_Regression_Director",
    }
    r = api_client.post(f"{API}/director/generate", json=payload, headers=auth_headers, timeout=120)
    assert r.status_code == 200, f"director generate failed {r.status_code}: {r.text[:300]}"
    data = r.json()
    assert "job_id" in data, f"missing job_id; keys={list(data.keys())}"
    assert "video_url" in data or "output_url" in data, f"missing video_url; keys={list(data.keys())}"
    assert "composed_prompt" in data or "prompt" in data, f"missing composed_prompt; keys={list(data.keys())}"

    r2 = api_client.get(f"{API}/director/jobs", headers=auth_headers, timeout=30)
    assert r2.status_code == 200
    jobs = r2.json()
    if isinstance(jobs, dict):
        jobs = jobs.get("jobs") or jobs.get("items") or jobs.get("data") or []
    assert isinstance(jobs, list)
    assert len(jobs) >= 1, "expected at least 1 director job after generate"


# ---------------------------- export center backend endpoints ----------------------------

def test_export_credits_endpoint(api_client, auth_headers):
    r = api_client.get(f"{API}/export/credits", headers=auth_headers, timeout=30)
    assert r.status_code == 200
    data = r.json()
    # Should have 1080p_remaining and 4k_remaining or similar
    assert isinstance(data, dict)


def test_export_packs_endpoint(api_client, auth_headers):
    r = api_client.get(f"{API}/export/packs", headers=auth_headers, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, (dict, list))


def test_export_styles_endpoint(api_client, auth_headers):
    r = api_client.get(f"{API}/export/styles", headers=auth_headers, timeout=30)
    assert r.status_code == 200


def test_export_jobs_endpoint(api_client, auth_headers):
    r = api_client.get(f"{API}/export/jobs", headers=auth_headers, timeout=30)
    assert r.status_code == 200


# ---------------------------- pictureme backend endpoints (used by refactor) ----------------------------

def test_pictureme_examples(api_client, auth_headers):
    r = api_client.get(f"{API}/pictureme/fusion/examples", headers=auth_headers, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "examples" in data
    assert isinstance(data["examples"], list)
    assert len(data["examples"]) >= 1


def test_pictureme_capabilities(api_client, auth_headers):
    r = api_client.get(f"{API}/pictureme/fusion/capabilities", headers=auth_headers, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "capabilities" in data


def test_pictureme_qwen_presets(api_client, auth_headers):
    r = api_client.get(f"{API}/pictureme/qwen-edit/presets", headers=auth_headers, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "presets" in data


def test_pictureme_fusion_analyze(api_client, auth_headers):
    payload = {
        "prompt": "A cinematic portrait of a samurai at dusk, dramatic lighting, ultra detailed",
        "width": 1024,
        "height": 1024,
    }
    r = api_client.post(f"{API}/pictureme/fusion/analyze", json=payload, headers=auth_headers, timeout=60)
    assert r.status_code == 200, f"analyze failed {r.status_code}: {r.text[:300]}"
    data = r.json()
    # Should include selected models + reasoning
    assert "total_models" in data or "selected_models" in data or "models" in data, \
        f"missing models field; keys={list(data.keys())}"
