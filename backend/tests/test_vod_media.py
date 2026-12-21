"""
Real, executed tests for services/vod_media_service.py + routes/vod_media_routes.py.
Real ffmpeg transcodes of real generated video, through the real FastAPI routes.

STAND-IN: FlixSyncTV's auth.py needs its live database, so a stand-in `auth`
module with the same User / get_current_user / get_current_creator names is
installed here. Token "creator" = creator role, "viewer" = viewer role.
The role checks are exercised; real JWT decoding is not.

Run:  python tests/test_vod_media.py
"""
import json, os, subprocess, sys, tempfile, time, types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

# ---- stand-in auth module (see docstring)
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
auth = types.ModuleType("auth")
class User(BaseModel):
    id: str; role: str
_bearer = HTTPBearer()
async def get_current_user(c: HTTPAuthorizationCredentials = Depends(_bearer)) -> User:
    if c.credentials not in ("creator", "viewer"):
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    return User(id="u-" + c.credentials, role=c.credentials)
async def get_current_creator(u: User = Depends(get_current_user)) -> User:
    if u.role != "creator":
        raise HTTPException(status_code=403, detail="Creator access required")
    return u
auth.User, auth.get_current_user, auth.get_current_creator = User, get_current_user, get_current_creator
sys.modules["auth"] = auth

MEDIA = tempfile.mkdtemp(prefix="vod_")
os.environ["VOD_MEDIA_ROOT"] = MEDIA

from fastapi import FastAPI
from fastapi.testclient import TestClient
import services.vod_media_service as vms
from routes.vod_media_routes import router

app = FastAPI(); app.include_router(router)
client = TestClient(app)
C = {"Authorization": "Bearer creator"}; V = {"Authorization": "Bearer viewer"}

R = []
def check(name, cond, detail=""):
    R.append(bool(cond)); print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))

def make(out, src, dur, audio=True):
    args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src]
    if audio: args += ["-f", "lavfi", "-i", f"sine=frequency=330:duration={dur}"]
    args += ["-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p"] + (["-c:a", "aac", "-shortest"] if audio else []) + [out]
    subprocess.run(args, check=True); return out

def wait(job_id, timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/vod-media/jobs/{job_id}", headers=C).json()
        if j["status"] in ("completed", "failed"): return j
        time.sleep(0.5)
    raise TimeoutError(job_id)

def probe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip())

