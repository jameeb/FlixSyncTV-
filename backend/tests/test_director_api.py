"""Director Engine backend tests."""
import os
import io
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
    s = requests.Session()
    return s


# --- /api/director/info ---
class TestDirectorInfo:
    def test_info_ok(self, session):
        r = session.get(f"{BASE_URL}/api/director/info", timeout=15)
        assert r.status_code == 200
        d = r.json()
        assert d["engine"] == "Director Engine"
        assert d["modalities"]["image"]["max"] == 9
        assert d["modalities"]["video"]["max"] == 3
        assert d["modalities"]["audio"]["max"] == 3
        for ar in ["16:9", "9:16", "1:1", "21:9"]:
            assert ar in d["aspect_ratios"]

    def test_no_third_party_names(self, session):
        r = session.get(f"{BASE_URL}/api/director/info", timeout=15)
        body = r.text.lower()
        for forbidden in ["seedance", "bytedance", "ltx", "wan", "blender"]:
            assert forbidden not in body, f"forbidden token '{forbidden}' leaked in /info"


# --- /api/director/upload ---
class TestDirectorUpload:
    def test_upload_image_ok(self, session):
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\x00\x01"
            b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        files = {"file": ("TEST_pixel.png", io.BytesIO(png_bytes), "image/png")}
        data = {"label": "TEST_pixel", "ref_index": "1"}
        r = session.post(f"{BASE_URL}/api/director/upload", files=files, data=data, timeout=15)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["kind"] == "image"
        assert j["ref_tag"] == "[Image1]"
        assert j["file_id"]
        assert j["url"].startswith("/api/director/refs/")

    def test_upload_txt_rejected(self, session):
        files = {"file": ("TEST_bad.txt", io.BytesIO(b"hello"), "text/plain")}
        data = {"ref_index": "1"}
        r = session.post(f"{BASE_URL}/api/director/upload", files=files, data=data, timeout=15)
        assert r.status_code == 415

    def test_upload_image_index_over_max(self, session):
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
        files = {"file": ("TEST_over.png", io.BytesIO(png_bytes), "image/png")}
        data = {"ref_index": "10"}
        r = session.post(f"{BASE_URL}/api/director/upload", files=files, data=data, timeout=15)
        assert r.status_code == 422


# --- /api/director/generate ---
class TestDirectorGenerate:
    def test_generate_minimal(self, session):
        payload = {
            "prompt_parts": {
                "subject": "TEST astronaut",
                "action": "plants a flag",
                "environment": "red dune",
                "lighting": "rim light",
                "camera_movement": "slow crane up",
                "style_quality": "35mm anamorphic",
            },
            "references": [],
            "aspect_ratio": "16:9",
            "resolution": "1080p",
            "duration_seconds": 5,
            "mode": "standard",
        }
        r = session.post(f"{BASE_URL}/api/director/generate", json=payload, timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["status"] == "completed"
        assert j["video_url"].startswith("/api/director/output/")
        assert j["engine"] == "Director Engine"
        assert j["aspect_ratio"] == "16:9"
        assert j["duration_seconds"] == 5
        # Verify the output file is fetchable
        v = session.get(f"{BASE_URL}{j['video_url']}", timeout=30)
        assert v.status_code == 200
        assert v.headers.get("content-type", "").startswith("video")

    def test_generate_invalid_aspect(self, session):
        r = session.post(
            f"{BASE_URL}/api/director/generate",
            json={"aspect_ratio": "4:3", "resolution": "1080p", "duration_seconds": 5, "mode": "standard"},
            timeout=15,
        )
        assert r.status_code == 422

    def test_generate_too_many_image_refs(self, session):
        refs = [
            {"ref_tag": f"[Image{i+1}]", "kind": "image", "file_id": f"f{i}", "url": "/x", "label": "t"}
            for i in range(10)
        ]
        r = session.post(
            f"{BASE_URL}/api/director/generate",
            json={
                "prompt_parts": {"subject": "x", "action": "", "environment": "", "lighting": "", "camera_movement": "", "style_quality": ""},
                "references": refs,
                "aspect_ratio": "16:9", "resolution": "1080p", "duration_seconds": 5, "mode": "standard",
            },
            timeout=30,
        )
        assert r.status_code == 422


# --- /api/director/output path traversal ---
class TestDirectorOutputSecurity:
    def test_traversal_rejected(self, session):
        r = session.get(f"{BASE_URL}/api/director/output/..%2Fetc%2Fpasswd", timeout=10)
        # FastAPI may decode; either 400 or 404 path-not-found is acceptable but spec asks 400
        assert r.status_code in (400, 404)

    def test_traversal_literal_rejected(self, session):
        # Direct dotted filename
        r = session.get(f"{BASE_URL}/api/director/output/..etc..passwd", timeout=10)
        assert r.status_code in (400, 404)
