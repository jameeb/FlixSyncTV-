"""
OmniRender Phases 1, 2 and 4: a real web server, real worker programs over HTTP, a killed machine, and attempts to cross from
Lite into Core at the address, service, storage and machine levels. Database: MONGO_URL if it answers, else in memory.
Run:  python tests/test_omnirender.py
"""
import asyncio, os, signal, subprocess, sys, tempfile, threading, time, types, uuid
HERE = os.path.dirname(os.path.abspath(__file__)); BACK = os.path.dirname(HERE); sys.path.insert(0, BACK)
for extra in (os.environ.get("TEST_PYLIB"),): extra and sys.path.append(extra)
import cv2, httpx, numpy as np
from omnirender import engines as E


@E.register
class TestCard:
    """Test only: each frame carries its own number as a pattern, so order and completeness can be read back from the film."""
    name = "testcard"
    def check(self): return ""
    def render(self, scene, settings, assets, wanted, emit, stop):
        if scene["seed"] == 666: raise ValueError("this scene always breaks")
        for i in wanted:
            if stop(): return
            time.sleep(float(os.environ.get("CARD_SLOW", "0")))
            im = np.full((settings["height"], settings["width"], 3), 40, np.uint8); v = scene["seed"] * 512 + i
            for b in range(14): im[20:120, 20 + b * 40:55 + b * 40] = 235 if v >> b & 1 else 10
            emit(i, im)


def read_numbers(path):
    c, out = cv2.VideoCapture(path), []
    while True:
        ok, f = c.read()
        if not ok: return out
        out.append(sum((f[70, 37 + b * 40].mean() > 128) << b for b in range(14)))


if len(sys.argv) > 1 and sys.argv[1] == "worker":
    from omnirender.worker import Worker
    w = Worker(sys.argv[2], sys.argv[3], host=sys.argv[4]); idle = 0
    while idle < int(sys.argv[5]):
        idle = 0 if w.once() else idle + 1; idle and time.sleep(.2)
    raise SystemExit

results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {str(detail)[:500]}"), flush=True)


async def database():
    if os.environ.get("MONGO_URL"):
        from motor.motor_asyncio import AsyncIOMotorClient
        c = AsyncIOMotorClient(os.environ["MONGO_URL"], serverSelectionTimeoutMS=3000)
        try: await c.admin.command("ping"); return c["omni_" + uuid.uuid4().hex[:8]], "MongoDB"
        except Exception as e:
            if os.environ.get("REQUIRE_MONGO"): raise SystemExit(f"[FAIL] MongoDB did not answer: {type(e).__name__}")
    elif os.environ.get("REQUIRE_MONGO"): raise SystemExit("[FAIL] MONGO_URL is not set")
    from mongomock_motor import AsyncMongoMockClient
    return AsyncMongoMockClient()["t"], "in-memory database"


