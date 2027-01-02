"""Bloodshot through the whole OmniRender path: a creator's job over HTTP, two render machines splitting the frames,
the finished movie downloaded, and jobs that try to run anything other than an installed film refused.
Also VISTA's Bloodshot tools. Needs BLOODSHOT_BIN (and BLOODSHOT_FFMPEG_DIR for the timeline); skipped without it.
Run: python tests/test_bloodshot_omnirender.py"""
import asyncio, os, subprocess, sys, tempfile, time, types, uuid
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import cv2, httpx, numpy as np
from omnirender import engines as E
from studio3d import bloodshot as BS

if len(sys.argv) > 1 and sys.argv[1] == "worker":
    from omnirender.worker import Worker
    w = Worker(sys.argv[2], sys.argv[3], host=sys.argv[4]); idle = 0
    while idle < 40:
        idle = 0 if w.once() else idle + 1; idle and time.sleep(.2)
    raise SystemExit

res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" — {str(d)[:400]}"), flush=True)


async def main():
    os.environ.setdefault("JWT_SECRET_KEY", uuid.uuid4().hex); os.environ.setdefault("JWT_SECRET", os.environ["JWT_SECRET_KEY"])
    root = tempfile.mkdtemp(prefix="bs_omni_", dir=os.environ.get("TMPDIR")); os.environ["OMNIRENDER_STORE"] = root
    from mongomock_motor import AsyncMongoMockClient
    db = AsyncMongoMockClient()["t"]; sys.modules["db"] = types.SimpleNamespace(db=db)
    from fastapi import FastAPI
    from jose import jwt
    import uvicorn
    from ecosystem import common
    from omnirender import manager as M, policy as P, store as S
    from routes import omnirender_routes as R
    M.MIN_FREE = 50 << 20
    R.manager = lambda: M.Manager(db, S.LocalStore(), E.ENGINES, lease=30.0)
    P.VERIFIED[(640, 360)] = (30,)
    app = FastAPI(); app.include_router(R.router); await R.manager().ensure_indexes()
    sv = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error")); task = asyncio.create_task(sv.serve())
    while not sv.started: await asyncio.sleep(.05)
    url = "http://127.0.0.1:%d" % sv.servers[0].sockets[0].getsockname()[1]
    ids = {n: {"id": uuid.uuid4().hex, "email": n + "@example.com", "role": r} for n, r in dict(ana="creator", boss="admin").items()}
    await db.users.insert_many([dict(v) for v in ids.values()])
    c = httpx.AsyncClient(base_url=url + "/api/omnirender", timeout=120)
    async def call(who, method, path, **kw):
        h = {"Authorization": "Bearer " + jwt.encode({"sub": ids[who]["id"]}, common.secret_key(), algorithm=common.ALGORITHM)}
        return await c.request(method, path, headers=h, **kw)
    def spec(**sc):
        return dict(title="bs", engine="bloodshot", preset="draft", width=640, height=360, fps=30, chunk=12, scenes=[dict(dict(id="film", frames=36, film="copper_relay"), **sc)])

    bad = dict(program=dict(film="/bin/sh"), unknown_film=dict(film="my_film"), no_film=dict(film=None), shell_in_param=dict(params={"CUT": "1;rm -rf /"}),
               param_list=dict(params=["x"]), bool_param=dict(params={"x": True}))
    rs = {k: (await call("ana", "POST", "/lite/jobs", json=spec(**v))).status_code for k, v in bad.items()}
    check("jobs that name a program, an unknown film or unsafe settings are refused", all(v == 422 for v in rs.values()), rs)
    check("nothing refused reached the queue", await db.omnirender_jobs.count_documents({}) == 0)

    w1, w2 = [(await call("boss", "POST", "/admin/workers", json={"mode": "lite", "name": n})).json() for n in ("a", "b")]
    r = await call("ana", "POST", "/lite/jobs", json=spec()); check("a creator submits a Bloodshot film job", r.status_code == 200, r.text); j = r.json()
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "worker", url, w["key"], h], stdout=open(os.path.join(root, "w.log"), "a"), stderr=subprocess.STDOUT)
          for w, h in ((w1, "h1"), (w2, "h2"))]
    t0 = time.time(); s = {}
    while time.time() - t0 < 600:
        s = (await call("ana", "GET", f"/lite/jobs/{j['id']}")).json()
        if s["state"] in ("done", "failed", "cancelled"): break
        await asyncio.sleep(.5)
    check("the job finishes (%.0f s)" % (time.time() - t0), s.get("state") == "done", s)
    who = {t["worker"] for t in await db.omnirender_tasks.find({"job": j["id"], "kind": "frames"}).to_list(99)}
    check("both render machines drew part of the film", len(who) == 2, who)
    out = os.path.join(root, "o.mp4"); open(out, "wb").write((await call("ana", "GET", f"/lite/jobs/{j['id']}/output")).content)
    cap = cv2.VideoCapture(out); fr = []
    while True:
        ok, f = cap.read()
        if not ok: break
        fr.append(f)
    check("the movie has all 36 frames", len(fr) == 36, len(fr))
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
        ref, _ = BS.stills("copper_relay", [0, 35], d, size=(640, 360), fps=30)
        a, b = cv2.imread(ref[0]).astype(int), cv2.imread(ref[35]).astype(int)
    check("first and last frames match Bloodshot's own render (after encoding)", len(fr) == 36 and np.abs(fr[0].astype(int) - a).mean() < 6 and np.abs(fr[35].astype(int) - b).mean() < 6)
    for p in ps: p.kill()
    sv.should_exit = True; await task


