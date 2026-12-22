"""Shared production record + the CreatorOne Studios workflow.

IDEA -> STORY INTELLIGENCE -> SEASONMAKER -> MOVIEMAKER / PANELVERSE CREATOR -> PICTUREME -> CREATORONE / OMNIANIME
-> EASYEDIT -> PUBLISH

One production record carries the project context through every stage, so no tool asks for the same data twice:
the script, its analysis, the director plan, the universe (characters, locations), every asset, the generation jobs,
the final cut and the publish packages all hang off production.id.

Collections (CreatorOne Studios database): c1s_productions, c1s_analyses, c1s_director_plans, c1s_generation_jobs.
Existing tools keep their own routes; a production can link to their records in `legacy` (workflow id, studio
project id, long-form project id, Movie Mode project id).
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from creatorone_runtime import presets, sound

from . import director, media, story, universe
from .common import clean, db, new_id, now_iso

FORMATS = {
    "film": {"engine": "creatorone", "units": "film", "path": "moviemaker"},
    "series": {"engine": "creatorone", "units": "episode", "path": "moviemaker"},
    "anime_film": {"engine": "omnianime", "units": "film", "path": "moviemaker"},
    "anime_series": {"engine": "omnianime", "units": "episode", "path": "moviemaker"},
    "reality_series": {"engine": "creatorone", "units": "episode", "path": "moviemaker"},
    "comic": {"engine": None, "units": "chapter", "path": "panelverse_creator"},
    "webtoon": {"engine": None, "units": "chapter", "path": "panelverse_creator"},
    "motion_story": {"engine": None, "units": "chapter", "path": "panelverse_creator"},
    "vr_film": {"engine": "creatorone", "units": "film", "path": "moviemaker"},
}
STAGES = ["idea", "story_intelligence", "seasonmaker", "moviemaker", "panelverse_creator", "pictureme", "generation",
          "easyedit", "publish"]
STAGE_TOOL = {"idea": "CreatorOne Studios", "story_intelligence": "Story Intelligence Engine",
              "seasonmaker": "SeasonMaker", "moviemaker": "MovieMaker + Director AI",
              "panelverse_creator": "PanelVerse Creator", "pictureme": "PictureMe",
              "generation": "CreatorOne / OmniAnime", "easyedit": "EasyEdit", "publish": "Publishing"}
CLIFF_WORDS = ("?", "!", "suddenly", "but then", "gone", "dead", "door opens", "to be continued", "screams", "rises")


class ProductionError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def _stage_plan(fmt: str) -> Dict:
    spec = FORMATS[fmt]
    out = {}
    for s in STAGES:
        skip = (s == "seasonmaker" and spec["units"] != "episode") or \
               (s == "moviemaker" and spec["path"] != "moviemaker") or \
               (s == "panelverse_creator" and spec["path"] != "panelverse_creator") or \
               (s == "generation" and spec["engine"] is None)
        out[s] = {"status": "skipped" if skip else "pending", "tool": STAGE_TOOL[s], "updated_at": now_iso(),
                  "outputs": {}}
    out["idea"]["status"] = "done"
    return out


async def get(owner_id: str, production_id: str) -> Dict:
    p = clean(await db.c1s_productions.find_one({"id": production_id, "owner_id": owner_id}))
    if not p:
        raise ProductionError("production not found", 404)
    return p


async def _set_stage(pid: str, stage: str, status: str, outputs: Optional[Dict] = None) -> None:
    upd = {f"stages.{stage}.status": status, f"stages.{stage}.updated_at": now_iso()}
    for k, v in (outputs or {}).items():
        upd[f"stages.{stage}.outputs.{k}"] = v
    await db.c1s_productions.update_one({"id": pid}, {"$set": upd, "$push": {"history": {
        "at": now_iso(), "stage": stage, "status": status}}})


async def create(owner_id: str, title: str, fmt: str, idea: str = "", logline: str = "",
                 universe_id: Optional[str] = None, planned_rating: Optional[str] = None,
                 runtime_format: Optional[str] = None, legacy: Optional[Dict] = None) -> Dict:
    if fmt not in FORMATS:
        raise ProductionError(f"format must be one of {sorted(FORMATS)}")
    if runtime_format:
        try:
            presets.resolve_format(runtime_format)
        except Exception as e:
            raise ProductionError(f"runtime_format: {e}")
    if universe_id:
        await universe.get_universe(universe_id, owner_id)
    else:
        universe_id = (await universe.create_universe(owner_id, f"{title} universe"))["id"]
    order = await db.c1s_productions.count_documents({"universe_id": universe_id}) + 1
    p = {"id": new_id("prd_"), "owner_id": owner_id, "universe_id": universe_id, "title": title, "format": fmt,
         "engine": FORMATS[fmt]["engine"], "idea": idea, "logline": logline, "planned_rating": planned_rating,
         "runtime_format": runtime_format, "order": order, "units": [], "stages": _stage_plan(fmt),
         "legacy": legacy or {}, "history": [{"at": now_iso(), "stage": "idea", "status": "done"}],
         "created_at": now_iso()}
    await db.c1s_productions.insert_one(dict(p))
    return p


async def list_for(owner_id: str) -> List[Dict]:
    return [clean(p) for p in await db.c1s_productions.find({"owner_id": owner_id}, {"units.script_text": 0}).to_list(500)]


async def add_unit(owner_id: str, pid: str, title: str, script_text: str = "", season: Optional[int] = None,
                   number: Optional[int] = None) -> Dict:
    p = await get(owner_id, pid)
    kind = FORMATS[p["format"]]["units"]
    if kind == "film" and p["units"]:
        raise ProductionError("a film has one unit; add a new production for a sequel (same universe)")
    n = number or (len([u for u in p["units"] if u.get("season") == season]) + 1)
    u = {"id": new_id("unt_"), "kind": kind, "season": season if kind == "episode" else None, "number": n,
         "title": title, "script_text": script_text, "status": "draft", "shot_assets": {}, "panels": [],
         "created_at": now_iso()}
    await db.c1s_productions.update_one({"id": pid}, {"$push": {"units": u}})
    return u


def _unit(p: Dict, unit_id: str) -> Dict:
    for u in p["units"]:
        if u["id"] == unit_id:
            return u
    raise ProductionError("unit not found", 404)


async def _update_unit(pid: str, unit_id: str, fields: Dict) -> None:
    await db.c1s_productions.update_one({"id": pid, "units.id": unit_id},
                                        {"$set": {f"units.$.{k}": v for k, v in fields.items()}})


# ----------------------------------------------------------------------------- story intelligence
async def run_story(owner_id: str, pid: str, unit_id: str) -> Dict:
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    if not u.get("script_text", "").strip():
        raise ProductionError("this unit has no script yet")
    a = story.analyze(u["script_text"], u["title"])
    aid = new_id("ana_")
    await db.c1s_analyses.insert_one({"id": aid, "production_id": pid, "unit_id": unit_id, "created_at": now_iso(),
                                      **a})
    summary = {k: a[k] for k in ("genre", "camera_profile", "tone", "themes", "est_runtime_minutes", "acts",
                                 "pacing", "characters", "consistency", "shot_count")}
    summary["scene_count"] = len(a["scenes"])
    await _update_unit(pid, unit_id, {"analysis_id": aid, "analysis": summary})
    p = await get(owner_id, pid)
    done = all(x.get("analysis_id") for x in p["units"])
    await _set_stage(pid, "story_intelligence", "done" if done else "in_progress")
    return {"analysis_id": aid, **summary}


async def get_analysis(owner_id: str, pid: str, unit_id: str) -> Dict:
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    a = clean(await db.c1s_analyses.find_one({"id": u.get("analysis_id")}))
    if not a:
        raise ProductionError("run Story Intelligence first", 409)
    return a


# ----------------------------------------------------------------------------- SeasonMaker
async def plan_season(owner_id: str, pid: str) -> Dict:
    p = await get(owner_id, pid)
    if FORMATS[p["format"]]["units"] != "episode":
        raise ProductionError("SeasonMaker is for series formats")
    eps = sorted(p["units"], key=lambda u: ((u.get("season") or 1), u["number"]))
    if not eps:
        raise ProductionError("add episodes first")
    missing = [e["title"] for e in eps if not e.get("analysis_id")]
    if missing:
        raise ProductionError(f"run Story Intelligence on: {', '.join(missing)}", 409)
    arcs: Dict[str, List] = {}
    episodes = []
    flags = []
    target = None
    if p.get("runtime_format"):
        fmt = presets.resolve_format(p["runtime_format"])
        target = presets.FORMATS[fmt]["default_minutes"]
    for e in eps:
        a = clean(await db.c1s_analyses.find_one({"id": e["analysis_id"]}))
        last = a["scenes"][-1] if a["scenes"] else None
        last_text = " ".join(x["text"] for x in (last or {}).get("elements", [])[-3:]).lower()
        cliff = any(w in last_text for w in CLIFF_WORDS) or bool(last and set(last["metrics"]["tone"]) & {"Tense", "Dark"})
        label = f"S{e.get('season') or 1}E{e['number']}"
        for c in a["characters"]:
            arcs.setdefault(c["name"], []).append({"episode": label, "lines": c["lines"], "scenes": c["scenes"]})
        episodes.append({"unit_id": e["id"], "episode": label, "title": e["title"],
                         "est_minutes": a["est_runtime_minutes"], "scenes": len(a["scenes"]),
                         "ends_on_hook": cliff, "tone": a["tone"]})
        if not cliff and e is not eps[-1]:
            flags.append({"severity": 6, "what": f"{label} '{e['title']}' does not end on a hook or open question."})
    if target:
        for ep in episodes:
            if ep["est_minutes"] < target * 0.5:
                flags.append({"severity": 6, "what": f"{ep['episode']} reads about {ep['est_minutes']} min against the "
                              f"{target} min {p['runtime_format']} standard (script estimate, not a measured cut)."})
    n = len(episodes)
    for name, apps in arcs.items():
        if len(apps) == 1 and apps[0]["lines"] >= 8 and n >= 3:
            flags.append({"severity": 6, "what": f"{name} has {apps[0]['lines']} lines in {apps[0]['episode']} and "
                          "never appears again."})
    plan = {"episodes": episodes, "character_arcs": arcs, "flags": flags, "planned_at": now_iso()}
    await db.c1s_productions.update_one({"id": pid}, {"$set": {"season_plan": plan}})
    await _set_stage(pid, "seasonmaker", "done", {"episodes": n, "flags": len(flags)})
    return plan


# ----------------------------------------------------------------------------- MovieMaker + Director AI
async def _universe_maps(owner_id: str, universe_id: str):
    u = await universe.get_universe(universe_id, owner_id)
    by_name = {}
    kinds, heights = {}, {}
    for c in u["characters"]:
        for n in [c["name"]] + list(c.get("aliases") or []):
            by_name[n.upper()] = c
        ap = c.get("appearance") or {}
        if ap.get("kind"):
            kinds[c["name"].upper()] = ap["kind"]
            kinds[c["name"]] = ap["kind"]
        if ap.get("height_m"):
            heights[c["name"].upper()] = float(ap["height_m"])
    loc_by_name = {x["name"].upper(): x for x in u["locations"]}
    return by_name, kinds, heights, loc_by_name


async def run_director(owner_id: str, pid: str, unit_id: str, profile: Optional[str] = None) -> Dict:
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    if not u.get("analysis_id"):
        raise ProductionError("run Story Intelligence first", 409)
    by_name, kinds, heights, loc_by_name = await _universe_maps(owner_id, p["universe_id"])
    if p["format"].startswith("anime") and not profile:
        profile = "pure_anime"
    plan = director.direct_script(u["script_text"], u["title"], profile=profile, kinds=kinds, heights=heights)
    a = clean(await db.c1s_analyses.find_one({"id": u["analysis_id"]}))
    cont = []
    for sc in a["scenes"]:
        chars = [{"id": by_name[s.upper()]["id"], "name": s} for s in sc["metrics"]["speakers"] if s.upper() in by_name]
        unknown = [s for s in sc["metrics"]["speakers"] if s.upper() not in by_name]
        loc = loc_by_name.get(sc["location"].upper())
        res = await universe.check_scene(owner_id, p["universe_id"], {
            "id": sc["id"], "characters": chars, "location_id": loc["id"] if loc else None}, pid)
        for name in unknown:
            res["issues"].append({"severity": 6, "kind": "not_in_universe",
                                  "what": f"{name} speaks in {sc['id']} but has no character record yet."})
        cont.append({"scene_id": sc["id"], "ok": not any(i["severity"] >= 6 for i in res["issues"]),
                     "issues": res["issues"]})
    dpid = new_id("dpl_")
    await db.c1s_director_plans.insert_one({"id": dpid, "production_id": pid, "unit_id": unit_id,
                                            "created_at": now_iso(), "continuity": cont, **plan})
    await _update_unit(pid, unit_id, {"director_plan_id": dpid, "status": "planned"})
    p = await get(owner_id, pid)
    done = all(x.get("director_plan_id") for x in p["units"])
    await _set_stage(pid, "moviemaker", "done" if done else "in_progress",
                     {"shots": sum(1 for _ in plan["scenes"] for _ in _["shots"])})
    return {"director_plan_id": dpid, "profile": plan["profile"], "scene_count": plan["scene_count"],
            "shot_count": plan["shot_count"], "checks_passed": plan["checks_passed"],
            "checks_total": plan["checks_total"],
            "continuity_issues": [dict(i, scene=c["scene_id"]) for c in cont for i in c["issues"] if i["severity"] >= 6]}


async def get_director_plan(owner_id: str, pid: str, unit_id: str) -> Dict:
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    d = clean(await db.c1s_director_plans.find_one({"id": u.get("director_plan_id")}))
    if not d:
        raise ProductionError("run the director plan first", 409)
    return d


def _ordered_shots(dplan: Dict) -> List[Dict]:
    return [dict(sh, scene_id=sc["scene_id"]) for sc in dplan["scenes"] for sh in sc["shots"]]


# ----------------------------------------------------------------------------- PanelVerse Creator
async def panel_layout(owner_id: str, pid: str, unit_id: str, style: str = "webtoon") -> Dict:
    """Script -> panels: one panel per shot of the breakdown, framed from the director plan when there is one."""
    if style not in ("western", "manga", "webtoon"):
        raise ProductionError("style must be western, manga or webtoon")
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    a = await get_analysis(owner_id, pid, unit_id)
    framing = {}
    if u.get("director_plan_id"):
        d = await get_director_plan(owner_id, pid, unit_id)
        framing = {s["source_shot"]: s["shot_size"] for s in _ordered_shots(d)}
    panels = []
    for sc in a["scenes"]:
        for sh in sc["shots"]:
            panels.append({"panel": len(panels) + 1, "scene_id": sc["id"], "shot_id": sh["id"],
                           "text": sh["description"], "characters": sh.get("characters", []),
                           "framing": framing.get(sh["id"], "MS"),
                           "balloon": sh["description"].split(": ", 1)[1] if sh.get("source") == "dialogue"
                           and ": " in sh["description"] else None})
    layout = {"style": style, "reading": "vertical scroll" if style == "webtoon" else (
        "right-to-left" if style == "manga" else "left-to-right"), "panels": panels}
    await _update_unit(pid, unit_id, {"panel_layout": layout})
    await _set_stage(pid, "panelverse_creator", "in_progress", {"panels_planned": len(panels)})
    return layout


async def attach_panels(owner_id: str, pid: str, unit_id: str, asset_ids: List[str]) -> Dict:
    p = await get(owner_id, pid)
    _unit(p, unit_id)
    assets = {a["id"]: a for a in await universe.list_assets(owner_id, production_id=pid)}
    bad = [x for x in asset_ids if x not in assets or assets[x]["kind"] not in ("panel", "image")]
    if bad:
        raise ProductionError(f"not panel images in this production: {bad}")
    await _update_unit(pid, unit_id, {"panels": asset_ids})
    await _set_stage(pid, "panelverse_creator", "done", {"panels": len(asset_ids)})
    return {"panels": asset_ids}


# ----------------------------------------------------------------------------- PictureMe (visual foundation)
async def visual_readiness(owner_id: str, pid: str) -> Dict:
    p = await get(owner_id, pid)
    u = await universe.get_universe(p["universe_id"], owner_id)
    speakers = set()
    for unit in p["units"]:
        for c in (unit.get("analysis") or {}).get("characters", []):
            speakers.add(c["name"].upper())
    principal = [c for c in u["characters"] if c["name"].upper() in speakers or not speakers]
    need_chars = [c["name"] for c in principal if not c.get("reference_asset_ids")]
    need_locs = [x["name"] for x in u["locations"] if not x.get("reference_asset_ids")]
    posters = await universe.list_assets(owner_id, production_id=pid, kind="poster")
    ok = not need_chars and not need_locs and bool(principal)
    await _set_stage(pid, "pictureme", "done" if ok else "in_progress",
                     {"characters_missing_refs": need_chars, "locations_missing_refs": need_locs,
                      "posters": len(posters)})
    return {"ready": ok, "characters_missing_refs": need_chars, "locations_missing_refs": need_locs,
            "posters": len(posters), "principal_characters": [c["name"] for c in principal]}


# ----------------------------------------------------------------------------- generation (CreatorOne / OmniAnime)
async def queue_generation(owner_id: str, pid: str, unit_id: str) -> Dict:
    p = await get(owner_id, pid)
    if p["engine"] is None:
        raise ProductionError("this format has no video generation stage")
    d = await get_director_plan(owner_id, pid, unit_id)
    by_name, _, _, loc_by_name = await _universe_maps(owner_id, p["universe_id"])
    a = await get_analysis(owner_id, pid, unit_id)
    scene_loc = {s["id"]: s["location"] for s in a["scenes"]}
    jobs = []
    await db.c1s_generation_jobs.delete_many({"production_id": pid, "unit_id": unit_id, "status": "queued"})
    for sh in _ordered_shots(d):
        cids = [by_name[n.upper()]["id"] for n in (sh.get("subjects") or []) if n.upper() in by_name]
        loc = loc_by_name.get((scene_loc.get(sh["scene_id"]) or "").upper())
        pack = await universe.continuity_pack(owner_id, p["universe_id"], cids, loc["id"] if loc else None)
        job = {"id": new_id("gen_"), "owner_id": owner_id, "production_id": pid, "unit_id": unit_id,
               "shot_id": sh["shot_id"], "engine": p["engine"], "status": "queued", "description": sh["description"],
               "prompt_camera": sh["prompt_camera"], "duration_s": sh["duration_s"], "lighting": sh["lighting"],
               "continuity": pack, "created_at": now_iso()}
        jobs.append(job)
    if jobs:
        await db.c1s_generation_jobs.insert_many([dict(j) for j in jobs])
    await _set_stage(pid, "generation", "in_progress", {"queued": len(jobs)})
    return {"queued": len(jobs), "engine": p["engine"],
            "note": "Jobs wait for the AI worker (CreatorOne Video Model / OmniAnime). Nothing is generated here."}


async def next_job(engine: str) -> Optional[Dict]:
    """For the AI worker: claim the oldest queued job for an engine."""
    j = await db.c1s_generation_jobs.find_one_and_update({"engine": engine, "status": "queued"},
                                                        {"$set": {"status": "running", "claimed_at": now_iso()}},
                                                        sort=[("created_at", 1)])
    return clean(j)


async def attach_clip(owner_id: str, pid: str, unit_id: str, shot_id: str, asset_id: str) -> Dict:
    p = await get(owner_id, pid)
    _unit(p, unit_id)
    a = clean(await db.c1s_assets.find_one({"id": asset_id, "production_id": pid}))
    if not a or a["kind"] != "video":
        raise ProductionError("asset must be a video in this production")
    await db.c1s_productions.update_one({"id": pid, "units.id": unit_id},
                                        {"$set": {f"units.$.shot_assets.{shot_id}": asset_id}})
    await db.c1s_generation_jobs.update_many({"production_id": pid, "unit_id": unit_id, "shot_id": shot_id},
                                             {"$set": {"status": "done", "asset_id": asset_id, "done_at": now_iso()}})
    d = await get_director_plan(owner_id, pid, unit_id)
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    missing = [s["shot_id"] for s in _ordered_shots(d) if s["shot_id"] not in u["shot_assets"]]
    if not missing:
        await _update_unit(pid, unit_id, {"status": "generated"})
    p = await get(owner_id, pid)
    all_done = all(x.get("status") in ("generated", "final") for x in p["units"])
    await _set_stage(pid, "generation", "done" if all_done else "in_progress", {"shots_missing": len(missing)})
    return {"shot_id": shot_id, "asset_id": asset_id, "shots_missing": missing}


# ----------------------------------------------------------------------------- EasyEdit (post-production)
def local_path(asset: Dict) -> str:
    url = asset.get("url", "")
    if url.startswith("studio-media://"):
        rel = url[len("studio-media://"):]
        root = media.media_root()
        path = (root / rel).resolve()
        if root not in path.parents:
            raise ProductionError("asset path escapes the media folder")
        if not path.is_file():
            raise ProductionError(f"asset file missing: {rel}")
        return str(path)
    raise ProductionError("only files uploaded to CreatorOne Studios media can be cut here")


async def final_cut(owner_id: str, pid: str, unit_id: str, music_asset_id: Optional[str] = None,
                    burn_subtitles: bool = False, trailer_seconds: float = 30.0) -> Dict:
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    d = await get_director_plan(owner_id, pid, unit_id)
    shots = _ordered_shots(d)
    missing = [s["shot_id"] for s in shots if s["shot_id"] not in u.get("shot_assets", {})]
    if missing:
        raise ProductionError(f"{len(missing)} shots have no clip yet: {', '.join(missing[:8])}", 409)
    assets = {a["id"]: a for a in await universe.list_assets(owner_id, production_id=pid)}
    clips = [{"path": local_path(assets[u["shot_assets"][s["shot_id"]]]), "shot_id": s["shot_id"]} for s in shots]
    music = local_path(assets[music_asset_id]) if music_asset_id else None
    out_dir = media.media_root() / "final" / pid
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{unit_id}.mp4"
    # subtitles from dialogue shots, timed by the cut
    cues, path_of = [], {c["shot_id"]: c["path"] for c in clips}

    def spoken(timeline):
        times = {t["shot_id"]: t for t in timeline}
        for s in shots:
            desc = s.get("description", "")
            if s.get("beat") in ("dialogue", "emotional") and ": " in desc and s["shot_id"] in times:
                a, b = times[s["shot_id"]]["start"], times[s["shot_id"]]["end"]
                try:                                    # show the line while it is spoken, when the clip's sound tells us
                    m = sound.measure(path_of[s["shot_id"]])
                    if m["seconds"] >= 0.3:
                        a, b = a + m["in"], min(b, a + m["out"])
                except (sound.SoundError, RuntimeError, ValueError):
                    pass                                # silent clip: the line covers the shot
                cues.append({"start": round(a, 3), "end": round(b, 3), "text": desc.split(": ", 1)[1]})
        return cues or None
    res = media.final_cut(clips, str(out), music=music, subtitles=spoken, burn_subtitles=burn_subtitles)
    rel = str(out.relative_to(media.media_root()))
    final = await universe.register_asset(owner_id, pid, "video", "easyedit", f"studio-media://{rel}",
                                          name=f"{u['title']} final cut", meta={"unit_id": unit_id, "final": True,
                                                                              "runtime_s": res["runtime_s"]})
    sub = None
    if res.get("subtitles"):
        srel = str(Path(res["subtitles"]).relative_to(media.media_root()))
        sub = await universe.register_asset(owner_id, pid, "subtitle", "easyedit", f"studio-media://{srel}",
                                            name=f"{u['title']} subtitles", meta={"unit_id": unit_id})
    # trailer: the shots the planner rated busiest first (action, impact), then the rest
    order = sorted(shots, key=lambda s: 0 if s.get("beat") in ("action", "fight", "impact", "chase", "scale_reveal") else 1)
    tr_clips = [{"path": c["path"], "shot_id": c["shot_id"]} for s in order for c in clips if c["shot_id"] == s["shot_id"]]
    tr_out = out_dir / f"{unit_id}_trailer.mp4"
    tr = media.make_trailer(tr_clips, str(tr_out), max_seconds=trailer_seconds)
    trailer = await universe.register_asset(owner_id, pid, "trailer", "easyedit",
                                            f"studio-media://{tr_out.relative_to(media.media_root())}",
                                            name=f"{u['title']} trailer", meta={"unit_id": unit_id,
                                                                               "runtime_s": tr["runtime_s"]})
    await _update_unit(pid, unit_id, {"final_asset_id": final["id"], "trailer_asset_id": trailer["id"],
                                      "subtitle_asset_id": sub["id"] if sub else None, "status": "final",
                                      "runtime_s": res["runtime_s"]})
    p = await get(owner_id, pid)
    all_final = all(x.get("status") == "final" for x in p["units"])
    await _set_stage(pid, "easyedit", "done" if all_final else "in_progress")
    return {"final_asset_id": final["id"], "runtime_s": res["runtime_s"], "trailer_asset_id": trailer["id"],
            "trailer_runtime_s": tr["runtime_s"], "subtitle_asset_id": sub["id"] if sub else None,
            "subtitle_cues": len(cues)}


async def build_motion_story(owner_id: str, pid: str, unit_id: str, narration_asset_id: Optional[str] = None,
                             music_asset_id: Optional[str] = None, seconds_per_panel: float = 4.0,
                             vertical: bool = False) -> Dict:
    """Comics-to-motion: the chapter's panels become an animated graphic story."""
    p = await get(owner_id, pid)
    u = _unit(p, unit_id)
    if not u.get("panels"):
        raise ProductionError("attach panel images first", 409)
    assets = {a["id"]: a for a in await universe.list_assets(owner_id, production_id=pid)}
    panels = [{"path": local_path(assets[x]), "seconds": seconds_per_panel} for x in u["panels"]]
    out_dir = media.media_root() / "final" / pid
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{unit_id}_motion.mp4"
    res = media.motion_story(panels, str(out),
                             narration=local_path(assets[narration_asset_id]) if narration_asset_id else None,
                             music=local_path(assets[music_asset_id]) if music_asset_id else None, vertical=vertical)
    a = await universe.register_asset(owner_id, pid, "video", "panelverse", f"studio-media://{out.relative_to(media.media_root())}",
                                      name=f"{u['title']} motion story", meta={"unit_id": unit_id, "final": True,
                                                                              "runtime_s": res["runtime_s"]})
    strip = out_dir / f"{unit_id}_webtoon.jpg"
    st = media.webtoon_strip([x["path"] for x in panels], str(strip))
    s_asset = await universe.register_asset(owner_id, pid, "panel", "panelverse",
                                            f"studio-media://{strip.relative_to(media.media_root())}",
                                            name=f"{u['title']} webtoon strip", meta={"unit_id": unit_id, "strip": True})
    await _update_unit(pid, unit_id, {"final_asset_id": a["id"], "strip_asset_id": s_asset["id"], "status": "final",
                                      "runtime_s": res["runtime_s"]})
    await _set_stage(pid, "easyedit", "done")
    return {"motion_asset_id": a["id"], "runtime_s": res["runtime_s"], "strip_asset_id": s_asset["id"],
            "strip_height": st["height"]}


async def mark_stage(owner_id: str, pid: str, stage: str, status: str) -> Dict:
    if stage not in STAGES or status not in ("pending", "in_progress", "done", "skipped"):
        raise ProductionError("bad stage or status")
    await get(owner_id, pid)
    await _set_stage(pid, stage, status)
    return (await get(owner_id, pid))["stages"]
