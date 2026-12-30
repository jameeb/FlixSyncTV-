"""Turns a shot as VISTA describes it into a scene plan for writer.py.

VISTA's shot packet carries the words of the shot, the camera move it chose, the people and creatures in it
(with their 3D model files from the asset library, when they have one) and the place. This reads those and
lays out the scene; words it reads: city, street, forest, field, night, dusk, fog, smoke, fire, explosion,
collapse/falls/destroy, debris. Anything it cannot place is listed in plan["unplaced"] so nothing is dropped
without a word. A plan writer of your own can replace this (loop.CREATORONE_SCENE_WRITER_CMD fixes plans too)."""
import math
import re

MOVES = {
    "push_in": lambda d, h: [[0, 0, -d, h], [1, 0, -d * .55, h * .9]],
    "pull_out": lambda d, h: [[0, 0, -d * .55, h * .9], [1, 0, -d, h]],
    "orbit": lambda d, h: [[k / 6, d * math.sin(k / 6 * math.pi * .7 - .35), -d * math.cos(k / 6 * math.pi * .7 - .35), h] for k in range(7)],
    "arc_right": lambda d, h: [[k / 4, d * math.sin(k / 4 * .6), -d * math.cos(k / 4 * .6), h] for k in range(5)],
    "arc_left": lambda d, h: [[k / 4, -d * math.sin(k / 4 * .6), -d * math.cos(k / 4 * .6), h] for k in range(5)],
    "crane_up": lambda d, h: [[0, 0, -d, h * .4], [1, 0, -d * .9, h * 3]],
    "tracking": lambda d, h: [[0, -d * .6, -d * .7, h], [1, d * .6, -d * .7, h]],
    "locked": lambda d, h: [[0, 0, -d, h], [1, 0, -d, h]],
    "static": lambda d, h: [[0, 0, -d, h], [1, 0, -d, h]],
}
SKIES = {"night": ([12, 16, 28], .15), "dusk": ([190, 120, 90], .6), "day": ([150, 172, 196], 1.0)}


def from_shot(packet):
    words = " ".join(str(packet.get(k) or "") for k in ("prompt", "action", "description", "title")).lower()
    has = lambda *w: any(re.search(r"\b%s" % x, words) for x in w)
    seconds = float(packet.get("seconds", 4)); W, H = int(packet.get("width", 1280)), int(packet.get("height", 720))
    when = "night" if has("night", "midnight") else "dusk" if has("dusk", "sunset", "dawn") else "day"
    sky, light = SKIES[when]
    P = {"seconds": seconds, "fps": int(packet.get("fps", 24)), "width": W, "height": H, "samples": int((packet.get("settings") or {}).get("samples", 16)),
         "seed": int(packet.get("seed", 0)) % 2 ** 31, "sky": {"colour": sky, "strength": light, "fog": .5 if has("fog", "mist", "haze") else 0},
         "ground": {"colour": [58, 60, 56] if has("city", "street") else [62, 72, 50]}, "lights": [], "things": [], "unplaced": []}
    P["lights"].append({"kind": "sun", "angle": [62 if when != "day" else 45, 0, 35], "strength": 3.0 * light + .3, "colour": [255, 236, 214] if when == "day" else [255, 170, 120] if when == "dusk" else [150, 170, 255]})
    if has("city", "street", "downtown", "skyline"): P["things"].append({"kind": "city", "id": "city", "centre": [0, 40, 0], "windows": .9 if when == "night" else .3})
    # who is in the shot: each with a model file stands in the middle ground, spread across the frame
    cast = [c for c in (packet.get("characters") or []) if isinstance(c, dict)]
    big = has("kaiju", "monster", "titan", "giant")
    for i, c in enumerate(cast):
        f = c.get("model") or c.get("model_file") or c.get("glb")
        if not f: P["unplaced"].append("%s has no 3D model in the asset library" % c.get("name", "someone")); continue
        x = (i - (len(cast) - 1) / 2) * (6 if not big else 30); h = float(c.get("height_m") or (60 if big else 1.8))
        walk = has("walk", "run", "charge", "chase", "stomp", "advance")
        P["things"].append({"kind": "model", "id": c.get("name", "cast%d" % i), "file": f, "height": h, "at": [x, 0, 0],
                            **({"path": [[0, x, 0, 0], [seconds, x, h * (.8 if has("run", "charge", "chase") else .35), 0]]} if walk else {})})
    scale = 30 if big else 2
    if has("collapse", "falls", "destroy", "topple", "crumble"): P["things"].append({"kind": "tower", "id": "falling_tower", "at": [scale * 2.2, scale * 6, 0], "floors": 10, "width": 3 * scale / 2, "floor_h": .9 * scale, "falls_at": seconds * .3})
    if has("explosion", "explode", "blast"):
        P["things"] += [{"kind": "fire", "id": "blast", "at": [-scale * 2, scale * 5, 0], "size": [scale * 2, scale * 2, scale * 2.5], "start": seconds * .25},
                        {"kind": "debris", "id": "blast_debris", "at": [-scale * 2, scale * 5, scale], "start": seconds * .25, "speed": 6 * scale, "size": .1 * scale}]
    elif has("fire", "burn", "flame"): P["things"].append({"kind": "fire", "id": "fire", "at": [-scale * 2, scale * 5, 0], "size": [scale * 1.5] * 2 + [scale * 2]})
    if has("smoke", "dust", "ash"): P["things"].append({"kind": "smoke", "id": "smoke", "at": [scale * 2.5, scale * 7, 0], "size": [scale * 4, scale * 4, scale * 6], "start": 0.0})
    if has("debris", "rubble") and not has("explosion"): P["things"].append({"kind": "debris", "id": "debris", "at": [0, scale * 6, scale], "start": seconds * .3, "speed": 3 * scale, "size": .1 * scale})
    # the camera: the move VISTA chose, at a distance that fits the biggest thing in the shot
    move = {"tracking": "tracking", "static": "locked"}.get(packet.get("camera"), packet.get("camera") or "push_in")
    if move not in MOVES: P["unplaced"].append("camera move %r is new to 3D Studio: pushing in instead" % move); move = "push_in"
    tall = max([t.get("height", 1.8) for t in P["things"] if t["kind"] == "model"] or [1.8 if not big else 60])
    d, h = tall * (3.2 if not has("close", "close-up", "closeup") else 1.4), tall * (.55 if not has("low angle", "worm") else .12)
    path = [[k[0] * seconds, k[1], k[2], k[3]] for k in MOVES[move](d, h)]
    who = next((t["id"] for t in P["things"] if t["kind"] == "model"), None)
    P["camera"] = {"path": path, "look": who or [0, scale * 5, tall * .5], "lens": 35.0 if not has("close") else 50.0, "shake": .02 * tall if has("handheld", "shaky", "stomp", "quake") else 0}
    if packet.get("title_card"): P["titles"] = [{"text": str(packet["title_card"]), "at_time": .3, "hold": max(1.0, seconds - .6)}]
    return P