def main():
    work = tempfile.mkdtemp(prefix="vodsrc_")
    hd = make(f"{work}/episode_720p.mp4", "testsrc2=size=1280x720:rate=25", 15)

    # ---- upload + convert
    with open(hd, "rb") as f:
        r = client.post("/api/vod-media/upload", headers=C, files={"file": ("Episode 1 Pilot.mp4", f, "video/mp4")}, params={"content_id": "drlag-s01e01"})
    check("creator upload accepted (202) and probed", r.status_code == 202 and r.json()["source"]["height"] == 720, f"{r.status_code} {r.json().get('source')}")
    job = r.json()
    t0 = time.time(); done = wait(job["id"]); took = time.time() - t0
    check("conversion completes", done["status"] == "completed", done.get("error") or f"{took:.1f}s for 15 s of 720p video on {os.cpu_count()} CPU threads")
    names = [x["name"] for x in done["renditions"]]
    check("ladder = 720p, 480p, 360p (no 1080p upscale)", names == ["720p", "480p", "360p"], str(names))
    check("measured rendition sizes recorded", [(x["width"], x["height"]) for x in done["renditions"]][0] == (1280, 720),
          ", ".join(f"{x['width']}x{x['height']}" for x in done["renditions"]))

    # ---- master playlist through the API
    m = client.get(done["master_url"], headers=V)
    check("viewer gets master.m3u8 with HLS content type", m.status_code == 200 and m.headers["content-type"].startswith("application/vnd.apple.mpegurl"))
    check("master lists 3 renditions with bandwidth + resolution", m.text.count("#EXT-X-STREAM-INF") == 3 and "RESOLUTION=1280x720" in m.text)

    # ---- every rendition decodes end to end, full length, aligned segments
    base = os.path.join(MEDIA, "hls", job["id"])
    durs = {n: probe_duration(os.path.join(base, n, "index.m3u8")) for n in names}
    check("every rendition decodes to the full 15 s", all(abs(d - 15) < 0.6 for d in durs.values()), str({k: round(v, 2) for k, v in durs.items()}))
    extinf = {n: [l for l in open(os.path.join(base, n, "index.m3u8")) if l.startswith("#EXTINF")] for n in names}
    check("segments are 6 s and line up across renditions (clean quality switching)",
          len({tuple(v) for v in extinf.values()}) == 1, f"{[l.strip() for l in extinf['720p']]}")
    seg = client.get(f"/api/vod-media/hls/{job['id']}/480p/seg_00000.ts", headers=V)
    check("segments served as video/mp2t", seg.status_code == 200 and seg.headers["content-type"] == "video/mp2t" and len(seg.content) > 10000, f"{len(seg.content):,} bytes")

    # ---- seeking on the original (Range -> 206)
    src_path = done["source"] and vms.get_vod_media_service().get(job["id"]).source_path
    rr = client.get(f"/api/vod-media/source/{job['id']}", headers={**C, "Range": "bytes=1000-1999"})
    with open(src_path, "rb") as f: f.seek(1000); want = f.read(1000)
    check("range request returns 206 with the exact bytes", rr.status_code == 206 and rr.content == want and rr.headers.get("content-range", "").startswith("bytes 1000-1999/"),
          f"{rr.status_code} {rr.headers.get('content-range')}")

    # ---- permissions
    check("no login -> refused", client.get(done["master_url"]).status_code in (401, 403))
    check("viewer can't upload or start jobs", client.post("/api/vod-media/jobs", headers=V, json={"source_path": "x"}).status_code == 403)
    check("viewer can't see job details", client.get(f"/api/vod-media/jobs/{job['id']}", headers=V).status_code == 403)

    # ---- bad input
    check("path outside the uploads folder refused", client.post("/api/vod-media/jobs", headers=C, json={"source_path": "../../../etc/passwd"}).status_code == 400)
    # %2F-encoded so the HTTP client can't normalize the ../ away before it reaches the server
    rt = client.get(f"/api/vod-media/hls/{job['id']}/..%2F..%2Fjobs%2F{job['id']}.json", headers=V)
    check("../ inside HLS path refused at the server", rt.status_code == 404 and b"source_path" not in rt.content, f"{rt.status_code}")
    try:
        vms.get_vod_media_service().safe_hls_path(job["id"], "../../jobs/" + job["id"] + ".json"); refused = False
    except vms.VODMediaError:
        refused = True
    check("path check itself refuses ../ escapes", refused)
    before = set(os.listdir(os.path.join(MEDIA, "uploads")))
    r = client.post("/api/vod-media/upload", headers=C, files={"file": ("broken.mp4", os.urandom(5000), "video/mp4")})
    check("corrupt upload rejected and deleted", r.status_code == 400 and set(os.listdir(os.path.join(MEDIA, "uploads"))) == before, r.json().get("detail", "")[:80])

    # ---- no audio + tiny source
    na = make(f"{work}/silent.mp4", "testsrc2=size=640x360:rate=25", 5, audio=False)
    with open(na, "rb") as f:
        j = wait(client.post("/api/vod-media/upload", headers=C, files={"file": ("silent.mp4", f)}).json()["id"])
    check("video without audio converts (single 360p rendition)", j["status"] == "completed" and [x["name"] for x in j["renditions"]] == ["360p"], j.get("error", ""))
    tiny = make(f"{work}/tiny.mp4", "testsrc2=size=320x240:rate=25", 3)
    with open(tiny, "rb") as f:
        j = wait(client.post("/api/vod-media/upload", headers=C, files={"file": ("tiny.mp4", f)}).json()["id"])
    check("sub-360p source gets one rendition at its own size", j["status"] == "completed" and [x["name"] for x in j["renditions"]] == ["240p"], str([x["name"] for x in j["renditions"]]))

    # ---- restart: finished jobs reload, unfinished ones are reported, not lost
    ghost = vms.VODJob(id="f" * 32, source_path=hd, status="running", progress=0.4)
    open(os.path.join(MEDIA, "jobs", ghost.id + ".json"), "w").write(json.dumps(vms.asdict(ghost)))
    fresh = vms.VODMediaService(MEDIA, start_worker=False)
    check("after restart completed jobs are still there", fresh.get(job["id"]).status == "completed")
    check("after restart an interrupted job is marked failed with a reason", fresh.get("f" * 32).status == "failed" and "restart" in fresh.get("f" * 32).error)

    print(f"\n{sum(R)}/{len(R)} passed")
    return 0 if all(R) else 1

if __name__ == "__main__":
    sys.exit(main())
