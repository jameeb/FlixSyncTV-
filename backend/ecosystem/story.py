"""Story Intelligence Engine (CreatorOne Studios).

Reads the creator's own script and returns structure only: scenes, who speaks, acts, pacing, tone per scene,
character presence across the story, consistency warnings and a shot breakdown. It never writes, adds or changes
story content: every scene, character and line in the output comes from the script text.

Builds on the existing Script Intelligence heuristics (routes/script_intel_routes.py: genre, tone and theme
signals) and adds a screenplay parser. CPU only, no model calls.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Dict, List, Optional

from routes.script_intel_routes import GENRE_SIGNALS, TONE_SIGNALS, _count_signals, _top_themes

SLUG = re.compile(r"^\s*(?:\d+[A-Z]?\s+)?((?:INT|EXT|INT\./EXT|EXT\./INT|I/E)\.?)\s+(.+?)(?:\s+-\s+([A-Z][A-Z ]+))?\s*$")
SCENE_MARK = re.compile(r"^\s*(?:SCENE|Scene)\s*(\d+)?\s*[:.\-]\s*(.*)$")
CUE = re.compile(r"^\s*([A-Z][A-Z0-9 .'\-]{1,30}?)(\s*\((?:V\.O\.|O\.S\.|O\.C\.|CONT'D|CONT’D)\))*\s*$")
TRANSITION = re.compile(r"^\s*(?:FADE (?:IN|OUT|TO BLACK)|CUT TO|SMASH CUT TO|DISSOLVE TO|MATCH CUT TO)[:.]?\s*$", re.I)
PAREN = re.compile(r"^\s*\(.*\)\s*$")
NOT_CUES = {"FADE IN", "FADE OUT", "CUT TO", "THE END", "CONTINUED", "TITLE", "SUPER", "MONTAGE", "BACK TO SCENE",
            "LATER", "INTERCUT", "END CREDITS", "BLACK", "MORE"}

GENRE_TO_PROFILE = {"Action": "action_superhero", "Drama": "drama", "Horror": "horror", "Sci-Fi": "sci_fi",
                    "Fantasy": "fantasy_epic", "Romance": "drama", "Comedy": "comedy", "Thriller": "thriller",
                    "Mystery": "thriller", "Documentary": "drama", "Animation": "pure_anime", "Kaiju": "kaiju"}
ACTION_WORDS = re.compile(r"\b(fight|punch|kick|explod|chase|run|crash|strike|slash|fire|blast|attack|roar|charge|smash|leap|dodge)\w*", re.I)


def _new_scene(n: int, heading: str, int_ext: Optional[str], place: str, tod: Optional[str]) -> Dict:
    return {"number": n, "id": f"sc{n:03d}", "heading": heading.strip(), "int_ext": int_ext, "location": place.strip(),
            "time_of_day": tod.strip() if tod else None, "elements": []}


def parse_script(text: str) -> List[Dict]:
    lines = text.replace("\r\n", "\n").split("\n")
    scenes: List[Dict] = []
    cur: Optional[Dict] = None
    speaker: Optional[str] = None
    para: List[str] = []

    def flush_action():
        nonlocal para
        if para and cur is not None:
            cur["elements"].append({"type": "action", "text": " ".join(para).strip()})
        para = []

    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            flush_action()
            speaker = None
            continue
        m = SLUG.match(line)
        sm = SCENE_MARK.match(line) if not m else None
        if m or sm:
            flush_action()
            speaker = None
            if m:
                ie = m.group(1).upper().replace(".", "")
                place, tod = m.group(2), m.group(3)
                if tod is None and " - " in place:
                    place, tod = place.rsplit(" - ", 1)
                cur = _new_scene(len(scenes) + 1, line, ie, place, tod)
            else:
                cur = _new_scene(len(scenes) + 1, line, None, sm.group(2) or f"Scene {len(scenes) + 1}", None)
            scenes.append(cur)
            continue
        if TRANSITION.match(line):
            flush_action()
            if cur is not None:
                cur["elements"].append({"type": "transition", "text": line.strip()})
            continue
        if cur is None:  # text before the first heading becomes an opening scene
            cur = _new_scene(1, "OPENING", None, "Opening", None)
            scenes.append(cur)
        cm = CUE.match(line)
        if cm and line.strip() == line.strip().upper() and cm.group(1).strip() not in NOT_CUES \
                and len(line.strip().split()) <= 4 and not line.strip().endswith(":"):
            flush_action()
            speaker = cm.group(1).strip()
            continue
        if speaker:
            if PAREN.match(line):
                cur["elements"].append({"type": "parenthetical", "speaker": speaker, "text": line.strip()})
            else:
                el = cur["elements"]
                if el and el[-1]["type"] == "dialogue" and el[-1]["speaker"] == speaker:
                    el[-1]["text"] += " " + line.strip()
                else:
                    el.append({"type": "dialogue", "speaker": speaker, "text": line.strip()})
            continue
        para.append(line.strip())
    flush_action()
    return scenes


def _scene_metrics(sc: Dict) -> Dict:
    words_dialogue = sum(len(e["text"].split()) for e in sc["elements"] if e["type"] == "dialogue")
    words_action = sum(len(e["text"].split()) for e in sc["elements"] if e["type"] == "action")
    total = words_dialogue + words_action
    # rough screen time: ~ 1 page (≈ 180 words) per minute; dialogue reads faster than action plays
    est_s = round(max(8.0, words_dialogue / 2.6 + words_action / 1.4), 1)
    speakers = [e["speaker"] for e in sc["elements"] if e["type"] == "dialogue"]
    text_lower = " ".join(e["text"] for e in sc["elements"]).lower()
    tones = _count_signals(text_lower, TONE_SIGNALS)
    tone = [k for k, v in sorted(tones.items(), key=lambda kv: -kv[1]) if v > 0][:2] or ["Neutral"]
    return {"words": total, "dialogue_share": round(words_dialogue / total, 2) if total else 0.0,
            "est_seconds": est_s, "speakers": sorted(set(speakers)), "lines": len(speakers),
            "action_hits": len(ACTION_WORDS.findall(text_lower)), "tone": tone}


def _acts(scenes: List[Dict]) -> List[Dict]:
    """Three-act split by running screen time (25% / 50% / 25%), with the turning-point scenes named."""
    total = sum(s["metrics"]["est_seconds"] for s in scenes) or 1.0
    run = 0.0
    bounds = {1: [], 2: [], 3: []}
    for s in scenes:
        mid = (run + s["metrics"]["est_seconds"] / 2) / total
        act = 1 if mid < 0.25 else (2 if mid < 0.75 else 3)
        s["act"] = act
        bounds[act].append(s)
        run += s["metrics"]["est_seconds"]
    out = []
    for a, items in bounds.items():
        if not items:
            continue
        secs = sum(s["metrics"]["est_seconds"] for s in items)
        out.append({"act": a, "scenes": [s["id"] for s in items], "first_scene": items[0]["id"],
                    "last_scene": items[-1]["id"], "est_minutes": round(secs / 60, 1),
                    "share": round(secs / total, 2),
                    "dialogue_share": round(sum(s["metrics"]["dialogue_share"] for s in items) / len(items), 2),
                    "action_hits": sum(s["metrics"]["action_hits"] for s in items)})
    return out


def _pacing(scenes: List[Dict]) -> Dict:
    lens = [s["metrics"]["est_seconds"] for s in scenes]
    if not lens:
        return {}
    avg = sum(lens) / len(lens)
    notes = []
    long_ones = [s["id"] for s in scenes if s["metrics"]["est_seconds"] > 3 * avg and len(scenes) > 3]
    if long_ones:
        notes.append({"severity": 6, "what": f"Scenes {', '.join(long_ones)} run over three times the average scene length."})
    run = 0
    for s in scenes:
        run = run + 1 if s["metrics"]["dialogue_share"] > 0.85 else 0
        if run == 4:
            notes.append({"severity": 6, "what": f"Four dialogue-heavy scenes in a row end at {s['id']}."})
    return {"scene_count": len(lens), "avg_scene_seconds": round(avg, 1), "shortest": min(lens), "longest": max(lens),
            "notes": notes}


def _characters(scenes: List[Dict]) -> List[Dict]:
    pres = defaultdict(list)
    lines = Counter()
    for s in scenes:
        for sp in s["metrics"]["speakers"]:
            pres[sp].append(s)
        for e in s["elements"]:
            if e["type"] == "dialogue":
                lines[e["speaker"]] += 1
    out = []
    for name, sc in pres.items():
        acts = sorted({s.get("act") for s in sc})
        out.append({"name": name, "lines": lines[name], "scenes": len(sc), "first_scene": sc[0]["id"],
                    "last_scene": sc[-1]["id"], "acts": acts, "spans_story": acts == [1, 2, 3]})
    out.sort(key=lambda c: -c["lines"])
    return out


def _consistency(scenes: List[Dict], chars: List[Dict]) -> List[Dict]:
    notes = []
    names = [c["name"] for c in chars]
    for a in names:
        for b in names:
            if a < b and (a.replace(" ", "") == b.replace(" ", "") or (len(a) >= 3 and len(b) >= 3 and _close(a, b))):
                notes.append({"severity": 7, "kind": "name_variant",
                              "what": f"Speakers '{a}' and '{b}' look like the same character spelled two ways."})
    lead = chars[0]["name"] if chars else None
    if lead and len(scenes) >= 6 and 3 not in next(c for c in chars if c["name"] == lead)["acts"]:
        notes.append({"severity": 6, "kind": "lead_absent",
                      "what": f"The character with the most lines ({lead}) has no lines in the last act."})
    tod = defaultdict(set)
    for s in scenes:
        if s.get("time_of_day"):
            tod[s["location"].upper()].add(s["time_of_day"].upper())
    for s in scenes:
        if s["int_ext"] is None and s["heading"] != "OPENING":
            notes.append({"severity": 3, "kind": "heading", "what": f"{s['id']} has no INT./EXT. in its heading."})
            break
    return [n for n in notes if n["severity"] >= 6] + [n for n in notes if n["severity"] < 6]


def _close(a: str, b: str) -> bool:
    """Edit distance of exactly one (one letter added, dropped or changed)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(1 for x, y in zip(a, b) if x != y) == 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def shot_breakdown(scene: Dict, known: Optional[List[str]] = None) -> List[Dict]:
    """One shot per action paragraph; a dialogue run becomes a two-shot then singles on each speaker.
    Every description is the script's own text."""
    shots: List[Dict] = []
    k = 0
    els = scene["elements"]
    i = 0
    if els and els[0]["type"] != "action":
        k += 1
        shots.append({"id": f"{scene['id']}_s{k:02d}", "description": f"Establish {scene['location']}",
                      "characters": [], "beat": "establish", "source": "heading"})
    while i < len(els):
        e = els[i]
        if e["type"] == "action":
            k += 1
            pool = list(dict.fromkeys(list(scene["metrics"]["speakers"]) + list(known or [])))
            who = [sp for sp in pool if re.search(rf"\b{re.escape(sp)}\b", e["text"], re.I)]
            shots.append({"id": f"{scene['id']}_s{k:02d}", "description": e["text"], "characters": who,
                          "source": "action"})
            i += 1
        elif e["type"] in ("dialogue", "parenthetical"):
            run = []
            while i < len(els) and els[i]["type"] in ("dialogue", "parenthetical"):
                if els[i]["type"] == "dialogue":
                    run.append(els[i])
                i += 1
            sp = []
            for d in run:
                if d["speaker"] not in sp:
                    sp.append(d["speaker"])
            if len(sp) > 1:
                k += 1
                shots.append({"id": f"{scene['id']}_s{k:02d}", "description": f"{' and '.join(sp[:2])} in conversation",
                              "characters": sp[:2], "beat": "dialogue", "source": "dialogue"})
            for d in run:
                k += 1
                shots.append({"id": f"{scene['id']}_s{k:02d}", "description": f"{d['speaker']}: {d['text']}",
                              "characters": [d["speaker"]], "beat": "dialogue" if len(sp) > 1 else "emotional",
                              "source": "dialogue", "duration": round(max(2.0, len(d["text"].split()) / 2.6), 1)})
        else:
            i += 1
    return shots


