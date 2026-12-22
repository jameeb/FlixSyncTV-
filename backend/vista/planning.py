"""Script -> a long-form project the production engine can make. Every prompt is the script's own text; nothing is added or padded."""
import os
import re
import shutil

from creatorone_runtime import presets, project as P

LIGHT = {"NIGHT": "night", "MIDNIGHT": "night", "DUSK": "sunset", "SUNSET": "sunset", "DAWN": "dawn", "MORNING": "daylight", "DAY": "daylight", "AFTERNOON": "daylight", "EVENING": "evening"}
CAMERA = [(re.compile(r"\b(chas\w*|runs?|races?|follow\w*|strides?|walks?)\b", re.I), "tracking"), (re.compile(r"\b(tower\w*|rises?|looms?|climbs?)\b", re.I), "crane_up"), (re.compile(r"\b(leaves?|exits?|alone|empty)\b", re.I), "pull_out")]


def key(s): return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def seconds(shot, longest):
    d = shot.get("duration") or max(2.5, len(shot["description"].split()) / 1.4); return round(min(max(d, 2.0), 60.0), 2)


def plan(root, title, script, references=None, spec=None, longest=10.0, segment_minutes=5.0, target_minutes=None, lengths=None):
    """references: {"characters": {name: picture}, "places": {place name: picture}}. lengths: {story shot: seconds}, the director's own timing. -> project, report"""
    from ecosystem import story
    a = story.analyze(script, title); ref = references or {}; sp = dict(P.DEFAULT_SPEC, **(spec or {})); fps = sp["fps"]
    people = {k.upper(): v for k, v in (ref.get("characters") or {}).items()}; places = {key(k): v for k, v in (ref.get("places") or {}).items()}
    names = {c["name"] for c in a["characters"]}; missing, unused, lost = [], [], []
    shots, scenes = [], []
    for s in a["scenes"]:
        env = key(s["location"]); tod = (s.get("time_of_day") or "").upper(); n0 = len(shots)
        if places and env not in places and env not in lost: lost.append(env)
        for x in s["shots"]:
            who = [c for c in dict.fromkeys(list(x.get("characters") or []) + [c for c in people if re.search(r"\b%s\b" % re.escape(c), x["description"], re.I)])]
            cam = next((m for r, m in CAMERA if r.search(x["description"])), "push_in"); left = (lengths or {}).get(x["id"]) or seconds(x, longest); part = 0
            while left > .05:
                d = min(left, longest); d = left if left - d < 1.5 and left <= longest + 1.5 else d; d = max(1, round(d * fps)) / fps; part += 1; left -= d
                shots.append({"seconds": round(d, 6), "scene_id": s["id"], "prompt": x["description"] if x.get("source") != "heading" else "%s, %s" % (s["location"], LIGHT.get(tod, tod.lower() or "day")), "characters": who, "speaking": who[:1] if x.get("source") == "dialogue" else [],
                              "environment": env, "lighting": key(LIGHT.get(tod, "")) or None, "costume": {}, "cues": [], "lines": [], "effects": [], "acting": {}, "version": 0, "takes": [], "camera": cam, "part": part, "source": x.get("source"), "story_shot": x["id"]})
        scenes.append({"id": s["id"], "place": s["location"], "shots": len(shots) - n0, "seconds": round(sum(q["seconds"] for q in shots[n0:]), 1)})
    if not shots: raise ValueError("no scenes or action were found in the script")
    missing = [c for c in sorted(names) if people and c.upper() not in people]; unused = [c for c in people if not any(c in q["characters"] for q in shots)]
    # segments end where a scene ends, near segment_minutes
    groups, cur = [], []
    for i, q in enumerate(shots):
        cur.append(q); last = i == len(shots) - 1 or shots[i + 1]["scene_id"] != q["scene_id"]
        if last and sum(z["seconds"] for z in cur) >= .7 * 60 * segment_minutes: groups.append(cur); cur = []
    if cur: groups.append(cur)
    total = round(sum(q["seconds"] for q in shots), 6); proj = P.create(root, title, "short_film", 10, spec=sp, shot_max_seconds=longest)
    b = proj.data["bible"]; os.makedirs(os.path.join(root, "refs"), exist_ok=True)
    def keep(name, src):
        dst = os.path.join("refs", key(name) + os.path.splitext(src)[1].lower()); shutil.copyfile(src, os.path.join(root, dst)); return dst
    for c in sorted({c for q in shots for c in q["characters"]}): b["characters"][c] = {"name": c, **({"identity_refs": [keep(c, people[c])]} if c in people else {})}
    for e in sorted({q["environment"] for q in shots}): b["environments"][e] = {"name": e.replace("_", " "), **({"plate": keep("place_" + e, places[e])} if e in places else {})}
    for l in sorted({q["lighting"] for q in shots if q["lighting"]}): b["lighting"][l] = {"name": l.replace("_", " ")}
    proj.data["segments"] = []; said = {s["id"]: s for s in a["scenes"]}
    for i, g in enumerate(groups, 1):
        sid = "S%02d" % i; ids = list(dict.fromkeys(q["scene_id"] for q in g))
        for j, q in enumerate(g, 1): q["id"] = "%s-SH%03d" % (sid, j)
        proj.data["segments"].append({"id": sid, "index": i, "title": " / ".join(said[z]["location"].title() for z in ids[:3]), "summary": " ".join(e["text"] for z in ids for e in said[z]["elements"] if e["type"] == "action")[:600],
                                      "target_seconds": round(sum(q["seconds"] for q in g), 6), "shots": g, "version": 0, "renders": [], "status": "planned"})
    proj.data["target_seconds"] = total; proj.save()
    notes = [n["what"] for n in a["consistency"]] + [n["what"] for n in a["pacing"].get("notes", [])]
    if target_minutes and total < 60 * target_minutes - 15: notes.append("The script plays about %.1f minutes at this pace; %.0f were asked for. Nothing was added to fill it." % (total / 60, target_minutes))
    return proj, {"title": title, "scenes": scenes, "shots": len(shots), "seconds": total, "segments": len(groups), "characters": [{k: c[k] for k in ("name", "lines", "scenes", "first_scene", "last_scene")} for c in a["characters"]], "genre": a["genre"], "tone": a["tone"], "acts": [{k: x[k] for k in ("act", "scenes", "est_minutes")} for x in a["acts"]],
                  "references": {"characters_without_picture": missing, "pictures_nobody_uses": unused, "places_without_picture": lost}, "notes": notes}
