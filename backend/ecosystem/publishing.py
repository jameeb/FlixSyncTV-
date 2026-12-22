"""Publishing (CreatorOne Studios side): prepare a production for FlixSyncTV and hand it over.

A publish package is the only thing that crosses from CreatorOne Studios to FlixSyncTV. It carries metadata,
classification, release schedule, the destination, and signed one-hour download links for the media. FlixSyncTV
downloads its own copy of every file, so after approval it no longer depends on the studio.

Collection (CreatorOne Studios database): c1s_publish_packages.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urlencode

import httpx

from . import maturity, signing, universe
from .common import clean, db, new_id, now_iso
from .production import FORMATS, ProductionError, _set_stage, get as get_production

DESTINATIONS = {
    "cinema": {"label": "FlixSync Cinema", "formats": {"film", "anime_film", "vr_film"}, "needs": "video"},
    "series": {"label": "FlixSync Series", "formats": {"series", "anime_series", "reality_series"}, "needs": "video"},
    "panelverse": {"label": "FlixSync PanelVerse", "formats": {"comic", "webtoon", "motion_story"}, "needs": "panels"},
    "motion_stories": {"label": "FlixSync Motion Stories", "formats": {"motion_story", "comic", "webtoon"},
                       "needs": "video"},
    "after_dark": {"label": "FlixSync After Dark", "formats": {"film", "anime_film", "series", "anime_series"},
                   "needs": "video"},
    "cineverse": {"label": "CineVerse VR", "formats": {"film", "anime_film", "vr_film"}, "needs": "video"},
}
CATEGORIES = ["3D AI Animation", "Live Action AI", "AI Generated", "3D Animation", "2D & Anime Animation"]
CINEVERSE_THEATERS = ["titan-arena", "velocity-theater", "dreamscape-cinema", "velvet-stage", "shadow-hall",
                      "laugh-lounge", "aurora-theater", "indie-loft", "insight-theater", "prestige-cinema"]


def _studio_url() -> str:
    return os.environ.get("STUDIO_PUBLIC_URL", "http://localhost:8001").rstrip("/")


def _ingest_url() -> str:
    u = os.environ.get("FLIXSYNC_INGEST_URL", "").rstrip("/")
    if not u:
        raise ProductionError("FLIXSYNC_INGEST_URL is not set on this CreatorOne Studios deployment", 503)
    return u


def _media_link(asset: Optional[Dict]) -> Optional[Dict]:
    if not asset:
        return None
    url = asset["url"]
    if url.startswith("studio-media://"):
        rel = url[len("studio-media://"):]
        s = signing.sign_path(rel, ttl=int(os.environ.get("PUBLISH_LINK_TTL", "86400")))
        return {"asset_id": asset["id"], "kind": asset["kind"], "name": asset.get("name"),
                "url": f"{_studio_url()}/api/studios/media/fetch?{urlencode(s)}"}
    if url.startswith("https://") or url.startswith("http://"):
        return {"asset_id": asset["id"], "kind": asset["kind"], "name": asset.get("name"), "url": url}
    raise ProductionError(f"asset {asset['id']} has no downloadable location")


def validate(p: Dict, destination: str, meta: Dict, units: List[Dict], assets: Dict[str, Dict]) -> List[str]:
    errs = []
    d = DESTINATIONS.get(destination)
    if d is None:
        return [f"destination must be one of {sorted(DESTINATIONS)}"]
    if p["format"] not in d["formats"]:
        errs.append(f"{d['label']} does not take a {p['format']} production")
    try:
        age = maturity.rating_age(meta.get("rating"))
    except ValueError as e:
        errs.append(str(e))
        age = None
    if not meta.get("rating"):
        errs.append("a content rating is required")
    if age is not None and meta.get("rating"):
        if destination == "after_dark" and age < maturity.ADULT_AGE:
            errs.append("After Dark only takes titles rated 18+")
        if destination != "after_dark" and age >= maturity.ADULT_AGE:
            errs.append("18+ titles publish only to FlixSync After Dark")
    if destination == "after_dark" and meta.get("section") not in maturity.AFTER_DARK_SECTIONS:
        errs.append(f"After Dark section must be one of {sorted(maturity.AFTER_DARK_SECTIONS)}")
    if destination == "cineverse" and meta.get("theater_slug") and meta["theater_slug"] not in CINEVERSE_THEATERS:
        errs.append("unknown CineVerse theater")
    for k in ("title", "synopsis", "genre"):
        if not (meta.get(k) or "").strip():
            errs.append(f"{k} is required")
    if meta.get("category") and meta["category"] not in CATEGORIES:
        errs.append(f"category must be one of {CATEGORIES}")
    poster = assets.get(meta.get("poster_asset_id") or "")
    if not poster or poster["kind"] not in ("poster", "image"):
        errs.append("a poster image is required")
    if meta.get("release_at"):
        try:
            datetime.fromisoformat(meta["release_at"])
        except ValueError:
            errs.append("release_at must be an ISO date-time")
    if not units:
        errs.append("pick at least one finished unit")
    for u in units:
        if d["needs"] == "video" and not u.get("final_asset_id"):
            errs.append(f"'{u['title']}' has no final cut yet")
        if d["needs"] == "panels" and not u.get("panels"):
            errs.append(f"'{u['title']}' has no panels yet")
    if destination in ("cinema", "cineverse", "after_dark") and FORMATS[p["format"]]["units"] == "film" and len(units) != 1:
        errs.append("a film publishes as one unit")
    return errs


async def prepare(owner: Dict, pid: str, destination: str, meta: Dict, unit_ids: Optional[List[str]] = None) -> Dict:
    p = await get_production(owner["id"], pid)
    units = [u for u in p["units"] if not unit_ids or u["id"] in unit_ids]
    assets = {a["id"]: a for a in await universe.list_assets(owner["id"], production_id=pid)}
    errs = validate(p, destination, meta, units, assets)
    if errs:
        raise ProductionError("; ".join(errs), 422)
    if destination == "cineverse" and not meta.get("theater_slug"):
        from services.cineverse_service import route_to_theater
        meta["theater_slug"] = route_to_theater(meta.get("genre"))
    pkg_units = []
    for u in sorted(units, key=lambda x: ((x.get("season") or 0), x["number"])):
        pkg_units.append({
            "unit_id": u["id"], "kind": u["kind"], "season": u.get("season"), "number": u["number"], "title": u["title"],
            "runtime_s": u.get("runtime_s"),
            "video": _media_link(assets.get(u.get("final_asset_id") or "")),
            "subtitles": _media_link(assets.get(u.get("subtitle_asset_id") or "")),
            "panels": [_media_link(assets[x]) for x in u.get("panels", []) if x in assets],
        })
    trailer = assets.get(meta.get("trailer_asset_id") or "") or next(
        (assets[u["trailer_asset_id"]] for u in units if u.get("trailer_asset_id") in assets), None)
    pkg = {
        "schema": "flixsync.publish_package/1",
        "package_id": new_id("pkg_"), "production_id": pid, "universe_id": p["universe_id"],
        "destination": destination, "section": meta.get("section"), "theater_slug": meta.get("theater_slug"),
        "metadata": {k: meta.get(k) for k in ("title", "synopsis", "genre", "rating", "content_descriptors",
                                              "category", "language", "credits", "tags")},
        "release_at": meta.get("release_at"),
        "poster": _media_link(assets.get(meta.get("poster_asset_id"))),
        "thumbnail": _media_link(assets.get(meta.get("thumbnail_asset_id") or "")),
        "trailer": _media_link(trailer),
        "units": pkg_units, "format": p["format"],
        "creator": {"studio_user_id": owner["id"], "display_name": meta.get("creator_name") or owner.get("email", "").split("@")[0]},
        "created_at": now_iso(),
    }
    await db.c1s_publish_packages.insert_one({"owner_id": owner["id"], "status": "prepared", **json.loads(json.dumps(pkg))})
    await _set_stage(pid, "publish", "in_progress", {"last_package": pkg["package_id"]})
    return pkg


async def submit(owner: Dict, package_id: str) -> Dict:
    doc = clean(await db.c1s_publish_packages.find_one({"package_id": package_id, "owner_id": owner["id"]}))
    if not doc:
        raise ProductionError("package not found", 404)
    pkg = {k: v for k, v in doc.items() if k not in ("owner_id", "status", "submission")}
    body = json.dumps(pkg, sort_keys=True).encode()
    headers = {"Content-Type": "application/json", **signing.sign_body(body)}
    try:
        async with httpx.AsyncClient(timeout=60) as cli:
            r = await cli.post(f"{_ingest_url()}/api/distribution/ingest", content=body, headers=headers)
    except httpx.HTTPError as e:
        raise ProductionError(f"FlixSyncTV could not be reached: {e}", 502)
    if r.status_code >= 400:
        raise ProductionError(f"FlixSyncTV refused the package ({r.status_code}): {r.text[:300]}", 502)
    sub = r.json()
    await db.c1s_publish_packages.update_one({"package_id": package_id},
                                             {"$set": {"status": sub.get("status", "submitted"), "submission": sub,
                                                       "submitted_at": now_iso()}})
    await _set_stage(doc["production_id"], "publish", "in_progress", {"submitted": package_id})
    return sub


async def sync_status(owner: Dict, package_id: str) -> Dict:
    doc = clean(await db.c1s_publish_packages.find_one({"package_id": package_id, "owner_id": owner["id"]}))
    if not doc:
        raise ProductionError("package not found", 404)
    path = f"/api/distribution/submissions/{package_id}"
    body = path.encode()
    try:
        async with httpx.AsyncClient(timeout=30) as cli:
            r = await cli.get(f"{_ingest_url()}{path}", headers=signing.sign_body(body))
    except httpx.HTTPError as e:
        raise ProductionError(f"FlixSyncTV could not be reached: {e}", 502)
    if r.status_code >= 400:
        raise ProductionError(f"status check failed ({r.status_code}): {r.text[:200]}", 502)
    st = r.json()
    await db.c1s_publish_packages.update_one({"package_id": package_id}, {"$set": {"status": st["status"],
                                                                                    "submission": st}})
    if st["status"] in ("live", "scheduled"):
        await _set_stage(doc["production_id"], "publish", "done", {"status": st["status"], "title_id": st.get("title_id")})
    return st


async def list_packages(owner: Dict, pid: Optional[str] = None) -> List[Dict]:
    q = {"owner_id": owner["id"]}
    if pid:
        q["production_id"] = pid
    return [clean(x) for x in await db.c1s_publish_packages.find(q).sort("created_at", -1).to_list(200)]
