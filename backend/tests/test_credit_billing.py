"""
Real tests for proportional credit billing (1 credit = 1 minute of final video).
Uses a real MongoDB (MONGO_URL) and real exported MP4 files made with ffmpeg,
measured with ffprobe, through both the service and the HTTP routes.
Run:  MONGO_URL=mongodb://host:27017 python tests/test_credit_billing.py
"""
import asyncio, os, shutil, subprocess, sys, tempfile, uuid
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor.motor_asyncio import AsyncIOMotorClient
from services.credit_billing import (credits_hundredths_for_seconds, hundredths_to_credits,
                                     is_billable, normalize_engine, probe_duration_seconds)
from services.export_service import ExportService
from services.monetization_service import MonetizationService

results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"))

# Owner's examples (seconds -> credits)
EXAMPLES = [(10, 0.17), (18, 0.30), (30, 0.50), (45, 0.75), (60, 1.00), (90, 1.50), (120, 2.00)]

OUT = tempfile.mkdtemp(prefix="exports_")

async def plan_credits_used_up(db, *creator_ids):
    """The pack tests below were written before plan credits existed; run them on creators
    whose Basic plan credits (87) are already used this month, so only packs pay."""
    period = datetime.now(timezone.utc).strftime("%Y-%m")
    for cid in creator_ids:
        await db.studio_allowances.update_one({"creator_id": cid, "period": period},
                                              {"$set": {"hundredths_used": 8700}}, upsert=True)

def make_clip(seconds, name=None):
    path = os.path.join(OUT, name or f"clip_{seconds}s.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x180:rate=30",
                    "-t", str(seconds), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", path],
                   check=True)
    return path

def math_tests():
    for s, c in EXAMPLES:
        h = credits_hundredths_for_seconds(s)
        check(f"{s} s = {c:.2f} credits", hundredths_to_credits(h) == c, f"got {h/100}")
    check("30 s is not rounded up to 1 full credit", credits_hundredths_for_seconds(30) != 100)
    check("30 s is not 0.30 credits", credits_hundredths_for_seconds(30) != 30)
    check("fractional input: 61.5 s = 1.03", credits_hundredths_for_seconds(61.5) == 103)
    check("long film: 90 min = 90.00", credits_hundredths_for_seconds(5400) == 9000)
    check("ten 10 s exports add up exactly (integer hundredths, no float drift)",
          sum(credits_hundredths_for_seconds(10) for _ in range(10)) == 170)
    for bad in (-1, "abc", float("nan")):
        try:
            credits_hundredths_for_seconds(bad); check(f"bad duration {bad!r} refused", False)
        except ValueError:
            check(f"bad duration {bad!r} refused", True)
    for k in ("draft", "preview", "edit", "script", "subtitle", "image", "regeneration", "compliance_scan", "trailer"):
        check(f"'{k}' is free", not is_billable(k))
    check("'final' is billable", is_billable("final"))
    names = {"CreatorOne": "creatorone", "Realtimeone": "realtimeone", "SkyReel": "skyreel",
             "SkyReels-V2": "skyreel", "LongLive": "longlive", "Long Live": "longlive"}
    check("engine names normalise", all(normalize_engine(k) == v for k, v in names.items()),
          {k: normalize_engine(k) for k in names})

