"""OmniAnime backend tests (v4.0 nomenclature + scene planner + render)."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL"):
                BASE_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")


@pytest.fixture(scope="module")
def session():
    return requests.Session()


# Sample 4-scene script: calm → dialogue → action → climax
HANA_REN_SCRIPT = (
    "Scene 1: The bamboo dojo lay peaceful at dawn. A gentle breeze drifted through the quiet meadow.\n"
    "Scene 2: \"We have trained long enough,\" Hana said. Ren replied with a soft nod.\n"
    "Scene 3: Hana lunged forward to punch and Ren dashed, kicked, then charged in a fierce fight.\n"
    "Scene 4: Ren unleashed his ultimate transform, his roar shaking the dojo in a legendary final clash!\n"
)


# --- /api/omnianime/info -------------------------------------------------
class TestOmniAnimeInfo:
    def test_info_ok(self, session):
        r = session.get(f"{BASE_URL}/api/omnianime/info", timeout=15)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["engine"] == "OmniAnime"
        assert isinstance(d["layers"], list)
        assert len(d["layers"]) == 11, f"expected 11 layers, got {len(d['layers'])}"
        assert isinstance(d["render_layers"], list)
        assert len(d["render_layers"]) == 9, f"expected 9 render layers, got {len(d['render_layers'])}"
        assert isinstance(d["scene_modes"], dict)
        for mode in ("calm", "dialogue", "action", "climax", "live_action"):
            assert mode in d["scene_modes"], f"missing scene mode: {mode}"
        assert len(d["scene_modes"]) == 5
        assert d["auto_director"]["name"] == "AutoDirector AI"

    def test_no_third_party_names(self, session):
        r = session.get(f"{BASE_URL}/api/omnianime/info", timeout=15)
        body = r.text.lower()
        forbidden = [
            "seedance", "bytedance", "ltx", "wan",
            "musetalk", "wav2lip", "sadtalker",
            "rife", "gfpgan", "real-esrgan", "codeformer",
            "blendergpt", "vllm", "deepspeed", "megatron",
        ]
        leaked = [t for t in forbidden if t in body]
        assert not leaked, f"forbidden tokens leaked in /info: {leaked}"


# --- /api/omnianime/plan -------------------------------------------------
class TestOmniAnimePlan:
    def test_plan_hana_ren_classification_and_intensity(self, session):
        r = session.post(
            f"{BASE_URL}/api/omnianime/plan",
            json={"script": HANA_REN_SCRIPT, "title": "TEST_HanaRen"},
            timeout=20,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["scene_count"] == 4, f"expected 4 scenes, got {d['scene_count']}: {d}"

        scenes = d["scenes"]
        types = [s["type"] for s in scenes]
        assert types == ["calm", "dialogue", "action", "climax"], (
            f"scene types mismatch: {types}"
        )

        # Ascending intensities
        intensities = [s["intensity"] for s in scenes]
        for a, b in zip(intensities, intensities[1:]):
            assert a < b, f"intensity not ascending: {intensities}"

        # Climax scene must have stylization + fx in active_render_layers
        climax = scenes[3]
        assert "stylization" in climax["active_render_layers"], climax
        assert "fx" in climax["active_render_layers"], climax
        assert climax["fx_enabled"] is True
        assert climax["stylization_override"] is True

    def test_plan_empty_script_rejected(self, session):
        r = session.post(
            f"{BASE_URL}/api/omnianime/plan",
            json={"script": "", "title": "TEST_empty"},
            timeout=10,
        )
        # Pydantic min_length=1 → 422
        assert r.status_code == 422, r.text


# --- /api/omnianime/render -----------------------------------------------
class TestOmniAnimeRender:
    def test_render_empty_scenes_ok(self, session):
        r = session.post(
            f"{BASE_URL}/api/omnianime/render",
            json={"title": "TEST_empty_render", "scenes": [], "duration_seconds": 4},
            timeout=60,
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "completed"
        assert d["video_url"].startswith("/api/omnianime/output/")
        # Fetch the file
        v = session.get(f"{BASE_URL}{d['video_url']}", timeout=30)
        assert v.status_code == 200
        assert v.headers.get("content-type", "").startswith("video")


# --- /api/omnianime/output security --------------------------------------
class TestOmniAnimeOutputSecurity:
    def test_path_traversal_rejected(self, session):
        r = session.get(f"{BASE_URL}/api/omnianime/output/..%2Fetc%2Fpasswd", timeout=10)
        assert r.status_code in (400, 404)

    def test_non_mp4_rejected(self, session):
        r = session.get(f"{BASE_URL}/api/omnianime/output/foo.txt", timeout=10)
        assert r.status_code == 400


# --- Cross-check no regression on CineVerse ------------------------------
class TestCineVerseRegression:
    def test_theaters_list(self, session):
        r = session.get(f"{BASE_URL}/api/cineverse/theaters", timeout=15)
        assert r.status_code == 200, r.text

    def test_titan_arena(self, session):
        r = session.get(f"{BASE_URL}/api/cineverse/theaters/titan-arena", timeout=15)
        assert r.status_code == 200, r.text