def analyze(text: str, title: str = "Untitled") -> Dict:
    if not text or not text.strip():
        raise ValueError("Script is empty")
    scenes = parse_script(text)
    for s in scenes:
        s["metrics"] = _scene_metrics(s)
    acts = _acts(scenes)
    chars = _characters(scenes)
    lower = text.lower()
    genre_scores = _count_signals(lower, GENRE_SIGNALS)
    genre = max(genre_scores.items(), key=lambda kv: kv[1])[0] if any(genre_scores.values()) else "Drama"
    tone_scores = _count_signals(lower, TONE_SIGNALS)
    tone = [k for k, v in sorted(tone_scores.items(), key=lambda kv: -kv[1]) if v > 0][:3] or ["Neutral"]
    known = [c["name"] for c in chars]
    for s in scenes:
        s["shots"] = shot_breakdown(s, known)
    total_s = sum(s["metrics"]["est_seconds"] for s in scenes)
    return {
        "schema": "creatorone.story_intelligence/1",
        "title": title,
        "genre": genre, "genre_scores": genre_scores, "camera_profile": GENRE_TO_PROFILE.get(genre, "drama"),
        "tone": tone, "themes": _top_themes(lower),
        "est_runtime_minutes": round(total_s / 60, 1),
        "acts": acts, "pacing": _pacing(scenes), "characters": chars,
        "consistency": _consistency(scenes, chars),
        "scenes": scenes,
        "shot_count": sum(len(s["shots"]) for s in scenes),
        "note": "Structure only. Nothing in this breakdown was added to the script.",
    }
