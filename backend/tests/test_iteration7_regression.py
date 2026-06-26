"""Iteration 7 regression: Creator One Cinema Studios rename + engine /info endpoints."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://blender-pipeline.preview.emergentagent.com").rstrip("/")


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


# --- Creator subscriptions info: service rename ---
def test_creator_subscriptions_info_renamed(s):
    # NOTE: Router prefix is /api/creator-plans (review_request mentioned /api/creator-subscriptions but actual route is /api/creator-plans)
    r = s.get(f"{BASE_URL}/api/creator-plans/info", timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "service" in data
    assert data["service"] == "Creator One Cinema Studios Subscriptions", (
        f"service field is '{data['service']}', expected 'Creator One Cinema Studios Subscriptions'"
    )
    # No leftover "CreatorHub" leak anywhere in response
    body_text = r.text
    assert "CreatorHub" not in body_text, "Response still contains 'CreatorHub'"


# --- Engine /info endpoints regression ---
@pytest.mark.parametrize("path,engine_key", [
    ("/api/director/info", "engine"),
    ("/api/omnianime/info", "engine"),
    ("/api/storyboard/info", "engine"),
    ("/api/evolution/info", "engine"),
])
def test_engine_info_endpoints(s, path, engine_key):
    r = s.get(f"{BASE_URL}{path}", timeout=30)
    assert r.status_code == 200, f"{path} returned {r.status_code}: {r.text}"
    data = r.json()
    # engine field must exist (per prior iteration verification)
    assert engine_key in data, f"{path} missing '{engine_key}' field. Got: {list(data.keys())}"


# --- Auth login still works (creator credentials) ---
def test_creator_login(s):
    r = s.post(f"{BASE_URL}/api/auth/login", json={
        "email": "creator@test.com",
        "password": "password123"
    }, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "access_token" in data
    assert data.get("token_type") == "bearer"
    assert data.get("user", {}).get("role") == "creator"
