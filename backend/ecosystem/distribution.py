"""Distribution (FlixSyncTV side): ingest, review/approval, release scheduling, destinations and the gated catalog.

Flow: signed package from CreatorOne Studios -> fs_submissions (pending_review) -> an admin approves or rejects ->
on approval FlixSyncTV downloads its own copy of every file, turns videos into HLS with its own VOD engine, and
creates the catalog title -> the title shows on its destination once its media is ready and its release time has
passed. Every catalog read and every playback goes through viewer_safety.access_decision().

Collections (FlixSyncTV database): fs_submissions, fs_titles, fs_play_tokens.
Legacy public stores: approved titles rated for all ages (12 and under) are also listed in the existing CineVerse
theaters / PanelVerse library, which have no age gate. Anything rated higher stays in the gated catalog only.
"""
from __future__ import annotations

import asyncio
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

import httpx

from . import maturity, viewer_safety
from .common import clean, db, new_id, now_iso

DESTINATION_LABELS = {
    "cinema": "FlixSync Cinema", "series": "FlixSync Series", "panelverse": "FlixSync PanelVerse",
    "motion_stories": "FlixSync Motion Stories", "after_dark": "FlixSync After Dark", "cineverse": "CineVerse VR",
}
PUBLIC_MAX_AGE = maturity.KIDS_PROFILE_MAX_AGE
PLAY_TOKEN_MINUTES = 240


class DistributionError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def media_root() -> Path:
    p = Path(os.environ.get("DISTRIBUTION_MEDIA_ROOT", "/tmp/flixsynctv_distribution")).resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


def _validate_package(pkg: Dict) -> None:
    if pkg.get("schema") != "flixsync.publish_package/1":
        raise DistributionError("unknown package schema")
    d = pkg.get("destination")
    if d not in DESTINATION_LABELS:
        raise DistributionError("unknown destination")
    meta = pkg.get("metadata") or {}
    try:
        age = maturity.rating_age(meta.get("rating"))
    except ValueError as e:
        raise DistributionError(str(e))
    # the same rules as the studio side, checked again here: FlixSyncTV never trusts the sender for this
    if d == "after_dark" and age < maturity.ADULT_AGE:
        raise DistributionError("After Dark only takes titles rated 18+")
    if d != "after_dark" and age >= maturity.ADULT_AGE:
        raise DistributionError("18+ titles publish only to FlixSync After Dark")
    if d == "after_dark" and pkg.get("section") not in maturity.AFTER_DARK_SECTIONS:
        raise DistributionError("After Dark needs one of its four sections")
    if not pkg.get("units"):
        raise DistributionError("package has no units")


async def ingest(pkg: Dict) -> Dict:
    _validate_package(pkg)
    existing = clean(await db.fs_submissions.find_one({"package_id": pkg["package_id"]}))
    if existing:
        return _submission_view(existing)
    sub = {"package_id": pkg["package_id"], "status": "pending_review", "received_at": now_iso(),
           "package": pkg, "review": None, "title_id": None}
    await db.fs_submissions.insert_one(dict(sub))
    return _submission_view(sub)


def _submission_view(sub: Dict) -> Dict:
    pkg = sub["package"]
    return {"package_id": sub["package_id"], "status": sub["status"], "received_at": sub.get("received_at"),
            "title": pkg["metadata"].get("title"), "destination": pkg["destination"],
            "rating": pkg["metadata"].get("rating"), "review": sub.get("review"), "title_id": sub.get("title_id"),
            "release_at": pkg.get("release_at"), "error": sub.get("error")}


async def submission(package_id: str) -> Dict:
    sub = clean(await db.fs_submissions.find_one({"package_id": package_id}))
    if not sub:
        raise DistributionError("submission not found", 404)
    if sub.get("title_id"):
        t = clean(await db.fs_titles.find_one({"id": sub["title_id"]}))
        if t:
            sub["status"] = _title_state(t)
    return _submission_view(sub)


async def review_queue(status: str = "pending_review") -> List[Dict]:
    return [_submission_view(clean(s)) for s in await db.fs_submissions.find({"status": status}).sort("received_at", 1).to_list(500)]


async def review_detail(package_id: str) -> Dict:
    sub = clean(await db.fs_submissions.find_one({"package_id": package_id}))
    if not sub:
        raise DistributionError("submission not found", 404)
    return sub


