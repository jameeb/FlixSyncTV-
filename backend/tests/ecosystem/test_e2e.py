"""End-to-end: CreatorOne Studios (8101) -> publish -> FlixSyncTV (8102) -> viewer, plus the After Dark gate.

Stand-in media: the shot clips, panels, posters and music are generated here with ffmpeg / Pillow test patterns.
They stand in for CreatorOne Video Model / PictureMe output, which is not run in this test.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from pymongo import MongoClient

S = os.environ.get("E2E_STUDIOS", "http://127.0.0.1:8101")
V = os.environ.get("E2E_VIEWER", "http://127.0.0.1:8102")
WORKER_TOKEN = os.environ.get("E2E_WORKER_TOKEN", "e2e-worker")   # Coolify generates its own
ONE_SITE = os.environ.get("E2E_MODE") == "one_site"   # both products in one site (one API, one address)
WORK = Path(os.environ.get("E2E_WORK", "/tmp/flixsync_e2e"))
FIX = WORK / "fixtures"
FIX.mkdir(parents=True, exist_ok=True)
mongo = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
VDB = mongo[os.environ["VIEWER_DB"]]
RESULTS = []
T0 = time.time()


def check(name, cond, detail=""):
    RESULTS.append({"check": name, "pass": bool(cond), "detail": detail})
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""), flush=True)
    if not cond and os.environ.get("GITHUB_ACTIONS"):
        print(f"::error title=e2e check failed::{name} {str(detail)[:300]}", flush=True)
    return cond


def ff(args):
    subprocess.run(["ffmpeg", "-y", "-v", "error"] + args, check=True)


def clip(path, seconds, color, freq):
    ff(["-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=24:duration={seconds}", "-f", "lavfi",
        "-i", f"sine=frequency={freq}:duration={seconds}", "-vf", f"drawbox=c={color}@0.4:t=fill",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)])
    return path


def image(path, color, text):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (800, 1100), color)
    d = ImageDraw.Draw(im)
    d.rectangle([40, 40, 760, 1060], outline=(255, 255, 255), width=8)
    d.text((80, 80), text, fill=(255, 255, 255))
    im.save(path, quality=90)
    return path


def tone(path, seconds=20):
    ff(["-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds}", "-c:a", "aac", str(path)])
    return path


def reg(base, email, role, password="E2e-passw0rd!"):
    r = httpx.post(f"{base}/api/auth/register", json={"email": email, "password": password, "role": role})
    r.raise_for_status()
    return r.json()["access_token"], r.json()["user"]["id"]


def H(tok, profile=None, ad=None):
    h = {"Authorization": f"Bearer {tok}"}
    if profile:
        h["X-Profile-Id"] = profile
    if ad:
        h["X-After-Dark-Session"] = ad
    return h


def up(tok, pid, path, kind, tool="upload", chars="", locs="", name=""):
    with open(path, "rb") as f:
        r = httpx.post(f"{S}/api/studios/productions/{pid}/assets", headers=H(tok),
                       data={"kind": kind, "tool": tool, "character_ids": chars, "location_ids": locs, "name": name},
                       files={"file": (Path(path).name, f)}, timeout=120)
    r.raise_for_status()
    return r.json()


SCRIPT = """EXT. HARBOUR - DAWN

Fog rolls over the docks. KAI watches the black water.

KAI
It's too quiet.

MIRA
(quietly)
Then we wait.

The sea explodes. TITAN rises and roars over the cranes.

INT. CONTROL ROOM - NIGHT

MIRA slams the console.

MIRA
Evacuate the harbour. Now!