async def main():
    os.environ.setdefault("JWT_SECRET_KEY", uuid.uuid4().hex); os.environ.setdefault("JWT_SECRET", os.environ["JWT_SECRET_KEY"])
    root = tempfile.mkdtemp(prefix="omni_test_"); os.environ["OMNIRENDER_STORE"] = root; print("files:", root); os.environ.pop("OMNIRENDER_STORE_CORE", None)
    db, kind = await database(); print("database:", kind); sys.modules["db"] = types.SimpleNamespace(db=db)
    from fastapi import FastAPI
    from jose import jwt
    import uvicorn
    from ecosystem import common
    from omnirender import manager as M, policy as P, store as S
    from routes import omnirender_routes as R
    M.LEASE = 3.0
    PUTS, put0 = [], M.Manager.put_frame
    async def put(self, w, tid, lease, number, png):
        await put0(self, w, tid, lease, number, png); PUTS.append((tid, int(number)))
    M.Manager.put_frame = put; M.MIN_FREE = 50 << 20
    R.manager = lambda: M.Manager(db, S.LocalStore(), E.ENGINES, lease=3.0)
    P.VERIFIED[(640, 360)] = (24, 60)
    app = FastAPI(); app.include_router(R.router); mg = R.manager(); await mg.ensure_indexes()
    sv = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error")); task = asyncio.create_task(sv.serve())
    while not sv.started: await asyncio.sleep(.05)
    url = "http://127.0.0.1:%d" % sv.servers[0].sockets[0].getsockname()[1]
    ids = {n: {"id": uuid.uuid4().hex, "email": n + "@example.com", "role": r} for n, r in dict(ana="creator", ben="creator", vic="viewer", boss="admin", studio="admin", office="admin").items()}
    await db.users.insert_many([dict(v) for v in ids.values()])
    c = httpx.AsyncClient(base_url=url + "/api/omnirender", timeout=60)
    async def call(who, method, path, **kw):
        h = {"Authorization": "Bearer " + jwt.encode({"sub": ids[who]["id"]}, common.secret_key(), algorithm=common.ALGORITHM)} if who else {}
        return await c.request(method, path, headers=dict(h, **kw.pop("headers", {})), **kw)
    def spec(mode="lite", **kw):
        d = dict(title="t", engine="testcard", preset="draft" if mode == "lite" else "studio_review", width=640, height=360, fps=24, chunk=6,
                 scenes=[{"id": "s1", "frames": 20, "seed": 1}, {"id": "s2", "frames": 15, "seed": 2}]); d.update(kw); return d
    async def make_worker(who, mode):
        r = await call(who, "POST", "/admin/workers", json={"mode": mode, "name": "m"}); return r.json()
    def start(key, host="h1", idle=8, slow="0"):
        return subprocess.Popen([sys.executable, os.path.abspath(__file__), "worker", url, key, host, str(idle)], env=dict(os.environ, CARD_SLOW=slow), stdout=open(os.path.join(root, "workers.log"), "a"), stderr=subprocess.STDOUT)
    async def wait(who, mode, jid, states=("done", "failed", "cancelled"), secs=90):
        t = time.time()
        while time.time() - t < secs:
            s = (await call(who, "GET", f"/{mode}/jobs/{jid}")).json()
            if s["state"] in states: return s
            await asyncio.sleep(.2)
        return s

    # ---------- who gets in
    for who, exp in ((None, (401, 403)), ("vic", (403,)), ("ana", (200,)), ("studio", (403,))):
        r = await call(who, "GET", "/lite/jobs"); check(f"Lite address for {who or 'nobody'}: {r.status_code}", r.status_code in exp, r.text)
    for who in ("ana", "vic", "studio"):
        r = await call(who, "GET", "/core/jobs"); check(f"Core is not even confirmed to {who}", r.status_code == 404 and "Core" not in r.text, r.text)
    r = await call("ana", "PUT", f"/admin/core-members/{ids['ana']['id']}"); check("a creator cannot add anyone to Core", r.status_code == 403, r.text)
    r = await call("boss", "PUT", f"/admin/core-members/{ids['ana']['id']}"); check("even an admin cannot add a creator to Core", r.status_code == 409, r.text)
    r = await call("boss", "PUT", f"/admin/core-members/{ids['studio']['id']}"); check("an admin can add an internal account", r.status_code == 200, r.text)
    r = await call("studio", "GET", "/core/jobs"); check("the internal account is now in", r.status_code == 200, r.text)
    await db.omnirender_core_members.insert_one({"user_id": ids["ben"]["id"]})
    r = await call("ben", "GET", "/core/jobs"); check("a creator forced onto the list in the database is still refused", r.status_code == 404, r.text)
    await db.omnirender_core_members.delete_one({"user_id": ids["ben"]["id"]})
    a, b = (await call("ana", "GET", "/capabilities")).json(), (await call("studio", "GET", "/capabilities")).json()
    check("a creator's capability list shows Lite only, no Core settings", [m["mode"] for m in a["modes"]] == ["lite"] and "studio_" not in str(a), a)
    check("the studio's shows Core only", [m["mode"] for m in b["modes"]] == ["core"], b)

    # ---------- validation
    bad = dict(preset_of_core=dict(preset="studio_anime"), made_up_preset=dict(preset="zzz"), engine=dict(engine="moonray"), four_k=dict(width=3840, height=2160),
               sixty=dict(fps=60), untested_size=dict(width=1600, height=900), odd=dict(width=641), own_settings=dict(settings={"crf": 0}), mode_in_body=dict(mode="core"),
               core_priority=dict(priority=90), no_scenes=dict(scenes=[]), too_long=dict(scenes=[{"id": "a", "frames": 99999}]), same_id=dict(scenes=[{"id": "a", "frames": 1}] * 2),
               path_id=dict(scenes=[{"id": "../x", "frames": 1}]), nan=dict(priority="9"), scene_extra=dict(scenes=[{"id": "a", "frames": 1, "supersample": 4}]))
    rs = {k: await call("ana", "POST", "/lite/jobs", json=spec(**v)) for k, v in bad.items()}
    check("16 bad or over-reaching jobs are refused", all(r.status_code == 422 for r in rs.values()), {k: r.status_code for k, r in rs.items()})
    check("asking for a Core preset reads the same as asking for a made-up one", rs["preset_of_core"].text == rs["made_up_preset"].text)
    check("nothing was left in the queue", await db.omnirender_jobs.count_documents({}) == 0 and await db.omnirender_tasks.count_documents({}) == 0)

    # ---------- full run, two machines
    wl, wl2, wc = await make_worker("boss", "lite"), await make_worker("boss", "lite"), await make_worker("studio", "core")
    r = await call("boss", "POST", "/admin/workers", json={"mode": "core", "name": "x"}); check("an admin outside Core cannot make a Core machine key", r.status_code == 404, r.text)
    raw = str(await db.omnirender_workers.find({}, {"_id": 0}).to_list(9)); check("machine keys are stored only as fingerprints", wl["key"].split(".")[1] not in raw and wc["key"].split(".")[1] not in raw)
    j = (await call("ana", "POST", "/lite/jobs", json=spec())).json(); ps = [start(wl["key"], "h1", slow=".03"), start(wl2["key"], "h2", slow=".03")]
    s = await wait("ana", "lite", j["id"]); check("a two-scene job finishes", s["state"] == "done" and s["progress"] == 100, s)
    who = {t["worker"] for t in await db.omnirender_tasks.find({"job": j["id"], "kind": "frames"}).to_list(99)}; check("both machines did part of it", len(who) == 2, who)
    f = os.path.join(root, "o.mp4"); r = await call("ana", "GET", f"/lite/jobs/{j['id']}/output"); open(f, "wb").write(r.content)
    want = [512 + i for i in range(20)] + [1024 + i for i in range(15)]; got = read_numbers(f)
    check("the film has all 35 frames, each once, in order", got == want, got)
    for p in ps: await asyncio.to_thread(p.wait, 30)

    # ---------- a machine is killed
    j = (await call("ana", "POST", "/lite/jobs", json=spec(chunk=20, scenes=[{"id": "s1", "frames": 20, "seed": 3}]))).json(); p = start(wl["key"], slow=".15")
    while (await call("ana", "GET", f"/lite/jobs/{j['id']}")).json()["frames_done"] < 6: await asyncio.sleep(.05)
    p.send_signal(signal.SIGKILL); p.wait(); fd = os.path.join(root, "lite", "jobs", j["id"], "frames", "s1"); before = {n: os.stat(os.path.join(fd, n)).st_mtime_ns for n in os.listdir(fd) if n.endswith(".png")}
    old = await db.omnirender_tasks.find_one({"job": j["id"], "kind": "frames"}); p = start(wl2["key"], "h2", idle=40); s = await wait("ana", "lite", j["id"]); p.kill(); p.wait()
    drawn = [n for job, n in PUTS if job == old["id"]]
    check(f"killed after {len(before)} frames: another machine finished it", s["state"] == "done" and s["retries"] == 1 and len(before) < 20, s)
    check("the finished frames were kept, not drawn again", sorted(drawn) == list(range(20)) or (len(drawn) <= 21 and set(drawn) == set(range(20))), drawn)
    left = os.listdir(os.path.join(root, "lite", "jobs", j["id"])); check("once finished only the film is kept; raw frames are cleared", not [x for x, _, f in os.walk(os.path.join(root, "lite", "jobs", j["id"])) if any(n.endswith(".png") for n in f)] and "output.mp4" in left, left)
    open(f, "wb").write((await call("ana", "GET", f"/lite/jobs/{j['id']}/output")).content); check("and the film is complete", read_numbers(f) == [1536 + i for i in range(20)])
    H = lambda w, l="": {"X-Render-Key": w["key"], "X-Lease": l}
    r = await c.post(f"/worker/{old['id']}/complete", headers=H(wl, old["lease"])); check("the dead machine's old lease is refused if it comes back", r.status_code == 409, r.text)

    # ---------- a piece that always breaks, cancel, resume
    j = (await call("ana", "POST", "/lite/jobs", json=spec(scenes=[{"id": "ok", "frames": 5, "seed": 1}, {"id": "bad", "frames": 5, "seed": 666}]))).json()
    await db.omnirender_tasks.update_many({"job": j["id"]}, {"$set": {"not_before": 0}}); p = start(wl["key"], idle=30); s = await wait("ana", "lite", j["id"]); p.kill()
    check("a broken scene stops the job after 3 tries, with the reason", s["state"] == "failed" and "always breaks" in (s["error"] or ""), s)
    n = await db.omnirender_events.count_documents({"job": j["id"], "event": "piece_requeued"}); check("tried 3 times, not forever", n == 2, n)
    await db.omnirender_jobs.update_one({"id": j["id"]}, {"$set": {"scenes.1.seed": 2}}); s0 = (await call("ana", "POST", f"/lite/jobs/{j['id']}/resume")).json(); p = start(wl["key"], idle=30); s = await wait("ana", "lite", j["id"]); p.kill()
    check("after the cause is fixed, resume keeps the good scene and finishes", s0["frames_done"] == 5 and s["state"] == "done", (s0, s))
    j = (await call("ana", "POST", "/lite/jobs", json=spec(chunk=35, scenes=[{"id": "s1", "frames": 35, "seed": 1}]))).json(); p = start(wl["key"], slow=".15", idle=15)
    while (await call("ana", "GET", f"/lite/jobs/{j['id']}")).json()["frames_done"] < 3: await asyncio.sleep(.05)
    s = (await call("ana", "POST", f"/lite/jobs/{j['id']}/cancel")).json(); await asyncio.sleep(1.5); d1 = len(os.listdir(os.path.join(root, "lite", "jobs", j["id"], "frames", "s1"))); await asyncio.sleep(1.5)
    d2 = len(os.listdir(os.path.join(root, "lite", "jobs", j["id"], "frames", "s1"))); check("cancel stops the machine mid-piece", s["state"] == "cancelled" and d1 == d2 < 35, (s, d1, d2)); p.kill()
    r = await call("ana", "GET", f"/lite/jobs/{j['id']}/output"); check("no film is offered for a cancelled job", r.status_code == 409)

    # ---------- limits
    rr = await asyncio.gather(*[call("ben", "POST", "/lite/jobs", json=spec()) for _ in range(6)]); codes = sorted(r.status_code for r in rr)
    check("six jobs sent at once: two accepted, four told to wait", codes == [200, 200, 429, 429, 429, 429] and await db.omnirender_jobs.count_documents({"owner": ids["ben"]["id"]}) == 2, codes)
    r = await call("ana", "POST", "/lite/jobs", json=spec()); check("one creator's limit does not block another", r.status_code == 200, r.text); ja = r.json()["id"]
    k = [(await c.post("/worker/claim", headers=H(w), json={"engines": ["testcard"], "host": "q"})).json() for w in (wl, wl2, wl)]
    check("Lite never runs more than its 2 pieces at a time", [bool(x["task"]) for x in k] == [True, True, False], k)
    await db.omnirender_tasks.update_many({"worker": {"$in": [wl["id"], wl2["id"]]}, "state": "running"}, {"$set": {"state": "ready", "lease": None, "worker": None}})
    M.MIN_FREE = 1 << 60; x = (await c.post("/worker/claim", headers=H(wl), json={"engines": ["testcard"], "host": "q"})).json(); M.MIN_FREE = 50 << 20
    x2 = (await c.post("/worker/claim", headers=H(wl), json={"engines": ["testcard"], "host": "q"})).json(); check("when the disk is nearly full no new frames are started; they carry on when there is room", x["task"] is None and x2["task"], (x, x2))
    n0 = P.MODES["lite"].frames_per_day; await db.omnirender_jobs.insert_one({"id": "old", "mode": "lite", "owner": ids["vic"]["id"], "state": "done", "created": time.time() - 60, "frames": n0 - 10})
    await db.users.update_one({"id": ids["vic"]["id"]}, {"$set": {"role": "creator"}}); r = await call("vic", "POST", "/lite/jobs", json=spec()); check("the daily frame limit holds", r.status_code == 429, r.text)

    # ---------- many machines grabbing at once
    big = (await call("studio", "POST", "/core/jobs", json=spec("core", chunk=1, scenes=[{"id": "r", "frames": 40, "seed": 1}]))).json()
    grabs = await asyncio.gather(*[c.post("/worker/claim", headers={"X-Render-Key": wc["key"]}, json={"engines": ["testcard"], "host": f"z{i}"}) for i in range(60)])
    ts = [g.json()["task"] for g in grabs if g.status_code == 200 and g.json()["task"]]; check("60 grabs at the same moment for 40 pieces: 40 given out, none twice", len(ts) == 40 and len(set(ts)) == 40, (len(ts), len(set(ts)), [g.status_code for g in grabs if g.status_code != 200]))
    await call("studio", "POST", f"/core/jobs/{big['id']}/cancel")
    # ---------- crossing attempts with live jobs on both sides
    aid = {}
    for who, mode in (("ana", "lite"), ("ben", "lite"), ("studio", "core")):
        r = await call(who, "POST", f"/{mode}/assets/image", content=b"secret of " + who.encode()); aid[who] = r.json()["id"]
    jc = (await call("studio", "POST", "/core/jobs", json=spec("core", priority=80, scenes=[{"id": "s1", "frames": 6, "seed": 5, "image": aid["studio"]}]))).json(); check("Core accepts a studio job", "id" in jc, jc)
    codes = []
    for who in ("ana", "ben"):
        for path in (f"/core/jobs/{jc['id']}", f"/lite/jobs/{jc['id']}", f"/core/jobs/{jc['id']}/output", f"/lite/jobs/{jc['id']}/output"): codes.append((await call(who, "GET", path)).status_code)
        for path in (f"/core/jobs/{jc['id']}/cancel", f"/lite/jobs/{jc['id']}/cancel", f"/lite/jobs/{jc['id']}/resume", "/core/assets/image"): codes.append((await call(who, "POST", path, content=b"x")).status_code)
        codes.append((await call(who, "POST", "/core/jobs", json=spec("core"))).status_code)
    check("18 creator attempts on a Core job all read 'not found'", set(codes) == {404}, codes)
    r = [await call("ana", "POST", "/lite/jobs", json=spec(scenes=[{"id": "s", "frames": 1, "image": aid[x]}])) for x in ("studio", "ben")]; check("a creator cannot use a Core file or another creator's file", [x.status_code for x in r] == [404, 404], [x.text for x in r])
    r = [await call("ben", "GET", f"/lite/jobs/{ja}"), await call("ben", "POST", f"/lite/jobs/{ja}/cancel")]; check("a creator cannot see or stop another creator's job", [x.status_code for x in r] == [404, 404])
    r = await call("studio", "GET", f"/lite/jobs/{ja}"); check("a Core account cannot open creator jobs either", r.status_code == 403, r.text)
    for w in (wl, wl2): await db.omnirender_tasks.update_many({"worker": w["id"]}, {"$set": {"state": "cancelled", "lease": None}})
    await db.omnirender_tasks.update_many({"mode": "lite"}, {"$set": {"state": "cancelled"}})
    r = (await c.post("/worker/claim", headers=H(wl), json={"engines": ["testcard"], "host": "h1"})).json(); check("a Lite machine is never given Core work, even with nothing else to do", r["task"] is None, r)
    k = (await c.post("/worker/claim", headers=H(wc), json={"engines": ["testcard"], "host": "h1"})).json(); check("the Core machine gets it", k["job"] == jc["id"], k)
    L = k["lease"]; T = k["task"]; png = cv2.imencode(".png", np.zeros((360, 640, 3), np.uint8))[1].tobytes()
    r = [await c.get(f"/worker/{T}/asset/{aid['studio']}", headers=H(wl, L)), await c.put(f"/worker/{T}/frame/0", headers=H(wl, L), content=png), await c.post(f"/worker/{T}/complete", headers=H(wl, L))]
    check("a Lite machine with a stolen Core lease still gets nothing", [x.status_code for x in r] == [409] * 3, [x.text for x in r])
    r = [await c.get(f"/worker/{T}/asset/{aid['ana']}", headers=H(wc, L)), await c.get(f"/worker/{T}/asset/{aid['studio']}", headers=H(wc, L)), await c.get(f"/worker/{T}/source/s1/0", headers=H(wc, L))]
    check("a machine can read only the files of the piece it holds", [x.status_code for x in r] == [404, 200, 404], [x.status_code for x in r])
    r = [await c.put(f"/worker/{T}/frame/99", headers=H(wc, L), content=png), await c.put(f"/worker/{T}/frame/0", headers=H(wc, L), content=png[:-20]), await c.put(f"/worker/{T}/frame/0", headers=H(wc, L), content=b"\x89PNG" + b"0" * 99), await c.post(f"/worker/{T}/complete", headers=H(wc, L))]
    check("wrong, cut-off and fake frames, and an early 'done', are refused", [x.status_code for x in r] == [409, 422, 422, 409], [x.text for x in r])
    r = [await c.post("/worker/claim", headers={"X-Render-Key": x}, json={}) for x in ("", "x", wl["id"] + ".wrong", wl["id"])]; check("wrong machine keys are refused", [x.status_code for x in r] == [401] * 4)
    await db.omnirender_tasks.update_many({"job": ja}, {"$set": {"state": "ready", "not_before": 0}})
    r = (await c.post("/worker/claim", headers=H(wl), json={"engines": ["testcard"], "host": "h1"})).json(); r2 = (await c.post("/worker/claim", headers=H(wl), json={"engines": ["testcard"], "host": "h9"})).json()
    check("on a shared computer Lite waits while Core is rendering; elsewhere it carries on", r["task"] is None and r2["task"], (r, r2))
    r = await call("boss", "DELETE", f"/admin/workers/{wl['id']}"); r2 = await c.post("/worker/claim", headers=H(wl), json={}); check("a switched-off machine is out at once", r.status_code == 200 and r2.status_code == 401, (r.text, r2.text))
    r = await call("boss", "DELETE", f"/admin/workers/{wc['id']}"); check("an admin outside Core cannot switch off a Core machine", r.status_code == 404, r.text)
    bad = 0
    for parts in (("..", "core"), ("a/../../core",), ("/etc/passwd",), (".hidden",), ("",), ("a\x00b",)):
        try: S.LocalStore().scope("lite", "assets").path(*parts)
        except P.Denied: bad += 1
    os.makedirs(os.path.join(root, "lite", "assets"), exist_ok=True); os.symlink(os.path.join(root, "core"), os.path.join(root, "lite", "assets", "ln"))
    try: S.LocalStore().scope("lite", "assets").get("ln", "assets", aid["studio"])
    except P.Denied: bad += 1
    check("storage refuses 7 ways of climbing out of Lite's folder", bad == 7, bad)
    check("Lite and Core files sit in separate folders", os.path.exists(os.path.join(root, "core", "assets", aid["studio"])) and not os.path.exists(os.path.join(root, "lite", "assets", aid["studio"])))
    m1, m2, m3 = [await call(x, "GET", "/admin/metrics") for x in ("boss", "studio", "ana")]
    check("monitoring: Core numbers only for Core, none for creators, no titles", "core" not in m1.text and 'mode="core"' in m2.text and m3.status_code == 403 and "omnirender_requeued_total" in m1.text, (m1.text[:300], m3.status_code))
    p = start(wc["key"], "h1", idle=40); s = await wait("studio", "core", jc["id"]); p.kill(); check("the Core job then finishes", s["state"] == "done", s)
    await call("boss", "DELETE", f"/admin/core-members/{ids['studio']['id']}"); r = await call("studio", "GET", f"/core/jobs/{jc['id']}/output"); check("taken off the list, the account loses Core at once", r.status_code == 404)
    r = [await c.request(x, y, json=z) for x, y, z in (("POST", "/render", {"scene_id": "1", "tier": "owner_full"}), ("GET", "/infrastructure", None), ("GET", "/layers/anime?tier=owner_full", None))]
    check("the old open addresses are gone", all(x.status_code in (401, 403, 404, 405) for x in r), [x.status_code for x in r])
    sv.should_exit = True; await task
    if kind == "MongoDB": await db.client.drop_database(db.name)      # its own throwaway database, made by this run
    print(f"\n{sum(results)}/{len(results)} passed"); raise SystemExit(0 if all(results) else 1)

asyncio.run(main())