async def reject(package_id: str, admin: Dict, reason: str) -> Dict:
    sub = await review_detail(package_id)
    if sub["status"] != "pending_review":
        raise DistributionError(f"submission is {sub['status']}", 409)
    review = {"decision": "rejected", "by": admin["id"], "at": now_iso(), "reason": reason[:1000]}
    await db.fs_submissions.update_one({"package_id": package_id}, {"$set": {"status": "rejected", "review": review}})
    return await submission(package_id)


async def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=600, follow_redirects=False) as cli:
        async with cli.stream("GET", url) as r:
            if r.status_code != 200:
                raise DistributionError(f"download failed ({r.status_code})", 502)
            with open(dest, "wb") as f:
                async for chunk in r.aiter_bytes(1024 * 1024):
                    f.write(chunk)
    return dest


def _ext(link: Dict, default: str) -> str:
    name = (link.get("name") or "") + " " + link.get("url", "").split("?")[0]
    m = re.search(r"\.(mp4|mov|mkv|webm|jpg|jpeg|png|webp|srt|vtt)\b", name, re.I)
    return "." + (m.group(1).lower() if m else default)


async def approve(package_id: str, admin: Dict, rating_override: Optional[str] = None, note: str = "") -> Dict:
    sub = await review_detail(package_id)
    if sub["status"] != "pending_review":
        raise DistributionError(f"submission is {sub['status']}", 409)
    pkg = sub["package"]
    rating = pkg["metadata"]["rating"]
    if rating_override:
        # a reviewer may make a rating stricter, never looser, and never move a title in or out of After Dark
        if maturity.rating_age(rating_override) < maturity.rating_age(rating):
            raise DistributionError("a reviewer can only raise a rating, not lower it")
        if (maturity.rating_age(rating_override) >= maturity.ADULT_AGE) != (pkg["destination"] == "after_dark"):
            raise DistributionError("that rating would move the title in or out of After Dark; reject and resubmit")
        rating = rating_override
    tid = new_id("ttl_")
    base = media_root() / tid
    from services.vod_media_service import get_vod_media_service
    vod = get_vod_media_service()
    units = []
    try:
        poster = await _download(pkg["poster"]["url"], base / f"poster{_ext(pkg['poster'], 'jpg')}") if pkg.get("poster") else None
        thumb = await _download(pkg["thumbnail"]["url"], base / f"thumb{_ext(pkg['thumbnail'], 'jpg')}") if pkg.get("thumbnail") else None
        trailer_job = None
        if pkg.get("trailer"):
            tp = await _download(pkg["trailer"]["url"], vod.uploads / f"{tid}_trailer{_ext(pkg['trailer'], 'mp4')}")
            trailer_job = vod.submit(str(tp), f"fs:{tid}:trailer").id
        for i, u in enumerate(pkg["units"]):
            entry = {"n": i, "unit_id": u["unit_id"], "kind": u["kind"], "season": u.get("season"),
                     "number": u["number"], "title": u["title"], "runtime_s": u.get("runtime_s"),
                     "job_id": None, "subtitles": None, "panels": []}
            if u.get("video"):
                vp = await _download(u["video"]["url"], vod.uploads / f"{tid}_u{i}{_ext(u['video'], 'mp4')}")
                entry["job_id"] = vod.submit(str(vp), f"fs:{tid}:{i}").id
            if u.get("subtitles"):
                sp = await _download(u["subtitles"]["url"], base / f"u{i}.srt")
                entry["subtitles"] = str(sp.relative_to(media_root()))
            for k, pl in enumerate(u.get("panels") or []):
                pp = await _download(pl["url"], base / f"u{i}_p{k:03d}{_ext(pl, 'jpg')}")
                entry["panels"].append(str(pp.relative_to(media_root())))
            units.append(entry)
    except (DistributionError, httpx.HTTPError, OSError) as e:
        await db.fs_submissions.update_one({"package_id": package_id},
                                           {"$set": {"error": f"media import failed: {e}"}})
        raise DistributionError(f"media import failed: {e}", 502)
    meta = pkg["metadata"]
    title = {
        "id": tid, "package_id": package_id, "studio_production_id": pkg["production_id"],
        "destination": pkg["destination"], "destination_label": DESTINATION_LABELS[pkg["destination"]],
        "section": pkg.get("section"), "theater_slug": pkg.get("theater_slug"), "format": pkg.get("format"),
        "title": meta["title"], "synopsis": meta.get("synopsis"), "genre": meta.get("genre"), "rating": rating,
        "rating_age": maturity.rating_age(rating), "adult": pkg["destination"] == "after_dark",
        "content_descriptors": meta.get("content_descriptors") or [], "category": meta.get("category"),
        "language": meta.get("language"), "credits": meta.get("credits"), "tags": meta.get("tags") or [],
        "creator": pkg.get("creator"), "release_at": pkg.get("release_at"),
        "poster": str(poster.relative_to(media_root())) if poster else None,
        "thumbnail": str(thumb.relative_to(media_root())) if thumb else None,
        "trailer_job_id": trailer_job, "units": units, "created_at": now_iso(), "legacy_listed": False,
    }
    await db.fs_titles.insert_one(dict(title))
    review = {"decision": "approved", "by": admin["id"], "at": now_iso(), "note": note[:1000],
              "rating_final": rating}
    await db.fs_submissions.update_one({"package_id": package_id},
                                       {"$set": {"status": "approved", "review": review, "title_id": tid}})
    return await submission(package_id)


