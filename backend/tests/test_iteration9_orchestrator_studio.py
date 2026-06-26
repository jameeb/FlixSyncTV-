"""
Iteration 9 regression — Auto-Pilot Orchestrator + Studio Project persistence.

Targets:
  /api/orchestrator/info, /api/orchestrator/auto-pilot, /api/orchestrator/runs, /api/orchestrator/runs/{id}
  /api/studio/info, /api/studio/projects (CRUD)
Plus light regression on previously-working engine info routes.
"""
import os
import time
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://blender-pipeline.preview.emergentagent.com").rstrip("/")


# ───── Orchestrator (Auto-Pilot)
class TestOrchestratorInfo:
    def test_info_engine_and_stage_count(self):
        r = requests.get(f"{BASE_URL}/api/orchestrator/info", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["engine"] == "Auto-Pilot Orchestrator"
        assert d["stage_count"] == 10
        assert isinstance(d["stages"], list) and len(d["stages"]) == 10


class TestAutoPilotRun:
    payload = {
        "title": "Neon Rain",
        "script": "Detective Kane walks through a neon-lit alley while rain pours. Shadows move. A stranger emerges and they fight.",
        "target_runtime_seconds": 12,
    }

    def test_auto_pilot_success(self):
        r = requests.post(f"{BASE_URL}/api/orchestrator/auto-pilot", json=self.payload, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["stage_count"] == 10
        assert len(d["stages"]) == 10
        assert d["run_id"] and isinstance(d["run_id"], str)
        assert d["final_video_url"], f"missing final_video_url, got {d}"
        assert d["final_video_url"].startswith("/api/director/output/")
        assert d["final_video_url"].endswith(".mp4")
        # Each stage has required keys
        for i, s in enumerate(d["stages"], start=1):
            assert s["index"] == i
            assert s["name"] and s["engine"] and s["status"] and "summary" in s
            assert isinstance(s.get("data"), dict)
        # Final video resolves to a playable file
        vr = requests.get(f"{BASE_URL}{d['final_video_url']}", timeout=30, stream=True)
        assert vr.status_code == 200
        ct = vr.headers.get("content-type", "")
        assert "mp4" in ct or "video" in ct, f"unexpected content-type: {ct}"
        # Stash for later
        TestAutoPilotRun.last_run_id = d["run_id"]

    def test_auto_pilot_empty_script_returns_422(self):
        r = requests.post(
            f"{BASE_URL}/api/orchestrator/auto-pilot",
            json={"title": "x", "script": "", "target_runtime_seconds": 10},
            timeout=30,
        )
        assert r.status_code == 422, r.text

    def test_runs_persisted_and_retrievable(self):
        # list
        lr = requests.get(f"{BASE_URL}/api/orchestrator/runs", timeout=30)
        assert lr.status_code == 200
        ld = lr.json()
        assert "runs" in ld and isinstance(ld["runs"], list)
        assert ld["count"] >= 1
        run_id = getattr(TestAutoPilotRun, "last_run_id", None) or ld["runs"][0]["run_id"]
        # single
        sr = requests.get(f"{BASE_URL}/api/orchestrator/runs/{run_id}", timeout=30)
        assert sr.status_code == 200
        sd = sr.json()
        assert sd["run_id"] == run_id
        assert sd["stage_count"] == 10


# ───── Studio Projects (persistence)
class TestStudioProjectsInfo:
    def test_info(self):
        r = requests.get(f"{BASE_URL}/api/studio/info", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["engine"] == "Studio Projects"


class TestStudioProjectsCRUD:
    owner = f"TEST_owner_{int(time.time())}@test.com"

    def _payload(self, name="TEST_Project"):
        return {
            "owner_id": self.owner,
            "project_name": name,
            "scene_title": "Opening",
            "scene_text": "Rainy night, neon alley.",
            "cast": [{"role": "Kane", "actor": {"id": "ACTOR001", "name": "Kane"}}],
            "shots": [{"id": "s1", "shot_label": "S1 · Establishing"}],
            "audio": {"music": True, "sfx": False},
            "active_fx": ["bokeh", "rain"],
            "packshot_zones": ["lower-third"],
        }

    def test_create_read_update_delete(self):
        # CREATE
        cr = requests.post(f"{BASE_URL}/api/studio/projects", json=self._payload(), timeout=30)
        assert cr.status_code == 200, cr.text
        c = cr.json()
        assert c["project_id"] and c["created_at"] and c["updated_at"]
        assert c["created_at"] == c["updated_at"]
        pid = c["project_id"]

        # LIST
        lr = requests.get(f"{BASE_URL}/api/studio/projects", params={"owner_id": self.owner}, timeout=30)
        assert lr.status_code == 200
        ld = lr.json()
        assert ld["count"] >= 1
        assert any(p["project_id"] == pid for p in ld["projects"])

        # GET one
        gr = requests.get(f"{BASE_URL}/api/studio/projects/{pid}", timeout=30)
        assert gr.status_code == 200
        assert gr.json()["project_name"] == "TEST_Project"

        # UPDATE
        time.sleep(1.1)  # ensure updated_at differs
        upd = self._payload(name="TEST_Project_v2")
        ur = requests.put(f"{BASE_URL}/api/studio/projects/{pid}", json=upd, timeout=30)
        assert ur.status_code == 200, ur.text
        u = ur.json()
        assert u["project_name"] == "TEST_Project_v2"
        assert u["updated_at"] != c["updated_at"]

        # Verify persistence
        gr2 = requests.get(f"{BASE_URL}/api/studio/projects/{pid}", timeout=30)
        assert gr2.json()["project_name"] == "TEST_Project_v2"

        # Newest-first list ordering
        lr2 = requests.get(f"{BASE_URL}/api/studio/projects", params={"owner_id": self.owner}, timeout=30).json()
        if lr2["count"] >= 2:
            ts = [p["updated_at"] for p in lr2["projects"]]
            assert ts == sorted(ts, reverse=True)

        # DELETE
        dr = requests.delete(f"{BASE_URL}/api/studio/projects/{pid}", timeout=30)
        assert dr.status_code == 200
        assert dr.json().get("deleted") is True

        # GET after delete → 404
        g404 = requests.get(f"{BASE_URL}/api/studio/projects/{pid}", timeout=30)
        assert g404.status_code == 404


# ───── Regression: previously working engine info routes
class TestRegressionInfoRoutes:
    def test_engines_info(self):
        endpoints = [
            "/api/director/info",
            "/api/omnianime/info",
            "/api/storyboard/info",
            "/api/evolution/info",
            "/api/cast/actors",
            "/api/creator-plans/info",
        ]
        for ep in endpoints:
            r = requests.get(f"{BASE_URL}{ep}", timeout=30)
            assert r.status_code == 200, f"{ep} → {r.status_code} {r.text[:200]}"
        # creator-plans service text
        cp = requests.get(f"{BASE_URL}/api/creator-plans/info", timeout=30).json()
        assert cp.get("service") == "Creator One Cinema Studios Subscriptions", cp