async def export_service_tests(db):
    svc = ExportService(db)
    cid = "creator-1"
    await plan_credits_used_up(db, "creator-1", "creator-2", "creator-3")
    await db.projects.insert_one({"id": "p1", "creator_id": cid, "title": "DRLAGONZILLA teaser"})
    # 20 credits of 1080p (4 x 5-credit packs) + legacy pack bought before this change (5 exports left)
    for _ in range(4):
        await svc.purchase_export_pack(cid, "1080p_5")
    await db.export_purchases.insert_one({"id": "legacy", "creator_id": cid, "pack_id": "1080p_5", "resolution": "1080p",
                                          "exports_remaining": 5, "price_paid": 14.99,
                                          "purchased_at": "2026-01-01T00:00:00+00:00"})
    c = await svc.get_creator_export_credits(cid)
    check("legacy pack (5 exports left) becomes 5.00 credits; total 25.00", c["1080p_remaining"] == 25.0, c["1080p_remaining"])
    total = 2500

    engines = ["CreatorOne", "Realtimeone", "SkyReel", "LongLive"]
    for i, (s, cr) in enumerate(EXAMPLES):
        engine = engines[i % 4]
        path = make_clip(s)
        measured = probe_duration_seconds(path)
        job = await svc.create_export_job(cid, "p1", resolution="1080p", engine=engine, estimated_duration_seconds=s)
        after_create = (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"]
        check(f"{s} s ({engine}): nothing charged when export starts", after_create == total)
        done = await svc.complete_export_job(job["id"], output_path=path)
        total -= round(cr * 100)
        bal = (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"]
        check(f"{s} s ({engine}): measured {measured:.3f} s, charged {cr:.2f}, balance {total/100:.2f}",
              done["credits_charged"] == cr and bal == total and done["billing_status"] == "charged",
              f"charged {done['credits_charged']} bal {bal}")
        again = await svc.complete_export_job(job["id"], output_path=path)
        bal2 = (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"]
        check(f"{s} s: reporting the same export twice doesn't charge twice", bal2 == total and again["credits_charged"] == cr)
    check("metadata runtime filled from the real file (120 s = 2.0 min)", done["metadata"]["runtime_minutes"] == 2.0)

    # Failed exports
    j = await svc.create_export_job(cid, "p1", engine="SkyReel")
    f = await svc.fail_export_job(j["id"], "renderer crashed")
    bal = (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"]
    check("failed export: no credits used", bal == total and f["billing_status"] == "not_charged" and f["credits_charged"] == 0)
    try:
        await svc.complete_export_job(j["id"], duration_seconds=30); check("failed export can't be charged later", False)
    except ValueError:
        check("failed export can't be charged later", True)
    broken = os.path.join(OUT, "broken.mp4"); open(broken, "wb").write(b"not a video")
    j = await svc.create_export_job(cid, "p1", engine="LongLive")
    r = await svc.complete_export_job(j["id"], output_path=broken)
    bal = (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"]
    check("unreadable output file = failed export, no charge", r["status"] == "failed" and bal == total)
    j = await svc.create_export_job(cid, "p1")
    r = await svc.complete_export_job(j["id"], output_path=os.path.join(OUT, "missing.mp4"))
    check("missing output file = failed export, no charge", r["status"] == "failed" and
          (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"] == total)

    # Free kinds through the export pipeline
    clip = make_clip(45, "trailer.mp4")
    for kind in ("trailer", "preview", "draft"):
        j = await svc.create_export_job(cid, "p1", export_kind=kind, engine="CreatorOne")
        r = await svc.complete_export_job(j["id"], output_path=clip)
        bal = (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"]
        check(f"{kind} export of 45 s is free", r["billing_status"] == "free" and r["credits_charged"] == 0 and bal == total)

    # Insufficient balance: export finished, link held, nothing taken; top-up releases it
    cid2 = "creator-2"
    await db.projects.insert_one({"id": "p2", "creator_id": cid2})
    await svc.purchase_export_pack(cid2, "4k_5")  # 5.00 4K credits
    long_clip = make_clip(330, "five_and_half_min.mp4")  # 5.50 credits
    j = await svc.create_export_job(cid2, "p2", resolution="4K")
    r = await svc.complete_export_job(j["id"], output_path=long_clip)
    b2 = (await svc.get_creator_export_credits(cid2))["4k_remaining_hundredths"]
    check("too few credits: nothing taken, file link held, 5.50 due",
          r["billing_status"] == "insufficient_credits" and r["output_file_url"] is None and r["credits_due"] == 5.5 and b2 == 500)
    await svc.purchase_export_pack(cid2, "4k_5")
    r = await svc.retry_billing(j["id"])
    b2 = (await svc.get_creator_export_credits(cid2))["4k_remaining_hundredths"]
    check("after top-up: 5.50 charged across two packs, link released, 4.50 left",
          r["billing_status"] == "charged" and r["credits_charged"] == 5.5 and r["output_file_url"] and b2 == 450, (r, b2))
    check("4K export used 4K credits only; 1080p balance untouched",
          (await svc.get_creator_export_credits(cid))["1080p_remaining_hundredths"] == total)

    # Concurrency: 8 exports of 30 s at once against 2.00 credits -> exactly 4 charged
    cid3 = "creator-3"
    await db.projects.insert_one({"id": "p3", "creator_id": cid3})
    await db.export_purchases.insert_one({"id": "small", "creator_id": cid3, "resolution": "1080p",
                                          "credits_hundredths": 200, "purchased_at": "2026-12-01T00:00:00+00:00"})
    jobs = [await svc.create_export_job(cid3, "p3") for _ in range(8)]
    outs = await asyncio.gather(*[svc.complete_export_job(x["id"], duration_seconds=30) for x in jobs])
    charged = sum(1 for o in outs if o["billing_status"] == "charged")
    left = (await svc.get_creator_export_credits(cid3))["1080p_remaining_hundredths"]
    check("8 exports at once vs 2.00 credits: exactly 4 charged, balance 0.00, never negative",
          charged == 4 and left == 0, (charged, left))

async def monetization_tests(db):
    m = MonetizationService(db)
    now = datetime.now(timezone.utc)
    await db.users.insert_many([
        {"user_id": "viewer-prem", "role": "viewer"},
        {"user_id": "creator-pro", "role": "creator"},
        {"user_id": "old-user", "role": "creator", "export_credits": {"1080p": 3}},
    ])
    await db.subscriptions.insert_many([
        {"user_id": "viewer-prem", "status": "active", "plan_type": "viewer", "plan_tier": "premium"},
        {"user_id": "creator-pro", "status": "active", "plan_type": "creator", "plan_tier": "pro"},
    ])
    check("Premium viewer monthly allowance still 5 (now 5.00 credits)", await m.check_export_credits("viewer-prem", "1080p") == 5.0)
    check("Pro creator monthly allowance still 10 4K (now 10.00 credits)", await m.check_export_credits("creator-pro", "4k") == 10.0)
    r = await m.use_export_credit("viewer-prem", "1080p", 30, "e-a", engine="Realtimeone")
    check("30 s from monthly allowance = 0.50; 4.50 left", r["credits"] == 0.5 and await m.check_export_credits("viewer-prem", "1080p") == 4.5)
    r = await m.use_export_credit("viewer-prem", "1080p", 30, "e-a")
    check("same export id again: not charged twice", r.get("duplicate") and await m.check_export_credits("viewer-prem", "1080p") == 4.5)
    r = await m.use_export_credit("viewer-prem", "1080p", 45, "e-b", export_kind="trailer")
    check("trailer free in subscription path", r.get("free") and await m.check_export_credits("viewer-prem", "1080p") == 4.5)
    await m.add_export_credits("viewer-prem", "pack_1080p_5")
    check("5x pack adds 5.00 credits (9.50 total)", await m.check_export_credits("viewer-prem", "1080p") == 9.5)
    r = await m.use_export_credit("viewer-prem", "1080p", 330, "e-c", engine="LongLive")  # 5.50: 4.50 allowance + 1.00 pack
    check("5.50 uses allowance first (4.50) then pack (1.00); 4.00 left",
          r["from_allowance"] == 4.5 and r["from_packs"] == 1.0 and await m.check_export_credits("viewer-prem", "1080p") == 4.0, r)
    r = await m.use_export_credit("viewer-prem", "1080p", 300.6, "e-d")  # 5.01 > 4.00
    check("not enough credits: refused, nothing taken", not r["charged"] and await m.check_export_credits("viewer-prem", "1080p") == 4.0)
    await db.users.update_one({"user_id": "viewer-prem"}, {"$set": {"monthly_credit_period_start": now - timedelta(days=31)}})
    check("new month: allowance back to 5.00 + 4.00 pack = 9.00", await m.check_export_credits("viewer-prem", "1080p") == 9.0)
    check("old whole-export count (3) becomes 3.00 credits", await m.check_export_credits("old-user", "1080p") == 3.0)

async def route_tests(db_name):
    import httpx
    from fastapi import FastAPI
    os.environ["DB_NAME"] = db_name
    os.environ["EXPORT_WORKER_TOKEN"] = "test-token"
    os.environ["EXPORT_OUTPUT_DIR"] = OUT
    from routes import export_routes
    app = FastAPI(); app.include_router(export_routes.router)
    from db import db
    await plan_credits_used_up(db, "mock-creator-id")
    await db.projects.insert_one({"id": "rp", "creator_id": "mock-creator-id"})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/export/jobs", json={"project_id": "rp"})
        check("HTTP: final export with no credits refused (402)", r.status_code == 402, r.text)
        r = await c.post("/api/export/jobs", json={"project_id": "rp", "export_kind": "trailer"})
        check("HTTP: trailer export allowed with 0 credits", r.status_code == 200, r.text)
        await c.post("/api/export/purchase", json={"pack_id": "1080p_5"})
        r = await c.post("/api/export/jobs", json={"project_id": "rp", "engine": "SkyReel", "estimated_duration_seconds": 18})
        jid = r.json()["id"]
        check("HTTP: job starts, nothing charged", r.status_code == 200 and (await c.get("/api/export/credits")).json()["1080p_remaining"] == 5.0)
        path = make_clip(18, "route18.mp4")
        r = await c.post(f"/api/export/jobs/{jid}/complete", json={"output_path": path})
        check("HTTP: complete without worker token refused", r.status_code == 403)
        r = await c.post(f"/api/export/jobs/{jid}/complete", json={"output_path": "/etc/passwd"},
                         headers={"X-Export-Worker-Token": "test-token"})
        check("HTTP: file outside export folder refused", r.status_code == 400)
        r = await c.post(f"/api/export/jobs/{jid}/complete", json={"output_path": path},
                         headers={"X-Export-Worker-Token": "test-token"})
        cr = (await c.get("/api/export/credits")).json()
        check("HTTP: 18 s SkyReel export charged 0.30, 4.70 left",
              r.status_code == 200 and r.json()["credits_charged"] == 0.3 and cr["1080p_remaining"] == 4.7, (r.text, cr))
        r = await c.post("/api/export/jobs", json={"project_id": "rp", "estimated_duration_seconds": 600})
        check("HTTP: 10 min export refused up front with 4.70 credits (needs 10.00)",
              r.status_code == 402 and "10.00" in r.json()["detail"], r.text)
        r = await c.post("/api/export/jobs", json={"project_id": "rp", "engine": "LongLive"})
        jid = r.json()["id"]
        r = await c.post(f"/api/export/jobs/{jid}/fail", json={"reason": "gpu node lost"},
                         headers={"X-Export-Worker-Token": "test-token"})
        cr = (await c.get("/api/export/credits")).json()
        check("HTTP: failed export costs nothing (still 4.70)", r.json()["billing_status"] == "not_charged" and cr["1080p_remaining"] == 4.7)
        jobs = (await c.get("/api/export/jobs")).json()
        check("HTTP: job list still loads", isinstance(jobs, list) and len(jobs) == 3, jobs)
        packs = (await c.get("/api/export/packs")).json()
        check("HTTP: pack prices unchanged (14.99 / 24.99 / 29.99 / 39.99)",
              [packs[k]["price"] for k in ("1080p_5", "1080p_10", "4k_5", "4k_10")] == [14.99, 24.99, 29.99, 39.99])

async def worker_tests(db_name):
    """AI render queue (SkyReels etc.) and the worker report used by Cinema Studios / GPU nodes."""
    os.environ["DB_NAME"] = db_name
    from db import db
    from services.video_gen_queue import VideoGenQueue, JobStatus
    from services.export_service import ExportService
    svc = ExportService(db)
    await plan_credits_used_up(db, "c-ai")
    await db.export_purchases.insert_one({"id": "wq", "creator_id": "c-ai", "resolution": "1080p",
                                          "credits_hundredths": 500, "purchased_at": "2026-12-01T00:00:00+00:00"})
    bal = lambda: svc.balance_for("c-ai")
    q = VideoGenQueue(storage_path=tempfile.mkdtemp(prefix="vgq_"))
    clip45 = make_clip(45, "skyreels_final.mp4")
    gen = await q.create_job("SkyReels", {"prompt": "x"})
    await q.update_job_status(gen, JobStatus.COMPLETED, output_path=clip45)
    check("AI generation (not final) is free", (await bal())["hundredths"] == 500)
    fin = await q.create_job("SkyReels", {"prompt": "x", "final_export": True, "creator_id": "c-ai"})
    await q.update_job_status(fin, JobStatus.PROCESSING)
    check("final AI render: nothing charged while running", (await bal())["hundredths"] == 500)
    await q.update_job_status(fin, JobStatus.COMPLETED, output_path=clip45)
    meta = q.get_job(fin).metadata
    check("final SkyReels render of 45 s charged 0.75 when it finishes", (await bal())["hundredths"] == 425
          and meta["billing_status"] == "charged" and meta["credits_charged"] == 0.75, meta)
    await q.update_job_status(fin, JobStatus.COMPLETED, output_path=clip45)
    check("same AI job finishing twice isn't charged twice", (await bal())["hundredths"] == 425)
    bad = await q.create_job("LongLive", {"prompt": "x", "final_export": True, "creator_id": "c-ai"})
    await q.update_job_status(bad, JobStatus.FAILED, error_message="out of VRAM")
    check("failed final LongLive render costs nothing", (await bal())["hundredths"] == 425
          and q.get_job(bad).metadata["billing_status"] == "not_charged")
    can = await q.create_job("Realtimeone", {"prompt": "x", "final_export": True, "creator_id": "c-ai"})
    await q.update_job_status(can, JobStatus.CANCELLED)
    check("cancelled final render costs nothing", (await bal())["hundredths"] == 425)
    tr = await q.create_job("CreatorOne", {"prompt": "x", "final_export": True, "creator_id": "c-ai", "export_kind": "trailer"})
    await q.update_job_status(tr, JobStatus.COMPLETED, output_path=clip45)
    check("final-flagged trailer render is free", (await bal())["hundredths"] == 425)

    r = await svc.record_finished_export("c-ai", "cinema:abc", True, engine="CreatorOne", duration_seconds=90)
    check("Cinema Studios report: 90 s final export charged 1.50", r["credits_charged"] == 1.5 and (await bal())["hundredths"] == 275)
    r = await svc.record_finished_export("c-ai", "cinema:abc", True, engine="CreatorOne", duration_seconds=90)
    check("Cinema Studios report sent twice: charged once", (await bal())["hundredths"] == 275 and r["credits_charged"] == 1.5)
    r = await svc.record_finished_export("c-ai", "gpu:x:1", False, engine="SkyReel", error="node lost")
    check("GPU node failed export: not charged", r["billing_status"] == "not_charged" and (await bal())["hundredths"] == 275)
    r = await svc.record_finished_export("c-ai", "gpu:x:2", True, engine="LongLive", resolution="2160p", duration_seconds=60)
    check("4K report with no 4K credits: held, 1080p credits untouched",
          r["billing_status"] == "insufficient_credits" and (await bal())["hundredths"] == 275)

    # Pipeline: only the last step is the final export
    try:
        import torch  # noqa: F401  (AI worker image has it; API tier doesn't)
    except ImportError:
        import types
        stub = types.ModuleType("services.video_gen_base")
        stub.VideoGenException = type("VideoGenException", (Exception,), {})
        sys.modules["services.video_gen_base"] = stub
    from services import pipeline_orchestrator as po
    orch = po.PipelineOrchestrator.__new__(po.PipelineOrchestrator)
    orch.pipelines = {}; orch.storage_path = __import__("pathlib").Path(tempfile.mkdtemp(prefix="pipe_")); orch.queue = q
    pid = await orch.create_pipeline("film", [
        {"model_name": "LTX Studio", "parameters": {"prompt": "a", "final_export": True}},
        {"model_name": "SkyReels", "parameters": {"prompt": "b", "final_export": True}}], created_by="c-ai")
    p = orch.pipelines[pid]
    await orch._execute_next_step(p)
    first = q.get_job(p.steps[0].job_id) if p.steps[0].job_id else None
    check("pipeline step 1 is a generation (final flag removed)", first is not None and "final_export" not in first.parameters,
          first and first.parameters)
    p.current_step_index = 1
    await orch._execute_next_step(p)
    last = q.get_job(p.steps[1].job_id)
    check("pipeline last step is the final export, billed to the pipeline's creator",
          last.parameters.get("final_export") and last.parameters.get("creator_id") == "c-ai", last.parameters)


async def studio_plan_tests(db):
    """CreatorOne Studios plans (owner's sheet, Dec 24 2026): monthly credits used first,
    exact seconds / 60 to 2 decimals, owner/admin unlimited, gates and Ultimate access."""
    from models.creator_subscription_plans import (CreatorTier, get_all_creator_plans, can_use_feature,
                                                   weekly_minutes_limit, can_subscribe, tier_for_user)
    plans = get_all_creator_plans()
    check("Studios prices: Basic free, Pro 14.99, Premium 39.99, Ultimate 99.99",
          [plans[t]["price"] for t in ("basic", "pro", "premium", "ultimate")] == [0.0, 14.99, 39.99, 99.99])
    check("Studios yearly: Premium 479.88, Ultimate 1199.88",
          plans["premium"]["annual_price"] == 479.88 and plans["ultimate"]["annual_price"] == 1199.88)
    check("monthly credits: 87 / 255 / 400 / 480",
          [plans[t]["monthly_credits"] for t in ("basic", "pro", "premium", "ultimate")] == [87, 255, 400, 480])
    check("Ultimate is invite-only; the others are open",
          plans["ultimate"]["access"] == "invite_only" and all(plans[t]["access"] == "open" for t in ("basic", "pro", "premium")))
    basic, pro, prem, ult = ({"creator_tier": t} for t in ("basic", "pro", "premium", "ultimate"))
    admin = {"role": "admin"}
    check("Basic: no FlixSyncTV publishing, Filmhub yes", not can_use_feature(basic, "flixsynctv_publishing") and can_use_feature(basic, "filmhub_export"))
    check("Basic: no OmniAnime / PanelVerse / CineVerse",
          not any(can_use_feature(basic, f) for f in ("omnianime", "panelverse", "cineverse")))
    check("Pro: FlixSyncTV publishing, Season Maker, Movie Maker, Realtimeone, RealTimeEasyEdit",
          all(can_use_feature(pro, f) for f in ("flixsynctv_publishing", "season_maker", "movie_maker", "realtimeone", "realtime_easyedit")))
    check("Pro: OmniAnime / PanelVerse 60 min a week, no CineVerse",
          weekly_minutes_limit(pro, "omnianime") == 60 and weekly_minutes_limit(pro, "panelverse") == 60 and not can_use_feature(pro, "cineverse"))
    check("Pro: no Public Mode / Reality TV Show Maker / Pipeline Studio",
          not any(can_use_feature(pro, f) for f in ("public_mode", "reality_tv_show_maker", "pipeline_studio")))
    check("Premium: Public Mode, Reality TV Show Maker, Pipeline Studio, CineVerse, full OmniAnime",
          all(can_use_feature(prem, f) for f in ("public_mode", "reality_tv_show_maker", "pipeline_studio", "cineverse"))
          and weekly_minutes_limit(prem, "omnianime") == -1)
    check("SkyReel + LongLive on Ultimate only",
          can_use_feature(ult, "skyreel") and can_use_feature(ult, "longlive") and not can_use_feature(prem, "skyreel"))
    check("Ultimate monthly needs an invite or the unlock; annual auto-unlocks",
          not can_subscribe({}, CreatorTier.ULTIMATE, "monthly") and can_subscribe({}, CreatorTier.ULTIMATE, "annual")
          and can_subscribe({"ultimate_invited": True}, CreatorTier.ULTIMATE) and can_subscribe({"ultimate_unlock_paid": True}, CreatorTier.ULTIMATE)
          and can_subscribe({}, CreatorTier.PREMIUM))
    check("active creator_premium subscription maps to Premium",
          tier_for_user({"subscription": {"plan_id": "creator_premium", "status": "active"}}) == CreatorTier.PREMIUM)
    check("owner/admin gets every feature", all(can_use_feature(admin, f) for f in ("cineverse", "skyreel", "pipeline_studio")))
    check("Private Mode tests are free", not is_billable("private_mode_test") and not is_billable("Private Mode"))

    svc = ExportService(db)
    await db.users.insert_many([
        {"id": "s-basic", "role": "creator"},
        {"id": "s-pro", "role": "creator", "creator_tier": "pro"},
        {"id": "s-owner", "role": "admin"},
    ])
    for cid in ("s-basic", "s-pro", "s-owner"):
        await db.projects.insert_one({"id": "pp-" + cid, "creator_id": cid})
    c = await svc.get_creator_export_credits("s-basic")
    check("new Basic creator: 87.00 plan credits this month, no packs needed",
          c["plan_credits_remaining"] == 87.0 and c["1080p_remaining"] == 0, c)
    engines = ["CreatorOne", "Realtimeone", "SkyReel", "LongLive"]
    left = 8700
    for i, (sec, cr) in enumerate([(10, 0.17), (18, 0.30), (30, 0.50), (45, 0.75), (60, 1.00), (90, 1.50), (120, 2.00)]):
        j = await svc.create_export_job("s-basic", "pp-s-basic", engine=engines[i % 4])
        r = await svc.complete_export_job(j["id"], duration_seconds=sec)
        left -= round(cr * 100)
        c = await svc.get_creator_export_credits("s-basic")
        check(f"plan credits: {sec} s ({engines[i % 4]}) = {cr:.2f}, {left/100:.2f} left",
              r["credits_charged"] == cr and c["plan_credits_remaining_hundredths"] == left, (r["credits_charged"], c["plan_credits_remaining"]))
    for kind in ("draft", "preview", "script", "subtitle", "image", "regeneration", "compliance_scan", "trailer", "private_mode_test"):
        j = await svc.create_export_job("s-basic", "pp-s-basic", export_kind=kind)
        r = await svc.complete_export_job(j["id"], duration_seconds=600)
        check(f"plan credits: 10 min {kind} is free", r["billing_status"] == "free" and
              (await svc.get_creator_export_credits("s-basic"))["plan_credits_remaining_hundredths"] == left)
    j = await svc.create_export_job("s-basic", "pp-s-basic")
    await svc.fail_export_job(j["id"], "render crashed")
    check("plan credits: failed export uses none", (await svc.get_creator_export_credits("s-basic"))["plan_credits_remaining_hundredths"] == left)

    c = await svc.get_creator_export_credits("s-pro")
    check("Pro creator: 255.00 plan credits", c["plan_credits_remaining"] == 255.0, c)
    j = await svc.create_export_job("s-pro", "pp-s-pro", engine="Realtimeone")
    r = await svc.complete_export_job(j["id"], duration_seconds=87 * 60)  # an 87-minute movie
    check("Pro: 87-minute movie = 87.00 credits, 168.00 left",
          r["credits_charged"] == 87.0 and (await svc.get_creator_export_credits("s-pro"))["plan_credits_remaining"] == 168.0)

    # Plan credits first, then packs; too few of both = nothing taken
    period = datetime.now(timezone.utc).strftime("%Y-%m")
    await db.studio_allowances.update_one({"creator_id": "s-basic", "period": period}, {"$set": {"hundredths_used": 8650}})  # 0.50 left
    await svc.purchase_export_pack("s-basic", "1080p_5")
    j = await svc.create_export_job("s-basic", "pp-s-basic")
    r = await svc.complete_export_job(j["id"], duration_seconds=90)  # 1.50 = 0.50 plan + 1.00 pack
    c = await svc.get_creator_export_credits("s-basic")
    check("90 s with 0.50 plan credits left: 0.50 from plan, 1.00 from pack (4.00 left)",
          r["credits_charged"] == 1.5 and c["plan_credits_remaining"] == 0 and c["1080p_remaining"] == 4.0, c)
    j = await svc.create_export_job("s-basic", "pp-s-basic")
    r = await svc.complete_export_job(j["id"], duration_seconds=301)  # 5.02 > 4.00
    c = await svc.get_creator_export_credits("s-basic")
    check("not enough plan + pack credits: held, nothing taken",
          r["billing_status"] == "insufficient_credits" and c["1080p_remaining"] == 4.0 and c["plan_credits_remaining"] == 0)
    await db.studio_allowances.update_one({"creator_id": "s-basic", "period": period}, {"$set": {"hundredths_used": 8600}})  # 1.00 left
    j = await svc.create_export_job("s-basic", "pp-s-basic")
    r = await svc.complete_export_job(j["id"], duration_seconds=330)  # 5.50 > 1.00 + 4.00
    c = await svc.get_creator_export_credits("s-basic")
    check("refused export gives plan credits back too (1.00 plan, 4.00 pack still there)",
          r["billing_status"] == "insufficient_credits" and c["plan_credits_remaining"] == 1.0 and c["1080p_remaining"] == 4.0, c)

    # Owner/admin: unlimited internally
    c = await svc.get_creator_export_credits("s-owner")
    check("owner/admin: unlimited credits", c["owner_unlimited"] is True, c)
    j = await svc.create_export_job("s-owner", "pp-s-owner", engine="LongLive")
    r = await svc.complete_export_job(j["id"], duration_seconds=5400)
    row = await db.credit_ledger.find_one({"export_id": j["id"]})
    check("owner/admin: 90-min export completes, nothing deducted",
          r["billing_status"] == "charged" and row["owner_unlimited"] and row["hundredths_deducted"] == 0, row)

    # Concurrency on plan credits: 6 x 30 s at once against 2.00 plan credits -> exactly 4
    await db.users.insert_one({"id": "s-race", "role": "creator"})
    await db.projects.insert_one({"id": "pp-race", "creator_id": "s-race"})
    await db.studio_allowances.insert_one({"creator_id": "s-race", "period": period, "hundredths_used": 8500})
    jobs = [await svc.create_export_job("s-race", "pp-race") for _ in range(6)]
    outs = await asyncio.gather(*[svc.complete_export_job(x["id"], duration_seconds=30) for x in jobs])
    n = sum(1 for o in outs if o["billing_status"] == "charged")
    c = await svc.get_creator_export_credits("s-race")
    check("6 exports at once vs 2.00 plan credits: exactly 4 charged, never below 0",
          n == 4 and c["plan_credits_remaining"] == 0, (n, c["plan_credits_remaining"]))


async def gate_tests(db):
    """Tools connected to the plans (Dec 24 2026): each tool checks the creator's plan, and OmniAnime/PanelVerse
    share Pro's 60 minutes a week."""
    from fastapi import HTTPException
    from plan_gates import check_feature, use_weekly_minutes, refund_weekly_seconds, lowest_plan, PLAN_NAMES
    def need(user, feature):
        try:
            check_feature(user, feature); return None
        except HTTPException as e:
            return e.status_code, e.detail["needed_plan"]
    basic, pro, prem, ult = ({"id": "g-" + t, "creator_tier": t} for t in ("basic", "pro", "premium", "ultimate"))
    admin = {"id": "g-admin", "role": "admin"}
    check("gate: Basic publishing to FlixSyncTV refused, starts on Pro", need(basic, "flixsynctv_publishing") == (403, "Pro"))
    check("gate: Basic Season Maker / Movie Maker refused, Pro allowed",
          need(basic, "season_maker") == (403, "Pro") and need(basic, "movie_maker") == (403, "Pro")
          and need(pro, "season_maker") is None and need(pro, "movie_maker") is None)
    check("gate: EasyEdit open on every plan", all(need(u, "easyedit") is None for u in (basic, pro, prem, ult)))
    check("gate: Pro CineVerse / Pipeline Studio / Reality TV refused, start on Premium",
          all(need(pro, f) == (403, "Premium") for f in ("cineverse", "pipeline_studio", "reality_tv_show_maker")))
    check("gate: SkyReel starts on Ultimate", need(prem, "skyreel") == (403, "Ultimate") and need(ult, "skyreel") is None)
    check("gate: admin passes every gate", all(need(admin, f) is None for f in ("skyreel", "cineverse", "season_maker")))
    check("gate: lowest plans", [PLAN_NAMES[lowest_plan(f)] for f in ("easyedit", "omnianime", "cineverse", "longlive")]
          == ["Basic", "Pro", "Premium", "Ultimate"])
    try:
        await use_weekly_minutes(db, basic, "omnianime", 60); ok = False
    except HTTPException as e:
        ok = e.status_code == 403 and e.detail["error"] == "plan_upgrade_required"
    check("weekly: Basic has no OmniAnime minutes", ok)
    a = await use_weekly_minutes(db, pro, "omnianime", 30 * 60)
    b = await use_weekly_minutes(db, pro, "panelverse", 30 * 60)
    check("weekly: Pro uses 30 + 30 min (OmniAnime and PanelVerse share 60)", b["seconds_used"] == 3600, (a, b))
    try:
        await use_weekly_minutes(db, pro, "omnianime", 1); ok = False
    except HTTPException as e:
        ok = e.status_code == 403 and e.detail["error"] == "weekly_limit_reached" and e.detail["used_minutes"] == 60
    check("weekly: 61st minute refused", ok)
    await refund_weekly_seconds(db, pro, a)
    c = await use_weekly_minutes(db, pro, "omnianime", 8)
    check("weekly: failed render gives minutes back", c["seconds_used"] == 1808, c)
    from datetime import datetime, timedelta, timezone
    nxt = datetime.now(timezone.utc) + timedelta(days=7)
    d = await use_weekly_minutes(db, pro, "omnianime", 600, now=nxt)
    check("weekly: allowance starts fresh next week", d["seconds_used"] == 600, d)
    e1 = await use_weekly_minutes(db, prem, "omnianime", 10 ** 6)
    e2 = await use_weekly_minutes(db, admin, "omnianime", 10 ** 6)
    check("weekly: Premium and admin unlimited", e1["unlimited"] and e2["unlimited"])
    racer = {"id": "g-race", "creator_tier": "pro"}
    async def take():
        try:
            await use_weekly_minutes(db, racer, "omnianime", 8 * 60); return True
        except HTTPException:
            return False
    got = await asyncio.gather(*[take() for _ in range(10)])
    check("weekly: 10 renders of 8 min at once, exactly 7 fit in 60", sum(got) == 7, got)
    from services.export_service import ExportService
    svc = ExportService(db)
    await db.users.insert_one({"id": "g-bal", "creator_tier": "pro"})
    bl = await svc.balance_for("g-bal")
    check("Cinema Studios balance counts plan credits: Pro shows 255.00",
          bl["credits"] == 255.0 and bl["pack_credits"] == 0 and not bl["owner_unlimited"], bl)
    r = await svc.record_finished_export("g-bal", "cinema:gate1", True, engine="CreatorOne", duration_seconds=30)
    bl = await svc.balance_for("g-bal")
    check("Cinema Studios 30 s export takes 0.50 from plan credits (254.50 left)",
          r["credits_charged"] == 0.5 and bl["credits"] == 254.5 and bl["plan_credits_remaining"] == 254.5, (r, bl))
    await db.users.insert_one({"id": "g-own", "role": "admin"})
    r = await svc.record_finished_export("g-own", "cinema:gate2", True, engine="CreatorOne", duration_seconds=600)
    check("Cinema Studios export by owner/admin: not taken from any balance",
          (await svc.balance_for("g-own"))["owner_unlimited"] and r.get("billing_status") == "charged", r)


async def gate_route_tests():
    """HTTP: writes on a gated tool need sign-in and the right plan; reads stay open; the OmniAnime render
    takes its length from the weekly minutes; CreatorOne Studios season plan and publishing check the plan."""
    import httpx
    from fastapi import APIRouter, Depends, FastAPI
    from jose import jwt
    from db import db
    from ecosystem.common import secret_key
    from plan_gates import plan_gate
    from routes import omnianime_routes
    from ecosystem import routes_studios
    probe = APIRouter(prefix="/api/probe")
    @probe.get("/info")
    async def _info():
        return {"ok": True}
    @probe.post("/make")
    async def _make():
        return {"made": True}
    @probe.post("/other")
    async def _other():
        return {"made": True}
    app = FastAPI()
    app.include_router(probe, dependencies=[Depends(plan_gate("movie_maker", ("/make",)))])
    app.include_router(omnianime_routes.router, dependencies=[Depends(plan_gate("omnianime"))])
    app.include_router(routes_studios.router)
    tok = {}
    for t in ("basic", "pro", "premium"):
        uid = "gr-" + t
        await db.users.insert_one({"id": uid, "email": f"{uid}@example.com", "role": "creator", "creator_tier": t})
        tok[t] = {"Authorization": "Bearer " + jwt.encode({"sub": uid}, secret_key(), algorithm="HS256")}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        check("HTTP gate: reads stay open without sign-in", (await c.get("/api/probe/info")).status_code == 200)
        check("HTTP gate: write without sign-in refused (401)", (await c.post("/api/probe/make")).status_code == 401)
        r = await c.post("/api/probe/make", headers=tok["basic"])
        check("HTTP gate: Basic refused Movie Maker (403, needs Pro)",
              r.status_code == 403 and r.json()["detail"]["needed_plan"] == "Pro", r.text)
        check("HTTP gate: Pro allowed Movie Maker", (await c.post("/api/probe/make", headers=tok["pro"])).status_code == 200)
        check("HTTP gate: only the named paths are gated", (await c.post("/api/probe/other")).status_code == 200)
        body = {"title": "Gate test", "scenes": [], "duration_seconds": 30}
        r = await c.post("/api/omnianime/render", json=body, headers=tok["basic"])
        check("HTTP OmniAnime: Basic refused (403)", r.status_code == 403, r.text)
        r = await c.post("/api/omnianime/render", json=body, headers=tok["pro"])
        u = await db.studio_weekly_usage.find_one({"user_id": "gr-pro"})
        check("HTTP OmniAnime: Pro 30 s render takes 30 s of the weekly minutes",
              r.status_code == 200 and u and u["seconds_used"] == 30, (r.status_code, r.text[:200], u))
        check("HTTP OmniAnime: info still open", (await c.get("/api/omnianime/info")).status_code == 200)
        r = await c.post("/api/studios/productions/nope/season-plan", headers=tok["basic"])
        check("HTTP Studios: Basic Season Maker refused (403)", r.status_code == 403, r.text)
        r = await c.post("/api/studios/productions/nope/season-plan", headers=tok["pro"])
        check("HTTP Studios: Pro Season Maker passes the gate", r.status_code != 403, r.text)
        pub = {"destination": "cinema", "title": "T", "synopsis": "S", "genre": "Kaiju", "rating": "PG-13",
               "poster_asset_id": "x"}
        r = await c.post("/api/studios/productions/nope/publish/prepare", json=pub, headers=tok["basic"])
        check("HTTP Studios: Basic publishing to FlixSyncTV refused (403)", r.status_code == 403, r.text)
        r = await c.post("/api/studios/productions/nope/publish/prepare", json={**pub, "destination": "cineverse"},
                         headers=tok["pro"])
        check("HTTP Studios: Pro publishing to CineVerse refused (403, needs Premium)",
              r.status_code == 403 and r.json()["detail"]["needed_plan"] == "Premium", r.text)
        r = await c.post("/api/studios/productions/nope/publish/prepare", json={**pub, "destination": "cineverse"},
                         headers=tok["premium"])
        check("HTTP Studios: Premium CineVerse passes the gate", r.status_code != 403, r.text)


def plans_unchanged():
    from services.monetization_service import VIEWER_PLANS, CREATOR_PLANS, EXPORT_PACKS
    from models.creator_subscription_plans import get_all_creator_plans
    check("viewer plan prices unchanged (0 / 9.99)", [VIEWER_PLANS[k]["price"] for k in ("free", "premium")] == [0.0, 9.99])
    check("creator plan prices unchanged (0 / 19.99)", [CREATOR_PLANS[k]["price"] for k in ("free", "pro")] == [0.0, 19.99])
    check("monthly allowances unchanged (5 x 1080p, 10 x 4K)",
          VIEWER_PLANS["premium"]["free_exports_1080p"] == 5 and CREATOR_PLANS["pro"]["free_exports_4k"] == 10)
    check("pack sizes/prices unchanged", [(p["quantity"], p["price"]) for p in EXPORT_PACKS.values()] == [(5, 14.99), (10, 39.99)])
    check("Cinema Studios plan prices unchanged (0 / 14.99 / 39.99 / 99.99)",
          sorted(p["price"] for p in get_all_creator_plans().values()) == [0.0, 14.99, 39.99, 99.99])

async def main():
    math_tests()
    name = "test_credits_" + uuid.uuid4().hex[:6]
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[name]
    try:
        await export_service_tests(db)
        await monetization_tests(db)
        await studio_plan_tests(db)
        await gate_tests(db)
    finally:
        await db.client.drop_database(name)
    rname = "test_credit_routes_" + uuid.uuid4().hex[:6]
    try:
        await route_tests(rname)
        await gate_route_tests()
    finally:
        await AsyncIOMotorClient(os.environ["MONGO_URL"]).drop_database(rname)
    wname = "test_credit_workers_" + uuid.uuid4().hex[:6]
    try:
        await worker_tests(wname)
    finally:
        await AsyncIOMotorClient(os.environ["MONGO_URL"]).drop_database(wname)
    plans_unchanged()
    shutil.rmtree(OUT, ignore_errors=True)
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)

if __name__ == "__main__":
    asyncio.run(main())