if BS.check():
    print("[SKIP] Bloodshot CLI not installed (BLOODSHOT_BIN)"); sys.exit(0)
asyncio.run(main())

# ---------- VISTA's Bloodshot tools
from vista.agent import Vista
with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
    v = Vista(os.path.join(d, "v"))
    r = v.film_check("copper_relay"); check("VISTA checks a film before rendering (clean, frames, sound)", r["clean"] and r["frames"] > 0 and r["audio_qa"]["passed"], r.get("defects"))
    spec = v.render_job("copper_relay"); check("VISTA writes an OmniRender job for the whole film at 30 fps (%d frames)" % spec["scenes"][0]["frames"], spec["engine"] == "bloodshot" and spec["scenes"][0]["frames"] == BS.lint("copper_relay", fps=30)["frames"])
    o = os.path.join(d, "relay.mp4"); t = time.time(); v.render_film("copper_relay", o); print("  (1080p whole-film render %.0f s)" % (time.time() - t))
    s = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", o], capture_output=True, text=True).stdout
    check("VISTA renders the film with its own sound", "video" in s and "audio" in s, s)
    if os.environ.get("BLOODSHOT_FFMPEG_DIR"):
        cut = os.path.join(d, "cut.mp4"); a = v.assemble([o, o], cut)
        s = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "csv=p=0", cut], capture_output=True, text=True).stdout
        dur = float([x for x in s.split() if x.replace(".", "").isdigit()][-1])
        lo = subprocess.run([os.path.join(os.environ["BLOODSHOT_FFMPEG_DIR"], "ffmpeg"), "-hide_banner", "-i", cut, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
        I = float(lo.rsplit("I:", 1)[1].split()[0])
        check("VISTA puts two shots on one timeline with sound (%.1f s)" % dur, "audio" in s and dur > 4.5, s)
        src = r["audio_qa"]["integrated_lufs"]
        check("mastering raised the loudness toward -16 LUFS as far as the -1 dBTP peak limit allows (source %.1f, measured %.1f, predicted %.1f, peak %.1f)" % (src, I, a["predicted_lufs"], a["true_peak_dbtp"]),
              abs(I - a["predicted_lufs"]) < 1.0 and I > src + 0.5 and a["true_peak_dbtp"] <= -0.9)
        kinds = [e["kind"] for e in v.memory.events()]
        check("each step is in VISTA's memory", all(k in kinds for k in ("bloodshot_check", "bloodshot_render", "assemble")), kinds)
    else: print("[SKIP] timeline needs BLOODSHOT_FFMPEG_DIR")
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
