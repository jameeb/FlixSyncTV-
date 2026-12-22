"""Persistent Universe + Continuity Engine (CreatorOne Studios).

A universe holds the characters, locations and world history that carry across films, seasons, sequels and
spin-offs. Every production belongs to one universe, so a sequel or a new season reuses the same records.
Every tool (CreatorOne, OmniAnime, MovieMaker, SeasonMaker, PanelVerse Creator, EasyEdit) reads the same records
through `continuity_pack()` and reports what it made through `register_asset()`.

Collections (CreatorOne Studios database): c1s_universes, c1s_characters, c1s_locations, c1s_assets,
c1s_continuity_log. Character and location edits are versioned: the previous record is kept in `versions`.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from .common import clean, db, new_id, now_iso

ASSET_KINDS = {"image", "video", "audio", "panel", "poster", "thumbnail", "trailer", "script", "subtitle", "voice",
               "model3d", "other"}
TOOLS = {"pictureme", "creatorone", "omnianime", "moviemaker", "seasonmaker", "panelverse", "easyedit",
         "reality_tv", "director_ai", "story_intelligence", "upload"}
CHARACTER_FIELDS = ("name", "role", "appearance", "voice", "personality", "status", "aliases", "cast_slot_id", "notes")
LOCATION_FIELDS = ("name", "kind", "description", "lighting", "palette", "geography", "notes")


class ContinuityError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


async def _own_universe(universe_id: str, owner_id: str) -> Dict:
    u = clean(await db.c1s_universes.find_one({"id": universe_id, "owner_id": owner_id}))
    if not u:
        raise ContinuityError("universe not found", 404)
    return u


# ----------------------------------------------------------------------------- universes
async def create_universe(owner_id: str, name: str, description: str = "", lore: Optional[List[str]] = None) -> Dict:
    u = {"id": new_id("uni_"), "owner_id": owner_id, "name": name, "description": description,
         "lore": [{"at": now_iso(), "text": t} for t in (lore or [])], "created_at": now_iso()}
    await db.c1s_universes.insert_one(dict(u))
    return u


async def list_universes(owner_id: str) -> List[Dict]:
    return [clean(u) for u in await db.c1s_universes.find({"owner_id": owner_id}).to_list(500)]


async def get_universe(universe_id: str, owner_id: str) -> Dict:
    u = await _own_universe(universe_id, owner_id)
    u["characters"] = [clean(c) for c in await db.c1s_characters.find({"universe_id": universe_id},
                                                                       {"versions": 0}).to_list(2000)]
    u["locations"] = [clean(x) for x in await db.c1s_locations.find({"universe_id": universe_id},
                                                                    {"versions": 0}).to_list(2000)]
    u["productions"] = [clean(p) for p in await db.c1s_productions.find(
        {"universe_id": universe_id}, {"id": 1, "title": 1, "format": 1, "order": 1, "_id": 0}).to_list(500)]
    return u


async def add_lore(universe_id: str, owner_id: str, text: str, production_id: Optional[str] = None) -> Dict:
    await _own_universe(universe_id, owner_id)
    await db.c1s_universes.update_one({"id": universe_id}, {"$push": {"lore": {
        "at": now_iso(), "text": text, "production_id": production_id}}})
    return await _own_universe(universe_id, owner_id)


# ----------------------------------------------------------------------------- characters / locations
async def _upsert_entity(coll, fields, universe_id: str, owner_id: str, data: Dict, entity_id: Optional[str],
                         prefix: str) -> Dict:
    await _own_universe(universe_id, owner_id)
    body = {k: data[k] for k in fields if k in data}
    if entity_id is None:
        if not body.get("name"):
            raise ContinuityError("name is required")
        doc = {"id": new_id(prefix), "universe_id": universe_id, "version": 1, "history": [], "versions": [],
               "created_at": now_iso(), "updated_at": now_iso(), **body}
        await coll.insert_one(dict(doc))
        doc.pop("versions")
        return doc
    cur = clean(await coll.find_one({"id": entity_id, "universe_id": universe_id}))
    if not cur:
        raise ContinuityError("not found", 404)
    snapshot = {k: cur.get(k) for k in fields if k in cur}
    snapshot.update({"version": cur.get("version", 1), "saved_at": now_iso()})
    await coll.update_one({"id": entity_id}, {"$set": {**body, "updated_at": now_iso(),
                                                       "version": cur.get("version", 1) + 1},
                                              "$push": {"versions": snapshot}})
    return clean(await coll.find_one({"id": entity_id}, {"versions": 0}))


async def save_character(universe_id, owner_id, data, character_id=None) -> Dict:
    return await _upsert_entity(db.c1s_characters, CHARACTER_FIELDS, universe_id, owner_id, data, character_id, "chr_")


async def save_location(universe_id, owner_id, data, location_id=None) -> Dict:
    return await _upsert_entity(db.c1s_locations, LOCATION_FIELDS, universe_id, owner_id, data, location_id, "loc_")


async def character_versions(universe_id: str, owner_id: str, character_id: str) -> List[Dict]:
    await _own_universe(universe_id, owner_id)
    c = await db.c1s_characters.find_one({"id": character_id, "universe_id": universe_id}, {"versions": 1})
    if not c:
        raise ContinuityError("not found", 404)
    return c.get("versions", [])


async def record_history(universe_id: str, owner_id: str, entity: str, entity_id: str, event: str,
                         production_id: Optional[str] = None, episode: Optional[str] = None,
                         status: Optional[str] = None) -> Dict:
    """Story events that later productions must respect (e.g. 'lost left arm', status 'deceased')."""
    await _own_universe(universe_id, owner_id)
    coll = db.c1s_characters if entity == "character" else db.c1s_locations
    upd = {"$push": {"history": {"at": now_iso(), "event": event, "production_id": production_id, "episode": episode}}}
    if status:
        upd["$set"] = {"status": status}
    res = await coll.update_one({"id": entity_id, "universe_id": universe_id}, upd)
    if res.matched_count == 0:
        raise ContinuityError("not found", 404)
    return clean(await coll.find_one({"id": entity_id}, {"versions": 0}))


# ----------------------------------------------------------------------------- assets (one shared library)
async def register_asset(owner_id: str, production_id: str, kind: str, tool: str, url: str, name: str = "",
                         character_ids: Optional[List[str]] = None, location_ids: Optional[List[str]] = None,
                         scene_id: Optional[str] = None, meta: Optional[Dict] = None) -> Dict:
    if kind not in ASSET_KINDS:
        raise ContinuityError(f"kind must be one of {sorted(ASSET_KINDS)}")
    if tool not in TOOLS:
        raise ContinuityError(f"tool must be one of {sorted(TOOLS)}")
    prod = clean(await db.c1s_productions.find_one({"id": production_id, "owner_id": owner_id}))
    if not prod:
        raise ContinuityError("production not found", 404)
    a = {"id": new_id("ast_"), "owner_id": owner_id, "production_id": production_id,
         "universe_id": prod.get("universe_id"), "kind": kind, "tool": tool, "url": url, "name": name,
         "character_ids": character_ids or [], "location_ids": location_ids or [], "scene_id": scene_id,
         "meta": meta or {}, "created_at": now_iso()}
    await db.c1s_assets.insert_one(dict(a))
    # reference images for a character/location become part of its identity record
    if kind in ("image", "voice", "model3d"):
        for cid in a["character_ids"]:
            await db.c1s_characters.update_one({"id": cid, "universe_id": a["universe_id"]},
                                               {"$addToSet": {"reference_asset_ids": a["id"]}})
        for lid in a["location_ids"]:
            await db.c1s_locations.update_one({"id": lid, "universe_id": a["universe_id"]},
                                              {"$addToSet": {"reference_asset_ids": a["id"]}})
    return a


async def list_assets(owner_id: str, production_id: Optional[str] = None, universe_id: Optional[str] = None,
                      kind: Optional[str] = None) -> List[Dict]:
    q: Dict = {"owner_id": owner_id}
    if production_id:
        q["production_id"] = production_id
    if universe_id:
        q["universe_id"] = universe_id
    if kind:
        q["kind"] = kind
    return [clean(a) for a in await db.c1s_assets.find(q).sort("created_at", 1).to_list(5000)]


# ----------------------------------------------------------------------------- continuity
async def continuity_pack(owner_id: str, universe_id: str, character_ids: List[str],
                          location_id: Optional[str]) -> Dict:
    """Everything a generator needs to keep identity: reference images, voice, personality, history, lighting."""
    await _own_universe(universe_id, owner_id)
    chars = [clean(c) for c in await db.c1s_characters.find(
        {"universe_id": universe_id, "id": {"$in": character_ids}}, {"versions": 0}).to_list(500)]
    loc = clean(await db.c1s_locations.find_one({"universe_id": universe_id, "id": location_id},
                                                {"versions": 0})) if location_id else None
    ref_ids = {r for c in chars for r in c.get("reference_asset_ids", [])} | set((loc or {}).get("reference_asset_ids", []))
    refs = {a["id"]: a for a in [clean(x) for x in await db.c1s_assets.find({"id": {"$in": list(ref_ids)}}).to_list(2000)]}
    return {
        "schema": "creatorone.continuity_pack/1",
        "universe_id": universe_id,
        "characters": [{"id": c["id"], "name": c["name"], "version": c.get("version", 1),
                        "appearance": c.get("appearance"), "voice": c.get("voice"),
                        "personality": c.get("personality"), "status": c.get("status", "active"),
                        "cast_slot_id": c.get("cast_slot_id"),
                        "history": c.get("history", [])[-20:],
                        "references": [refs[r] for r in c.get("reference_asset_ids", []) if r in refs]} for c in chars],
        "location": None if loc is None else {
            "id": loc["id"], "name": loc["name"], "version": loc.get("version", 1), "lighting": loc.get("lighting"),
            "palette": loc.get("palette"), "description": loc.get("description"),
            "references": [refs[r] for r in loc.get("reference_asset_ids", []) if r in refs]},
    }


async def check_scene(owner_id: str, universe_id: str, scene: Dict, production_id: Optional[str] = None) -> Dict:
    """Check a planned scene against the universe records. Returns issues; never edits the scene."""
    await _own_universe(universe_id, owner_id)
    issues: List[Dict] = []
    wanted = scene.get("characters", [])
    ids = [c.get("id") for c in wanted if c.get("id")]
    found = {c["id"]: clean(c) for c in await db.c1s_characters.find(
        {"universe_id": universe_id, "id": {"$in": ids}}, {"versions": 0}).to_list(500)}
    for c in wanted:
        cid = c.get("id")
        rec = found.get(cid)
        if rec is None:
            issues.append({"severity": 8, "kind": "unknown_character",
                           "what": f"Character {c.get('name') or cid} is not in the universe records."})
            continue
        if rec.get("status") in ("deceased", "departed") and not scene.get("flashback"):
            issues.append({"severity": 9, "kind": "status", "what": f"{rec['name']} is marked {rec['status']} "
                           "but appears in a present-day scene."})
        rv = (rec.get("voice") or {}).get("voice_id")
        if c.get("voice_id") and rv and c["voice_id"] != rv:
            issues.append({"severity": 8, "kind": "voice", "what": f"{rec['name']} uses voice {c['voice_id']}, "
                           f"the record says {rv}."})
        if not rec.get("reference_asset_ids"):
            issues.append({"severity": 6, "kind": "no_reference",
                           "what": f"{rec['name']} has no reference image yet, so looks can drift between shots."})
        rslot = rec.get("cast_slot_id")
        if c.get("cast_slot_id") and rslot and c["cast_slot_id"] != rslot:
            issues.append({"severity": 9, "kind": "recast", "what": f"{rec['name']} is cast as {rslot}, "
                           f"the scene uses {c['cast_slot_id']}."})
    lid = scene.get("location_id")
    if lid:
        loc = clean(await db.c1s_locations.find_one({"universe_id": universe_id, "id": lid}, {"versions": 0}))
        if loc is None:
            issues.append({"severity": 7, "kind": "unknown_location", "what": f"Location {lid} is not in the records."})
        else:
            want = (scene.get("lighting") or {}).get("style")
            have = (loc.get("lighting") or {}).get("style")
            if want and have and want != have and not scene.get("lighting_change_reason"):
                issues.append({"severity": 6, "kind": "lighting", "what": f"{loc['name']} is lit '{have}' in the "
                               f"records, the scene asks for '{want}' with no reason given."})
    result = {"ok": not any(i["severity"] >= 6 for i in issues), "issues": issues, "checked_at": now_iso()}
    await db.c1s_continuity_log.insert_one({"owner_id": owner_id, "universe_id": universe_id,
                                            "production_id": production_id, "scene": scene.get("id"), **result})
    return result
