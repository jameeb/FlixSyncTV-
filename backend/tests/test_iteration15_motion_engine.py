"""
Iteration 15 backend regression + feature tests:

- Motion Engine node contract (Open-Sora shim + legacy /render + /status/{owner}/{slug} + /health).
- Nextcloud vault attach/browse endpoints (using bogus credentials — expect unreachable).
- GPU Rotation kaggle kernels list.
- Director nodes attach/detach for motion_engine node.

We DO NOT hit POST /api/motion_engine/generate or /kaggle/kernel/push because
they queue a REAL kaggle kernel (consumes T4/P100 quota).
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://blender-pipeline.preview.emergentagent.com").rstrip("/")


@pytest.fixture(scope="module")
def api():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# --------------------------------------------------------------------------- #
# Motion Engine
# --------------------------------------------------------------------------- #
class TestMotionEngineHealth:
    def test_health_ok(self, api):
        r = api.get(f"{BASE_URL}/api/motion_engine/health", timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["status"] == "ok"
        assert data["backend"] == "kaggle+wan2.2"


class TestMotionEngineStatus:
    def test_status_by_numeric_kernel_id_unknown_returns_404(self, api):
        r = api.get(f"{BASE_URL}/api/motion_engine/status/999999999", timeout=30)
        assert r.status_code == 404, r.text
        data = r.json()
        assert "detail" in data
        assert "unknown" in data["detail"].lower() or "999999999" in data["detail"]

    def test_status_by_owner_slug_unknown_returns_404(self, api):
        r = api.get(f"{BASE_URL}/api/motion_engine/status/no-such-owner/no-such-slug", timeout=30)
        assert r.status_code == 404, r.text
        data = r.json()
        assert "detail" in data

    def test_status_route_priority_numeric_id_takes_int_route(self, api):
        # Ensure /status/{int} route matches for pure integers, not the 2-segment route
        r = api.get(f"{BASE_URL}/api/motion_engine/status/12345", timeout=30)
        # Must be 404 from the int-route handler (message references kernel_id)
        assert r.status_code == 404
        detail = r.json().get("detail", "")
        assert "kernel_id" in detail or "12345" in detail


class TestMotionEngineRenderSchema:
    """Validate /render pydantic schema without actually pushing a kernel.
    We send an invalid body and expect a 422 to prove the RenderBody schema is
    active. The success path (which would queue a REAL Kaggle kernel) is not
    exercised here — see /generate skip test.
    """
    def test_render_rejects_missing_prompt(self, api):
        r = api.post(f"{BASE_URL}/api/motion_engine/render", json={}, timeout=30)
        assert r.status_code == 422

    def test_render_rejects_bad_duration(self, api):
        r = api.post(f"{BASE_URL}/api/motion_engine/render",
                     json={"prompt": "hi", "duration_seconds": 999}, timeout=30)
        assert r.status_code == 422

    def test_generate_rejects_missing_prompt(self, api):
        r = api.post(f"{BASE_URL}/api/motion_engine/generate", json={}, timeout=30)
        assert r.status_code == 422

    def test_generate_rejects_bad_num_seconds(self, api):
        r = api.post(f"{BASE_URL}/api/motion_engine/generate",
                     json={"prompt": "hi", "num_seconds": 9999}, timeout=30)
        assert r.status_code == 422


# --------------------------------------------------------------------------- #
# Storage / Nextcloud Vault
# --------------------------------------------------------------------------- #
class TestStorageVault:
    def test_get_config_returns_shape(self, api):
        r = api.get(f"{BASE_URL}/api/storage/config", timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert "configured" in data
        assert "url" in data
        assert "username" in data

    def test_browse_when_not_configured_or_returns_entries(self, api):
        r = api.get(f"{BASE_URL}/api/storage/browse", timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert "configured" in data
        assert "entries" in data
        assert isinstance(data["entries"], list)

    def test_put_config_rejects_bad_url(self, api):
        r = api.put(f"{BASE_URL}/api/storage/config",
                    json={"url": "not-a-url", "username": "x", "app_password": "y"}, timeout=30)
        assert r.status_code == 422

    def test_put_config_rejects_missing_username_when_url_provided(self, api):
        r = api.put(f"{BASE_URL}/api/storage/config",
                    json={"url": "https://example.com", "username": "", "app_password": "y"}, timeout=30)
        assert r.status_code == 422

    def test_put_config_bogus_credentials_saves_but_not_connected(self, api):
        """Saves with unreachable server — should return configured=true, connected=false."""
        r = api.put(f"{BASE_URL}/api/storage/config",
                    json={"url": "https://invalid.example.com",
                          "username": "x", "app_password": "y"}, timeout=60)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["configured"] is True
        assert data["connected"] is False
        assert "message" in data
        msg = (data["message"] or "").lower()
        # Look for indication of network failure
        assert any(kw in msg for kw in ("http", "unreachable", "name", "resolve", "connection", "timeout", "error", "fail")), f"unexpected msg: {msg}"

    def test_put_config_empty_disconnects(self, api):
        r = api.put(f"{BASE_URL}/api/storage/config",
                    json={"url": "", "username": "", "app_password": ""}, timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert data["configured"] is False
        assert data["connected"] is False
        # verify persistence
        r2 = api.get(f"{BASE_URL}/api/storage/config", timeout=30)
        assert r2.json()["configured"] is False


# --------------------------------------------------------------------------- #
# GPU Rotation — Kaggle kernels list
# --------------------------------------------------------------------------- #
class TestGpuRotationKernels:
    def test_list_kernels_shape(self, api):
        r = api.get(f"{BASE_URL}/api/gpu/rotation/kaggle/kernels", timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert "kernels" in data
        assert isinstance(data["kernels"], list)
        # If any exist, they should be sorted DESC by pushed_at
        pushed = [k.get("pushed_at") for k in data["kernels"] if k.get("pushed_at")]
        assert pushed == sorted(pushed, reverse=True)


# --------------------------------------------------------------------------- #
# Director nodes — Motion Engine attach/detach
# --------------------------------------------------------------------------- #
class TestDirectorNodes:
    def test_list_nodes(self, api):
        r = api.get(f"{BASE_URL}/api/director/nodes", timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert "nodes" in data
        nodes = data["nodes"]
        # Expect at least 15 nodes
        assert len(nodes) >= 15, f"only {len(nodes)} nodes found"
        assert "motion_engine" in nodes

    def test_attach_and_detach_motion_engine(self, api):
        # Attach: set endpoint to the live shim
        endpoint = f"{BASE_URL}/api/motion_engine"
        r = api.put(f"{BASE_URL}/api/director/nodes/motion_engine",
                    json={"endpoint": endpoint}, timeout=60)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("attached") is True, data
        # Reachability should be true because /health is up
        assert data.get("reachable") is True, data

        # Verify persistence via GET
        r2 = api.get(f"{BASE_URL}/api/director/nodes", timeout=30)
        me = r2.json()["nodes"]["motion_engine"]
        assert me.get("attached") is True
        assert me.get("endpoint") == endpoint

        # Detach
        r3 = api.put(f"{BASE_URL}/api/director/nodes/motion_engine",
                     json={"endpoint": ""}, timeout=30)
        assert r3.status_code == 200
        # verify detached
        r4 = api.get(f"{BASE_URL}/api/director/nodes", timeout=30)
        me2 = r4.json()["nodes"]["motion_engine"]
        assert me2.get("attached") is False