KAI
I'm going out there.
"""


def wait_live(tok, title_id, profile, timeout=240):
    end = time.time() + timeout
    while time.time() < end:
        r = httpx.get(f"{V}/api/catalog/browse", headers=H(tok, profile), timeout=60)
        if any(t["id"] == title_id for t in r.json()):
            return True
        time.sleep(3)
    return False


def studio_film(stok, title, fmt, rating, kinds_titan=True, n_shots_clip=1.5):
    r = httpx.post(f"{S}/api/studios/productions", headers=H(stok),
                   json={"title": title, "format": fmt, "idea": "harbour titan", "planned_rating": rating,
                         "runtime_format": "short_film"})
    r.raise_for_status()
    p = r.json()
    uid = p["universe_id"]
    chars = {}
    for name, kind in (("KAI", "human"), ("MIRA", "human"), ("TITAN", "kaiju")):
        c = httpx.post(f"{S}/api/studios/universes/{uid}/characters", headers=H(stok),
                       json={"name": name, "appearance": {"kind": kind, "description": f"{name} reference"},
                             "voice": {"voice_id": f"v_{name.lower()}"}}).json()
        chars[name] = c["id"]
    loc = httpx.post(f"{S}/api/studios/universes/{uid}/locations", headers=H(stok),
                     json={"name": "HARBOUR", "lighting": {"style": "dawn fog"}}).json()
    loc2 = httpx.post(f"{S}/api/studios/universes/{uid}/locations", headers=H(stok),
                      json={"name": "CONTROL ROOM", "lighting": {"style": "low-key practicals"}}).json()
    u = httpx.post(f"{S}/api/studios/productions/{p['id']}/units", headers=H(stok),
                   json={"title": title, "script_text": SCRIPT}).json()
    return p, u, chars, (loc, loc2)


def main():
    # ------------------------------------------------------------------ product separation
    sp = httpx.get(f"{S}/api/product").json()
    vp = httpx.get(f"{V}/api/product").json()
    if ONE_SITE:
        # One site: both products are served from one address, and CreatorOne Studios is its own section of it.
        check("one site serves both products", sp["product"] == "all" and S == V, sp)
        check("site has the FlixSyncTV catalog", httpx.get(f"{V}/api/catalog/info").status_code == 200)
        check("site has the CreatorOne Studios section", httpx.get(f"{S}/api/studios/info").status_code == 200)
    else:
        check("studios process reports CreatorOne Studios", sp["product"] == "studios", sp)
        check("viewer process reports FlixSyncTV", vp["product"] == "viewer", vp)
        check("studios serves no viewer catalog", httpx.get(f"{S}/api/catalog/info").status_code == 404)
        check("studios serves no viewer VOD list", httpx.get(f"{S}/api/vod/content").status_code == 404)
        check("studios serves no live TV", httpx.get(f"{S}/api/iptv/channels").status_code == 404)
        check("viewer serves no studio tools", httpx.get(f"{V}/api/studios/info").status_code == 404)
        check("viewer serves no Story Intelligence", httpx.post(f"{V}/api/script-intel/analyze", json={"script": "x"}).status_code == 404)
        check("viewer serves no legacy creator projects", httpx.get(f"{V}/api/creator/projects").status_code == 404)

    stok, sid = reg(S, "creator@example.com", "creator")
    # ------------------------------------------------------------------ plan gates (Dec 24 2026)
    SDB = mongo[os.environ.get("STUDIO_DB") or os.environ["VIEWER_DB"]]
    pub = {"destination": "cinema", "title": "T", "synopsis": "S", "genre": "Kaiju", "rating": "PG-13", "poster_asset_id": "x"}
    g = httpx.post(f"{S}/api/studios/productions/nope/season-plan", headers=H(stok))
    check("plan gate: free Basic creator can't use Season Maker (403, needs Pro)",
          g.status_code == 403 and g.json()["detail"].get("needed_plan") == "Pro", g.text)
    g = httpx.post(f"{S}/api/studios/productions/nope/publish/prepare", headers=H(stok), json=pub)
    check("plan gate: Basic can't publish to FlixSyncTV (403)", g.status_code == 403, g.text)
    SDB.users.update_one({"id": sid}, {"$set": {"creator_tier": "pro"}})
    g = httpx.post(f"{S}/api/studios/productions/nope/publish/prepare", headers=H(stok), json={**pub, "destination": "cineverse"})
    check("plan gate: Pro can't publish to CineVerse (403, needs Premium)",
          g.status_code == 403 and g.json()["detail"].get("needed_plan") == "Premium", g.text)
    g = httpx.post(f"{S}/api/studios/productions/nope/publish/prepare", headers=H(stok), json=pub)
    check("plan gate: Pro passes the FlixSyncTV publishing gate", g.status_code != 403, g.text)
    SDB.users.update_one({"id": sid}, {"$set": {"creator_tier": "premium"}})   # the rest of the run is a Premium creator
    # ------------------------------------------------------------------ IDEA -> STORY -> DIRECTOR
    p, u, chars, locs = studio_film(stok, "Harbour Titan", "film", "PG-13")
    pid, uid_ = p["id"], u["id"]
    st = httpx.post(f"{S}/api/studios/productions/{pid}/units/{uid_}/story", headers=H(stok)).json()
    check("story intelligence: 2 scenes", st["scene_count"] == 2, st.get("scene_count"))
    check("story intelligence: speakers KAI and MIRA only", sorted(c["name"] for c in st["characters"]) == ["KAI", "MIRA"])
    dp = httpx.post(f"{S}/api/studios/productions/{pid}/units/{uid_}/direct", headers=H(stok), json={"profile": "kaiju"}).json()
    check("director AI planned shots", dp["shot_count"] >= 6, dp.get("shot_count"))
    check("director AI checks ran", dp["checks_total"] == 24, f"{dp.get('checks_passed')}/{dp.get('checks_total')}")
    full = httpx.get(f"{S}/api/studios/productions/{pid}/units/{uid_}/director-plan", headers=H(stok)).json()
    shots = [s for sc in full["scenes"] for s in sc["shots"]]
    titan_shot = [s for s in shots if "TITAN" in (s.get("subjects") or [])]
    check("director AI framed the TITAN shot", bool(titan_shot))
    check("every shot has lens, move and lighting",
          all(s["lens"]["focal_mm"] and s["camera"]["move"] and s["lighting"] for s in shots))
    cont_issues = dp["continuity_issues"]
    check("continuity: flags missing reference images before PictureMe", any(i["kind"] == "no_reference" for i in cont_issues))
    # ------------------------------------------------------------------ PICTUREME (references + poster)
    vr0 = httpx.get(f"{S}/api/studios/productions/{pid}/visual-readiness", headers=H(stok)).json()
    check("visual readiness lists missing refs", set(vr0["characters_missing_refs"]) >= {"KAI", "MIRA"})
    for name, cid in chars.items():
        up(stok, pid, image(FIX / f"{name}.jpg", (40, 40, 120), name), "image", "pictureme", chars=cid)
    for lc in locs:
        up(stok, pid, image(FIX / f"{lc['name'].replace(' ', '_')}.jpg", (20, 80, 60), lc["name"]), "image", "pictureme", locs=lc["id"])
    poster = up(stok, pid, image(FIX / "poster.jpg", (120, 20, 120), "HARBOUR TITAN"), "poster", "pictureme")
    vr = httpx.get(f"{S}/api/studios/productions/{pid}/visual-readiness", headers=H(stok)).json()
    check("visual readiness ready after references", vr["ready"], vr)
    cs = httpx.post(f"{S}/api/studios/universes/{p['universe_id']}/check-scene", headers=H(stok),
                    json={"id": "x", "characters": [{"id": chars["KAI"], "voice_id": "v_wrong"}]}).json()
    check("continuity: catches a voice swap", any(i["kind"] == "voice" for i in cs["issues"]))
    httpx.post(f"{S}/api/studios/universes/{p['universe_id']}/history", headers=H(stok),
               json={"entity": "character", "entity_id": chars["MIRA"], "event": "falls in the final battle", "status": "deceased"})
    cs2 = httpx.post(f"{S}/api/studios/universes/{p['universe_id']}/check-scene", headers=H(stok),
                     json={"id": "seq1", "characters": [{"id": chars["MIRA"]}]}).json()
    check("continuity: sequel scene with a deceased character is flagged", any(i["kind"] == "status" for i in cs2["issues"]))
    httpx.put(f"{S}/api/studios/universes/{p['universe_id']}/characters/{chars['MIRA']}", headers=H(stok), json={"status": "active"})
    vers = httpx.get(f"{S}/api/studios/universes/{p['universe_id']}/characters/{chars['MIRA']}/versions", headers=H(stok)).json()
    check("character edits are versioned", len(vers) >= 1)
    # ------------------------------------------------------------------ GENERATION (stand-in clips)
    q = httpx.post(f"{S}/api/studios/productions/{pid}/units/{uid_}/generation", headers=H(stok)).json()
    check("generation jobs queued per shot", q["queued"] == len(shots), q)
    job = httpx.get(f"{S}/api/studios/worker/next-job", params={"engine": "creatorone"}, headers={"X-Worker-Token": WORKER_TOKEN}).json()["job"]
    check("AI worker can claim a job with continuity pack", job and job["continuity"]["schema"] == "creatorone.continuity_pack/1"
          and any(c.get("references") for c in job["continuity"]["characters"]))
    check("worker endpoint refuses without token",
          httpx.get(f"{S}/api/studios/worker/next-job", params={"engine": "creatorone"}).status_code == 403)
    colors = ["red", "blue", "green", "yellow", "purple", "orange", "cyan", "white", "pink", "gray"]
    for i, s in enumerate(shots):
        c = clip(FIX / f"shot_{i}.mp4", 1.5, colors[i % len(colors)], 300 + 40 * i)
        a = up(stok, pid, c, "video", "creatorone", name=s["shot_id"])
        httpx.post(f"{S}/api/studios/productions/{pid}/units/{uid_}/clips", headers=H(stok),
                   json={"shot_id": s["shot_id"], "asset_id": a["id"]}).raise_for_status()
    music = up(stok, pid, tone(FIX / "music.m4a"), "audio", "upload")
    t1 = time.time()
    fc = httpx.post(f"{S}/api/studios/productions/{pid}/units/{uid_}/final-cut", headers=H(stok),
                    json={"music_asset_id": music["id"], "trailer_seconds": 6}, timeout=600).json()
    expected = 1.5 * len(shots)
    check("EasyEdit final cut runtime matches the shots", abs(fc["runtime_s"] - expected) < 0.5,
          f"{fc.get('runtime_s')} vs {expected}")
    check("EasyEdit made subtitles from the dialogue", fc["subtitle_cues"] == 4, fc.get("subtitle_cues"))
    check("EasyEdit made a trailer", 0 < fc["trailer_runtime_s"] <= 6.5, fc.get("trailer_runtime_s"))
    cut_secs = round(time.time() - t1, 1)
    prod = httpx.get(f"{S}/api/studios/productions/{pid}", headers=H(stok)).json()
    stages = {k: v["status"] for k, v in prod["stages"].items()}
    check("workflow stages done through EasyEdit",
          all(stages[k] == "done" for k in ("idea", "story_intelligence", "moviemaker", "pictureme", "generation", "easyedit"))
          and stages["seasonmaker"] == "skipped" and stages["panelverse_creator"] == "skipped", stages)
    # ------------------------------------------------------------------ PUBLISH validation
    base = {"unit_ids": [uid_], "title": "Harbour Titan", "synopsis": "A titan rises from the harbour.",
            "genre": "kaiju", "poster_asset_id": poster["id"], "category": "Live Action AI",
            "credits": "Directed by Jamee Barren"}
    bad1 = httpx.post(f"{S}/api/studios/productions/{pid}/publish/prepare", headers=H(stok),
                      json={**base, "destination": "after_dark", "rating": "PG-13", "section": "midnight_cinema"})
    check("publish refuses a PG-13 title to After Dark", bad1.status_code == 422, bad1.text[:120])
    bad2 = httpx.post(f"{S}/api/studios/productions/{pid}/publish/prepare", headers=H(stok),
                      json={**base, "destination": "cinema", "rating": "NC-17"})
    check("publish refuses an 18+ title outside After Dark", bad2.status_code == 422, bad2.text[:120])
    bad3 = httpx.post(f"{S}/api/studios/productions/{pid}/publish/prepare", headers=H(stok),
                      json={**base, "destination": "panelverse", "rating": "PG-13"})
    check("publish refuses a film to PanelVerse", bad3.status_code == 422)
    pk = httpx.post(f"{S}/api/studios/productions/{pid}/publish/prepare", headers=H(stok),
                    json={**base, "destination": "cinema", "rating": "PG-13"}).json()
    check("package prepared with signed media links", "/api/studios/media/fetch?" in pk["units"][0]["video"]["url"] and "sig=" in pk["units"][0]["video"]["url"])
    raw = json.dumps({**pk, "package_id": "pkg_forged"}).encode()
    forged = httpx.post(f"{V}/api/distribution/ingest", content=raw,
                        headers={"X-C1-Timestamp": str(int(time.time())), "X-C1-Signature": "00" * 32})
    check("FlixSyncTV rejects an unsigned/forged package", forged.status_code == 401)
    sub = httpx.post(f"{S}/api/studios/publish/{pk['package_id']}/submit", headers=H(stok), timeout=60).json()
    check("FlixSyncTV received the package for review", sub["status"] == "pending_review", sub)
    # ------------------------------------------------------------------ FlixSyncTV review
    atok, aid = reg(V, "admin@example.com", "viewer")
    VDB.users.update_one({"id": aid}, {"$set": {"role": "admin"}})
    vtok, vid = reg(V, "viewer@example.com", "viewer")
    check("viewer account cannot see the review queue",
          httpx.get(f"{V}/api/distribution/review", headers=H(vtok)).status_code == 403)
    qq = httpx.get(f"{V}/api/distribution/review", headers=H(atok)).json()
    check("admin review queue shows the submission", any(x["package_id"] == pk["package_id"] for x in qq))
    low = httpx.post(f"{V}/api/distribution/review/{pk['package_id']}/approve", headers=H(atok), json={"rating_override": "PG"})
    check("reviewer cannot lower a rating", low.status_code == 400)
    t2 = time.time()
    ap = httpx.post(f"{V}/api/distribution/review/{pk['package_id']}/approve", headers=H(atok), json={"note": "ok"}, timeout=600).json()
    check("approved and media imported", ap["status"] in ("approved", "processing", "live"), ap)
    title_id = ap["title_id"]
    # profiles
    adult = httpx.post(f"{V}/api/profiles", headers=H(vtok), json={"profile_name": "Me"}).json()["id"]
    kids = httpx.post(f"{V}/api/profiles", headers=H(vtok), json={"profile_name": "Kid", "is_kids_mode": True}).json()["id"]
    live = wait_live(vtok, title_id, adult)
    check("title goes live on FlixSync Cinema after HLS conversion", live, f"{round(time.time() - t2, 1)} s")
    hls_secs = round(time.time() - t2, 1)
    cin = httpx.get(f"{V}/api/catalog/browse", params={"destination": "cinema"}, headers=H(vtok, adult)).json()
    check("adult profile sees the PG-13 title in Cinema", any(t["id"] == title_id for t in cin))
    kc = httpx.get(f"{V}/api/catalog/browse", params={"destination": "cinema"}, headers=H(vtok, kids)).json()
    check("kids profile does not see the PG-13 title", not any(t["id"] == title_id for t in kc))
    nc = httpx.get(f"{V}/api/catalog/browse", params={"destination": "cinema"}, headers=H(vtok)).json()
    check("no profile chosen = most restricted (PG-13 hidden)", not any(t["id"] == title_id for t in nc))
    pl = httpx.post(f"{V}/api/catalog/titles/{title_id}/play", headers=H(vtok, adult), json={"unit": 0}).json()
    m = httpx.get(f"{V}{pl['hls_url']}")
    check("playback: master playlist served through the token", m.status_code == 200 and "#EXTM3U" in m.text)
    rend = [ln for ln in m.text.splitlines() if ln and not ln.startswith("#")][0]
    rp = httpx.get(f"{V}/api/catalog/stream/{pl['token']}/{rend}")
    seg = [ln for ln in rp.text.splitlines() if ln and not ln.startswith("#")][0]
    sg = httpx.get(f"{V}/api/catalog/stream/{pl['token']}/{Path(rend).parent}/{seg}")
    check("playback: rendition + segment served", rp.status_code == 200 and sg.status_code == 200 and len(sg.content) > 1000)
    subs = httpx.get(f"{V}{pl['subtitles_url']}")
    check("playback: subtitles served", subs.status_code == 200 and "Evacuate the harbour" in subs.text)
    job_id = VDB.fs_titles.find_one({"id": title_id})["units"][0]["job_id"]
    direct = httpx.get(f"{V}/api/vod-media/hls/{job_id}/master.m3u8", headers=H(vtok))
    check("published titles can't be played around the gate (direct VOD URL refused)", direct.status_code == 404)
    kp = httpx.post(f"{V}/api/catalog/titles/{title_id}/play", headers=H(vtok, kids), json={"unit": 0})
    check("kids profile cannot get a play token for PG-13", kp.status_code in (403, 404))
    other_tok, _ = reg(V, "other@example.com", "viewer")
    xp = httpx.get(f"{V}/api/catalog/browse", headers=H(other_tok, adult))
    check("another account cannot use this account's profile", xp.status_code == 403)
    st_sync = httpx.get(f"{S}/api/studios/publish/{pk['package_id']}/status", headers=H(stok)).json()
    check("CreatorOne Studios sees the title live (status sync)", st_sync["status"] == "live", st_sync)
    prod = httpx.get(f"{S}/api/studios/productions/{pid}", headers=H(stok)).json()
    check("publish stage done in the studio", prod["stages"]["publish"]["status"] == "done")
    legacy_pg13 = VDB.cineverse_content.count_documents({"title": "Harbour Titan"})
    check("PG-13 title kept out of the ungated legacy CineVerse store", legacy_pg13 == 0)
    cv = httpx.post(f"{V}/api/cineverse/publish", json={"title": "x", "video_url": "http://x", "genre": "kaiju"})
    check("legacy CineVerse publish now needs an admin", cv.status_code in (401, 403))

    # ------------------------------------------------------------------ After Dark title
    p2, u2, _, _ = studio_film(stok, "Night Blade", "anime_film", "18+")
    pid2, uid2 = p2["id"], u2["id"]
    httpx.post(f"{S}/api/studios/productions/{pid2}/units/{uid2}/story", headers=H(stok)).raise_for_status()
    httpx.post(f"{S}/api/studios/productions/{pid2}/units/{uid2}/direct", headers=H(stok), json={}).raise_for_status()
    shots2 = [s for sc in httpx.get(f"{S}/api/studios/productions/{pid2}/units/{uid2}/director-plan", headers=H(stok)).json()["scenes"] for s in sc["shots"]]
    check("anime production directed with the anime profile", all(True for _ in shots2) and
          httpx.get(f"{S}/api/studios/productions/{pid2}/units/{uid2}/director-plan", headers=H(stok)).json()["profile"] == "pure_anime")
    for i, s in enumerate(shots2):
        a = up(stok, pid2, clip(FIX / f"ad_{i}.mp4", 1.0, "purple", 500), "video", "omnianime")
        httpx.post(f"{S}/api/studios/productions/{pid2}/units/{uid2}/clips", headers=H(stok), json={"shot_id": s["shot_id"], "asset_id": a["id"]})
    httpx.post(f"{S}/api/studios/productions/{pid2}/units/{uid2}/final-cut", headers=H(stok), json={"trailer_seconds": 5}, timeout=600).raise_for_status()
    poster2 = up(stok, pid2, image(FIX / "poster2.jpg", (10, 10, 40), "NIGHT BLADE"), "poster")
    pk2 = httpx.post(f"{S}/api/studios/productions/{pid2}/publish/prepare", headers=H(stok),
                     json={"unit_ids": [uid2], "destination": "after_dark", "section": "adult_anime", "rating": "18+",
                           "title": "Night Blade", "synopsis": "Revenge anime.", "genre": "anime",
                           "poster_asset_id": poster2["id"], "category": "2D & Anime Animation"}).json()
    httpx.post(f"{S}/api/studios/publish/{pk2['package_id']}/submit", headers=H(stok)).raise_for_status()
    ap2 = httpx.post(f"{V}/api/distribution/review/{pk2['package_id']}/approve", headers=H(atok), json={}, timeout=600).json()
    ad_id = ap2["title_id"]
    # wait until processing finished (check from the database since nobody can see it yet)
    for _ in range(80):
        st2 = httpx.get(f"{S}/api/studios/publish/{pk2['package_id']}/status", headers=H(stok)).json()
        if st2["status"] == "live":
            break
        time.sleep(3)
    check("After Dark title live (processing finished)", st2["status"] == "live", st2)

    def sees(tok, prof, ad=None):
        r = httpx.get(f"{V}/api/catalog/browse", params={"destination": "after_dark"}, headers=H(tok, prof, ad))
        return r.status_code == 200 and any(t["id"] == ad_id for t in r.json())

    def can_play(tok, prof, ad=None):
        return httpx.post(f"{V}/api/catalog/titles/{ad_id}/play", headers=H(tok, prof, ad), json={"unit": 0}).status_code == 200

    check("AD: account with no age on file can't see or play", not sees(vtok, adult) and not can_play(vtok, adult))
    dests = [d["key"] for d in httpx.get(f"{V}/api/catalog/destinations", headers=H(vtok, adult)).json()]
    check("AD: After Dark not listed in destinations before clearance", "after_dark" not in dests and "cineverse" in dests)
    # minor account
    mtok, mid = reg(V, "teen@example.com", "viewer")
    mprof = httpx.post(f"{V}/api/profiles", headers=H(mtok), json={"profile_name": "Teen"}).json()["id"]
    minor_dob = (datetime.now(timezone.utc) - timedelta(days=365 * 16)).strftime("%Y-%m-%d")
    md = httpx.post(f"{V}/api/viewer-safety/age/declare", headers=H(mtok), json={"date_of_birth": minor_dob}).json()
    check("AD: under-18 declaration locks the account as minor", md["status"] == "minor")
    re_dec = httpx.post(f"{V}/api/viewer-safety/age/declare", headers=H(mtok), json={"date_of_birth": "1980-01-01"})
    check("AD: a minor can't re-declare an adult birth date", re_dec.status_code == 403)
    av = httpx.post(f"{V}/api/viewer-safety/admin/age/{mid}", headers=H(atok), json={"approve": True, "method": "id_check"})
    check("AD: an admin can't verify a declared minor as adult", av.status_code == 409)
    httpx.post(f"{V}/api/viewer-safety/parental-pin", headers=H(mtok), json={"new_pin": "4321"})
    en = httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(mtok, mprof), json={"pin": "4321", "after_dark_enabled": True})
    check("AD: a minor account can't turn After Dark on", en.status_code == 403)
    check("AD: minor account never sees After Dark", not sees(mtok, mprof) and not can_play(mtok, mprof))
    # adult account, step by step
    dd = httpx.post(f"{V}/api/viewer-safety/age/declare", headers=H(vtok), json={"date_of_birth": "1990-05-04"}).json()
    check("AD: adult self-declaration is not enough on its own", dd["status"] == "self_declared" and not dd["cleared_for_adult"])
    httpx.post(f"{V}/api/viewer-safety/parental-pin", headers=H(vtok), json={"new_pin": "2468"})
    e1 = httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(vtok, adult), json={"pin": "2468", "after_dark_enabled": True})
    check("AD: profile can't be cleared before ID verification", e1.status_code == 403 and "age_not_verified" in e1.text)
    httpx.post(f"{V}/api/viewer-safety/admin/age/{vid}", headers=H(atok), json={"approve": True, "method": "manual_id_review"}).raise_for_status()
    wrong = httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(vtok, adult), json={"pin": "0000", "after_dark_enabled": True})
    check("AD: wrong parental PIN refused", wrong.status_code == 403)
    e2 = httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(vtok, adult), json={"pin": "2468", "after_dark_enabled": True})
    check("AD: verified owner + PIN clears the adult profile", e2.status_code == 200 and e2.json()["after_dark_enabled"])
    ek = httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(vtok, kids), json={"pin": "2468", "after_dark_enabled": True})
    check("AD: kids profile can never be cleared", ek.status_code == 403)
    check("AD: cleared profile sees the title but it stays locked", sees(vtok, adult) and not can_play(vtok, adult))
    dests = [d["key"] for d in httpx.get(f"{V}/api/catalog/destinations", headers=H(vtok, adult)).json()]
    check("AD: After Dark listed for the cleared profile", "after_dark" in dests)
    bad_unlock = httpx.post(f"{V}/api/after-dark/unlock", headers=H(vtok, adult), json={"pin": "1111"})
    check("AD: session unlock with wrong PIN refused", bad_unlock.status_code == 403)
    sess = httpx.post(f"{V}/api/after-dark/unlock", headers=H(vtok, adult), json={"pin": "2468"}).json()["session"]
    check("AD: unlocked session plays", can_play(vtok, adult, sess))
    check("AD: the session doesn't carry to the kids profile", not sees(vtok, kids, sess) and not can_play(vtok, kids, sess))
    check("AD: the session doesn't carry to another account", not can_play(other_tok, None, sess))
    check("AD: no-profile request still blocked", not sees(vtok, None, sess))
    check("AD: title not in the Cinema destination", not any(t["id"] == ad_id for t in httpx.get(
        f"{V}/api/catalog/browse", params={"destination": "cinema"}, headers=H(vtok, adult, sess)).json()))
    check("AD: adult title never placed in the public legacy stores",
          VDB.cineverse_content.count_documents({"title": "Night Blade"}) == 0)
    pub = httpx.get(f"{V}/api/catalog/public/{ad_id}/0/master.m3u8")
    check("AD: public media route refuses the adult title", pub.status_code == 404)
    hide = httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(vtok, adult), json={"pin": "2468", "show_after_dark": False})
    check("AD: owner can hide After Dark on a cleared profile", hide.status_code == 200 and not sees(vtok, adult, sess))
    httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(vtok, adult), json={"pin": "2468", "show_after_dark": True})
    off = httpx.put(f"{V}/api/viewer-safety/profile-controls", headers=H(vtok, adult), json={"pin": "2468", "after_dark_enabled": False})
    check("AD: turning After Dark off ends open sessions", off.status_code == 200 and not can_play(vtok, adult, sess))
    status = httpx.get(f"{V}/api/after-dark/status", headers=H(vtok, adult), params={"tz": "America/Chicago"}).json()
    check("AD: status reports the promotional window", status["window"]["window"] == "22:00-05:00")

    # ------------------------------------------------------------------ PanelVerse + Motion Stories (all ages)
    cr = httpx.post(f"{S}/api/studios/productions", headers=H(stok), json={"title": "Harbour Kids", "format": "comic"}).json()
    cu = httpx.post(f"{S}/api/studios/productions/{cr['id']}/units", headers=H(stok),
                    json={"title": "Chapter 1", "script_text": SCRIPT}).json()
    httpx.post(f"{S}/api/studios/productions/{cr['id']}/units/{cu['id']}/story", headers=H(stok)).raise_for_status()
    lay = httpx.post(f"{S}/api/studios/productions/{cr['id']}/units/{cu['id']}/panel-layout", headers=H(stok), json={"style": "webtoon"}).json()
    check("PanelVerse Creator: panel per shot with balloons from the script",
          len(lay["panels"]) >= 6 and any(pn["balloon"] == "It's too quiet." for pn in lay["panels"]))
    pids = [up(stok, cr["id"], image(FIX / f"panel{i}.jpg", (30 + 30 * i, 60, 90), f"panel {i}"), "panel", "panelverse")["id"] for i in range(3)]
    httpx.post(f"{S}/api/studios/productions/{cr['id']}/units/{cu['id']}/panels", headers=H(stok), json={"asset_ids": pids}).raise_for_status()
    narr = up(stok, cr["id"], tone(FIX / "narr.m4a", 12), "audio")
    ms = httpx.post(f"{S}/api/studios/productions/{cr['id']}/units/{cu['id']}/motion-story", headers=H(stok),
                    json={"narration_asset_id": narr["id"], "seconds_per_panel": 3}, timeout=600).json()
    check("comics-to-motion: 3 panels x 3 s motion story", abs(ms["runtime_s"] - 9.0) < 0.6, ms.get("runtime_s"))
    check("webtoon strip built", ms["strip_height"] > 3000, ms.get("strip_height"))
    cposter = up(stok, cr["id"], image(FIX / "cposter.jpg", (200, 120, 0), "HARBOUR KIDS"), "poster")
    common = {"unit_ids": [cu["id"]], "title": "Harbour Kids", "synopsis": "A friendly titan.", "genre": "animation",
              "rating": "G", "poster_asset_id": cposter["id"]}
    pk3 = httpx.post(f"{S}/api/studios/productions/{cr['id']}/publish/prepare", headers=H(stok), json={**common, "destination": "panelverse"}).json()
    pk4 = httpx.post(f"{S}/api/studios/productions/{cr['id']}/publish/prepare", headers=H(stok), json={**common, "destination": "motion_stories"}).json()
    for pkx in (pk3, pk4):
        httpx.post(f"{S}/api/studios/publish/{pkx['package_id']}/submit", headers=H(stok)).raise_for_status()
        httpx.post(f"{V}/api/distribution/review/{pkx['package_id']}/approve", headers=H(atok), json={}, timeout=600).raise_for_status()
    t3 = VDB.fs_titles.find_one({"package_id": pk3["package_id"]})["id"]
    t4 = VDB.fs_titles.find_one({"package_id": pk4["package_id"]})["id"]
    check("PanelVerse title visible to the kids profile", wait_live(vtok, t3, kids, 60))
    check("Motion Stories title visible to the kids profile", wait_live(vtok, t4, kids, 240))
    pp = httpx.post(f"{V}/api/catalog/titles/{t3}/play", headers=H(vtok, kids), json={"unit": 0}).json()
    pimg = httpx.get(f"{V}{pp['panels'][0]}")
    check("PanelVerse panels served through the reader token", pimg.status_code == 200 and len(pimg.content) > 1000)
    lib = VDB.panelverse_series.find_one({"title": "Harbour Kids"})
    check("all-ages comic also listed in the existing PanelVerse library", lib is not None and lib.get("chapter_count") == 1)

    # ------------------------------------------------------------------ CineVerse (all ages) + scheduling
    p5, u5, _, _ = studio_film(stok, "Aurora Pup", "film", "G")
    for step in ("story", "direct"):
        httpx.post(f"{S}/api/studios/productions/{p5['id']}/units/{u5['id']}/{step}", headers=H(stok), json={}).raise_for_status()
    sh5 = [s for sc in httpx.get(f"{S}/api/studios/productions/{p5['id']}/units/{u5['id']}/director-plan", headers=H(stok)).json()["scenes"] for s in sc["shots"]]
    for i, s in enumerate(sh5):
        a = up(stok, p5["id"], clip(FIX / f"g_{i}.mp4", 1.0, "green", 600), "video", "creatorone")
        httpx.post(f"{S}/api/studios/productions/{p5['id']}/units/{u5['id']}/clips", headers=H(stok), json={"shot_id": s["shot_id"], "asset_id": a["id"]})
    httpx.post(f"{S}/api/studios/productions/{p5['id']}/units/{u5['id']}/final-cut", headers=H(stok), json={"trailer_seconds": 5}, timeout=600).raise_for_status()
    po5 = up(stok, p5["id"], image(FIX / "p5.jpg", (0, 90, 200), "AURORA PUP"), "poster")
    pk5 = httpx.post(f"{S}/api/studios/productions/{p5['id']}/publish/prepare", headers=H(stok),
                     json={"unit_ids": [u5["id"]], "destination": "cineverse", "title": "Aurora Pup", "synopsis": "Family film.",
                           "genre": "animation", "rating": "G", "poster_asset_id": po5["id"]}).json()
    check("CineVerse destination routed to Aurora Theater", pk5["theater_slug"] == "aurora-theater", pk5.get("theater_slug"))
    future = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    pk6 = httpx.post(f"{S}/api/studios/productions/{p5['id']}/publish/prepare", headers=H(stok),
                     json={"unit_ids": [u5["id"]], "destination": "cinema", "title": "Aurora Pup (scheduled)", "synopsis": "Later.",
                           "genre": "animation", "rating": "G", "poster_asset_id": po5["id"], "release_at": future}).json()
    for pkx in (pk5, pk6):
        httpx.post(f"{S}/api/studios/publish/{pkx['package_id']}/submit", headers=H(stok)).raise_for_status()
        httpx.post(f"{V}/api/distribution/review/{pkx['package_id']}/approve", headers=H(atok), json={}, timeout=600).raise_for_status()
    t5 = VDB.fs_titles.find_one({"package_id": pk5["package_id"]})["id"]
    t6 = VDB.fs_titles.find_one({"package_id": pk6["package_id"]})["id"]
    check("CineVerse title live in Aurora Theater", wait_live(vtok, t5, kids, 240) and any(
        t["id"] == t5 for t in httpx.get(f"{V}/api/catalog/browse", params={"destination": "cineverse", "theater": "aurora-theater"}, headers=H(vtok, kids)).json()))
    time.sleep(3)
    httpx.get(f"{V}/api/catalog/browse", headers=H(vtok, kids))
    check("all-ages CineVerse title also placed in the existing Aurora Theater queue",
          VDB.cineverse_content.count_documents({"title": "Aurora Pup", "theater_slug": "aurora-theater"}) == 1)
    pubm = httpx.get(f"{V}/api/catalog/public/{t5}/0/master.m3u8")
    check("public theater playback works for the all-ages title", pubm.status_code == 200 and "#EXTM3U" in pubm.text)
    st6 = httpx.get(f"{S}/api/studios/publish/{pk6['package_id']}/status", headers=H(stok)).json()
    for _ in range(60):
        if st6["status"] == "scheduled":
            break
        time.sleep(3)
        st6 = httpx.get(f"{S}/api/studios/publish/{pk6['package_id']}/status", headers=H(stok)).json()
    check("future release is scheduled, not shown yet", st6["status"] == "scheduled" and not any(
        t["id"] == t6 for t in httpx.get(f"{V}/api/catalog/browse", headers=H(vtok, adult)).json()), st6.get("status"))

    # ------------------------------------------------------------------ SeasonMaker
    sr = httpx.post(f"{S}/api/studios/productions", headers=H(stok),
                    json={"title": "Harbour Watch", "format": "series", "runtime_format": "half_hour_episode"}).json()
    e1 = httpx.post(f"{S}/api/studios/productions/{sr['id']}/units", headers=H(stok), json={"title": "Pilot", "season": 1, "script_text": SCRIPT}).json()
    e2 = httpx.post(f"{S}/api/studios/productions/{sr['id']}/units", headers=H(stok),
                    json={"title": "Aftermath", "season": 1, "script_text": "INT. ROOM - DAY\n\nKAI sits.\n\nKAI\nWe rebuild.\n"}).json()
    for e in (e1, e2):
        httpx.post(f"{S}/api/studios/productions/{sr['id']}/units/{e['id']}/story", headers=H(stok)).raise_for_status()
    sp_ = httpx.post(f"{S}/api/studios/productions/{sr['id']}/season-plan", headers=H(stok)).json()
    check("SeasonMaker: 2 episodes with arcs", len(sp_["episodes"]) == 2 and "KAI" in sp_["character_arcs"]
          and len(sp_["character_arcs"]["KAI"]) == 2)
    check("SeasonMaker: flags short episodes against the 22 min standard", any("22 min" in f["what"] for f in sp_["flags"]))

    passed = sum(r["pass"] for r in RESULTS)
    summary = {"passed": passed, "total": len(RESULTS), "seconds": round(time.time() - T0, 1),
               "final_cut_seconds": cut_secs, "approve_to_live_seconds": hls_secs, "results": RESULTS}
    (WORK / "e2e_results.json").write_text(json.dumps(summary, indent=1))
    print(f"\n{passed}/{len(RESULTS)} checks passed in {summary['seconds']} s")
    sys.exit(0 if passed == len(RESULTS) else 1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # report where it stopped in CI annotations too
        import traceback
        tb = traceback.format_exc().strip().splitlines()
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title=e2e stopped::{type(exc).__name__}: {str(exc)[:300]} | {' / '.join(tb[-4:])[:600]}", flush=True)
        raise
