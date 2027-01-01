"""The video models VISTA can send a shot to. None is required; each says whether it can take the shot.
An engine is a production generator (generate(packet, output)) with can(packet) -> None or the reason it cannot."""
import gc
import os

import cv2
import numpy as np

MOVES = {"tracking": "arc_right", "static": "locked"}


class Command:
    """The model behind CREATORONE_GENERATOR_CMD, e.g. CreatorOne's own v5a. starts: give it the place's picture when no shot comes before."""
    def __init__(self, name, command, starts=True):
        from creatorone_runtime.generator import CommandGenerator
        self.name, self.g, self.starts = name, CommandGenerator(command), starts

    def can(self, packet): return None

    def generate(self, packet, output):
        plate = (packet.get("environment") or {}).get("plate")
        if self.starts and not packet.get("first_frame_anchor") and plate: packet = dict(packet, first_frame_anchor=plate)
        return self.g.generate(packet, output)


class PictureMemory:
    """creatorone_memory: a moving camera through the place's own picture, detail kept to the end. People in it breathe; they do not act (see Acting)."""
    name = "picture_memory"
    knobs = {"shake": [0.], "every": [1]}                                         # what VISTA may change when a take is not good: how much the camera is shaken by hand, and how many frames each drawing is held

    def __init__(self, depth_dir=None): self.dir, self.cache = depth_dir, {}

    def can(self, packet):
        p = (packet.get("environment") or {}).get("plate")
        if not p or not os.path.isfile(p): return "this place has no picture"
        if self.dir and os.path.isfile(self._saved(p)): return None
        return None if os.environ.get("CREATORONE_MOGE_WEIGHTS") else "no depth for this picture and no depth model"

    def _saved(self, p):
        import hashlib
        return os.path.join(self.dir or os.path.dirname(p), "depth_%s.npz" % hashlib.sha256(open(p, "rb").read()).hexdigest()[:16])

    def generate(self, packet, output):
        from creatorone_memory import depth
        from creatorone_memory.__main__ import render
        p = packet["environment"]["plate"]; W, H = packet["width"], packet["height"]; im = cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2RGB); s = max(W / im.shape[1], H / im.shape[0])
        im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC); y, x = (im.shape[0] - H) // 2, (im.shape[1] - W) // 2; im = np.ascontiguousarray(im[y:y + H, x:x + W]); f = self._saved(p)
        if not os.path.isfile(f):
            w = min(W * 7 // 10, 896) // 14 * 14; d, fl = depth.estimate(cv2.resize(im, (w, max(14, round(w * H / W / 14) * 14)), interpolation=cv2.INTER_AREA)); os.makedirs(os.path.dirname(f), exist_ok=True); np.savez_compressed(f, d=d, f=fl); depth.__dict__.pop("_MODEL", None); gc.collect()      # a big model; the picture is only measured once
        z = np.load(f); d = cv2.resize(z["d"], (W, H), interpolation=cv2.INTER_LINEAR); want = MOVES.get(packet.get("camera"), packet.get("camera")) or "push_in"; seed = packet["seed"] % 2 ** 31
        from creatorone_memory.moves import fit
        from creatorone_memory.scene import SceneMemory
        mem = SceneMemory(im, d, float(z["f"])); room = {}                          # a picture with little room for the asked move gets the one it has most room for
        for m in [want] + [m for m in ("push_in", "arc_right", "arc_left") if m != want]:
            room[m] = fit(mem, m, int(packet["seconds"] * packet["fps"]), packet["fps"], seed)[2]["size"]
            if m == want and (room[m] >= .5 or want == "locked"): break
        st = packet.get("settings") or {}; mv = max(room, key=lambda m: room[m] if m != want else room[m] * 1.5); r = render(im, d, float(z["f"]), packet["seconds"], output, mv, packet["fps"], seed, crf=int(st.get("quality", 16)), shake=float(st.get("shake", 0.)), every=int(st.get("every", 1)))
        return {"carry": {"move": r["move"]}}


class Acting:
    """creatorone_memory's photo rig. A shot must come with a prepared rig: (packet, output) -> None. Automatic cut-outs are not built yet."""
    name = "acting"

    def __init__(self, rigs): self.rigs = rigs                                       # {story shot id: function}

    def can(self, packet): return None if packet.get("story_shot") in self.rigs else "no prepared rig for this shot"

    def generate(self, packet, output): self.rigs[packet["story_shot"]](packet, output); return {}


class SceneCode:
    """3D Studio's code-built scenes (studio3d/codescene): VISTA's shot -> scene plan -> scene script -> checked preview -> film.
    Takes shots whose people and creatures all have 3D models, or shots of a place with no one in it."""
    name = "scene_code"
    knobs = {"samples": [16, 32]}

    def can(self, packet):
        from studio3d import studio
        cast = [c for c in (packet.get("characters") or []) if isinstance(c, dict)]
        if any(not (c.get("model") or c.get("model_file") or c.get("glb")) for c in cast): return "someone in this shot has no 3D model yet"
        return studio.check()

    def generate(self, packet, output):
        from studio3d import studio
        from studio3d.codescene.plan import from_shot
        plan = packet.get("scene_plan") or from_shot(packet)
        r = studio.draw_plan(plan, output)
        return {"carry": {"scene_script": r["script"], "rounds": r["rounds"], "unplaced": plan.get("unplaced", [])}}



class CreatorOneModel:
    """CreatorOne's own video model through its contract (creatorone_model): VISTA sends the shot, the model sends back the video,
    its frame times, what it used and what it could not use. A shot with a 3D Studio render ("guide_video") is followed frame by frame."""
    name = "creatorone_model"
    knobs = {"guide_strength": [.85, .7, .5], "guide_hold": [1., .6, 0.], "guide_pool": [1, 2], "steps": [20, 30]}      # first of each is the default: held guide, fine steering (measured Jan 1: end-of-video drift 14.1 -> 6.8, sharper 35 -> 56)

    def can(self, packet):
        if not os.path.isfile(os.environ.get("CREATORONE_MODEL_BUNDLE", "")): return "CREATORONE_MODEL_BUNDLE does not point at a trained model"
        if not (packet.get("first_frame_anchor") or (packet.get("environment") or {}).get("plate") or packet.get("guide_video")): return "the model needs a first picture or a guide video"
        return None

    def generate(self, packet, output):
        from creatorone_model import generate
        st = packet.get("settings") or {}; guide = packet.get("guide_video")
        start = packet.get("first_frame_anchor") or (packet.get("environment") or {}).get("plate") or ""
        refs = [dict(kind="character", path=p, name=c) for c, p in (packet.get("character_refs") or {}).items() if p and os.path.isfile(p)]
        r = generate(dict(output=output, task="video_to_video" if guide else "image_to_video", prompt=packet.get("prompt", ""), seconds=float(packet["seconds"]),
                          start_image=start if not guide else "", guide_video=guide or "", guide_strength=float(st.get("guide_strength", .85)), guide_hold=float(st.get("guide_hold", 1.)), guide_pool=int(st.get("guide_pool", 1)), steps=int(st.get("steps", 20)),
                          seed=int(packet.get("seed", 0)), camera=str(packet.get("camera") or ""), motion=str(packet.get("direction") or ""), references=refs,
                          out_width=int(packet.get("width", 0) or 0), out_height=int(packet.get("height", 0) or 0)))
        if r["status"] != "ok": raise RuntimeError("CreatorOne model: %s" % r["error"])
        return {"model_reply": {k: r[k] for k in ("frames", "fps", "seconds", "native_width", "native_height", "timings", "model", "used", "ignored")}}

class Router:
    """Best engine first, by how its takes have done in reviews of this production; ties keep the given order."""
    def __init__(self, engines, memory): self.engines, self.memory = list(engines), memory

    def order(self, packet):
        ok, no = [], {}
        for e in self.engines:
            why = e.can(packet); (ok.append(e) if why is None else no.__setitem__(e.name, why))
        kind = "people" if packet.get("characters") else "place"
        return sorted(ok, key=lambda e: -round(self.memory.trust("engine", e.name, kind), 2)), no