# ----------------------------------------------------------------------------- state + legacy listing
def _job_status(job_id: Optional[str]) -> Optional[str]:
    if not job_id:
        return None
    from services.vod_media_service import get_vod_media_service
    j = get_vod_media_service().get(job_id)
    return j.status if j else "missing"


def _title_state(t: Dict) -> str:
    sts = [_job_status(u["job_id"]) for u in t["units"] if u.get("job_id")]
    if any(s in ("failed", "missing") for s in sts):
        return "media_failed"
    if any(s != "completed" for s in sts):
        return "processing"
    if t.get("release_at"):
        try:
            rel = datetime.fromisoformat(t["release_at"])
            if rel.tzinfo is None:
                rel = rel.replace(tzinfo=timezone.utc)
            if rel > datetime.now(timezone.utc):
                return "scheduled"
        except ValueError:
            pass
    return "live"


async def _list_public_copy(t: Dict) -> None:
    """All-ages titles also appear in the older public CineVerse theaters / PanelVerse library."""
    if t.get("legacy_listed") or t["rating_age"] > PUBLIC_MAX_AGE or t["adult"]:
        return
    if t["destination"] == "cineverse" and t["units"] and t["units"][0].get("job_id"):
        from services.cineverse_service import get_cineverse
        await get_cineverse().publish_to_theater(
            title=t["title"], description=t.get("synopsis") or "",
            video_url=f"/api/catalog/public/{t['id']}/0/master.m3u8", genre=t.get("genre"),
            duration_seconds=int(t["units"][0].get("runtime_s") or 60),
            poster_url=f"/api/catalog/public/{t['id']}/poster" if t.get("poster") else None)
    elif t["destination"] == "panelverse":
        from services.panelverse_library_service import get_library
        lib = get_library()
        slug = re.sub(r"[^a-z0-9]+", "-", t["title"].lower()).strip("-")[:60] or t["id"]
        s = await lib.publish_series(slug=slug, title=t["title"], description=t.get("synopsis") or "",
                                     panel_style="webtoon", author=(t.get("creator") or {}).get("display_name") or "Creator")
        for i, u in enumerate(t["units"]):
            await lib.add_chapter(series_id=s["id"], title=u["title"], panel_style="webtoon",
                                  panels=[{"png_url": f"/api/catalog/public/{t['id']}/panel/{i}/{k}"}
                                          for k in range(len(u["panels"]))])
    else:
        return
    await db.fs_titles.update_one({"id": t["id"]}, {"$set": {"legacy_listed": True}})


async def refresh_states() -> List[Dict]:
    out = []
    for t in [clean(x) for x in await db.fs_titles.find({}).to_list(5000)]:
        st = _title_state(t)
        if st == "live":
            await _list_public_copy(t)
        out.append({"id": t["id"], "state": st})
    return out


# ----------------------------------------------------------------------------- viewer catalog
def _card(t: Dict, decision: Dict) -> Dict:
    return {"id": t["id"], "title": t["title"], "synopsis": t.get("synopsis"), "genre": t.get("genre"),
            "rating": t["rating"], "destination": t["destination"], "section": t.get("section"),
            "theater_slug": t.get("theater_slug"), "category": t.get("category"), "creator": t.get("creator"),
            "poster_url": f"/api/catalog/titles/{t['id']}/poster" if t.get("poster") else None,
            "has_trailer": bool(t.get("trailer_job_id")),
            "units": [{"n": u["n"], "kind": u["kind"], "season": u.get("season"), "number": u["number"],
                       "title": u["title"], "runtime_s": u.get("runtime_s"), "panels": len(u.get("panels") or [])}
                      for u in t["units"]],
            "playable": decision["allowed"], "locked_reason": None if decision["allowed"] else decision.get("reason")}


async def browse(user: Dict, profile: Optional[Dict], ad_session: Optional[str], destination: Optional[str] = None,
                 section: Optional[str] = None, theater: Optional[str] = None) -> List[Dict]:
    q: Dict = {}
    if destination:
        q["destination"] = destination
    if section:
        q["section"] = section
    if theater:
        q["theater_slug"] = theater
    out = []
    for t in [clean(x) for x in await db.fs_titles.find(q).sort("created_at", -1).to_list(2000)]:
        if _title_state(t) != "live":
            continue
        dec = await viewer_safety.access_decision(user, profile, t, ad_session)
        if not dec["visible"]:
            continue
        out.append(_card(t, dec))
    return out


async def destinations(user: Dict, profile: Optional[Dict]) -> List[Dict]:
    ctl = await viewer_safety.profile_controls(profile)
    cleared = ctl["after_dark_enabled"] and ctl["show_after_dark"] and viewer_safety.account_cleared(
        await viewer_safety.age_status(user["id"]))
    from services.cineverse_service import THEATER_CATALOG as THEATERS  # the 10 theater identities
    out = []
    for key, label in DESTINATION_LABELS.items():
        if key == "after_dark" and not cleared:
            continue
        d = {"key": key, "label": label}
        if key == "after_dark":
            d["sections"] = [{"key": k, "label": v} for k, v in maturity.AFTER_DARK_SECTIONS.items()]
        if key == "cineverse":
            d["theaters"] = [{"slug": t["slug"], "name": t["name"], "genre": t["genre"]} for t in THEATERS]
        out.append(d)
    return out


async def get_title(user: Dict, profile: Optional[Dict], ad_session: Optional[str], title_id: str) -> Dict:
    t = clean(await db.fs_titles.find_one({"id": title_id}))
    if not t or _title_state(t) != "live":
        raise DistributionError("not found", 404)
    dec = await viewer_safety.access_decision(user, profile, t, ad_session)
    if not dec["visible"]:
        raise DistributionError("not found", 404)  # hidden titles look the same as missing ones
    return _card(t, dec)


async def play(user: Dict, profile: Optional[Dict], ad_session: Optional[str], title_id: str, unit: int = 0,
               trailer: bool = False) -> Dict:
    t = clean(await db.fs_titles.find_one({"id": title_id}))
    if not t or _title_state(t) != "live":
        raise DistributionError("not found", 404)
    dec = await viewer_safety.access_decision(user, profile, t, ad_session)
    if not dec["allowed"]:
        raise DistributionError(dec.get("reason") or "not allowed", 403 if dec["visible"] else 404)
    if trailer:
        job = t.get("trailer_job_id")
    else:
        if unit < 0 or unit >= len(t["units"]):
            raise DistributionError("no such episode", 404)
        job = t["units"][unit].get("job_id")
    token = secrets.token_urlsafe(24)
    exp = datetime.now(timezone.utc) + timedelta(minutes=PLAY_TOKEN_MINUTES)
    await db.fs_play_tokens.insert_one({"token": token, "title_id": title_id, "unit": unit, "trailer": trailer,
                                        "job_id": job, "user_id": user["id"],
                                        "profile_id": (profile or {}).get("id"), "expires_at": exp.isoformat()})
    res = {"token": token, "expires_at": exp.isoformat()}
    if job:
        res["hls_url"] = f"/api/catalog/stream/{token}/master.m3u8"
    u = t["units"][unit] if not trailer else None
    if u and u.get("subtitles"):
        res["subtitles_url"] = f"/api/catalog/stream/{token}/subtitles.srt"
    if u and u.get("panels"):
        res["panels"] = [f"/api/catalog/stream/{token}/panel/{k}" for k in range(len(u["panels"]))]
    return res


async def resolve_stream(token: str) -> Dict:
    doc = clean(await db.fs_play_tokens.find_one({"token": token}))
    if not doc or datetime.fromisoformat(doc["expires_at"]) < datetime.now(timezone.utc):
        raise DistributionError("not found", 404)
    t = clean(await db.fs_titles.find_one({"id": doc["title_id"]}))
    if not t:
        raise DistributionError("not found", 404)
    return {"token": doc, "title": t}


def safe_media(rel: str) -> Path:
    root = media_root()
    p = (root / rel).resolve()
    if root not in p.parents or not p.is_file():
        raise DistributionError("not found", 404)
    return p
