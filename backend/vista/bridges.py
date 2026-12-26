"""VISTA's connections to the rest of CreatorOne. Each system keeps its own job; none of them is changed or copied here, and none is switched on in production.

  for_sacarr()      S.A.C.A.R.R. coordinates: VISTA registers as one of its agents, answers its tasks and gives work back as needs_correction
  OmniRender        a video model for VISTA's router that draws through any engine installed for OmniRender on this machine
  Studio3D          a video model for VISTA's router that draws in real 3D with 3D Studio (Blender, no graphics card); make_scene/film_scene: a picture to a full scene
                    (3D world, life, people, the tiger) filmed and judged in one go
  for_cinema()      Cinema Studios is where people edit: the cut as an EDL plus a note per shot saying what is wrong and what to try
  readiness()       what stands between VISTA and the 15-minute film, from tests and records, not from opinion
"""
import json
import os
import subprocess

from .watch import MARK


class SacarrAgent:
    name = "C1 VISTA"; handles = ["vista_review", "vista_advise", "vista_report", "vista_feedback"]

    def __init__(self, vista, project): self.v, self.p = vista, project

    def run(self, task, ctx):
        from . import report
        E, q = self.v.experience, task.params
        if task.type == "vista_feedback": return E.feedback(self.p, q["video"], q["take"], q["words"], q.get("second"), q.get("shot"), q.get("who"))
        if task.type == "vista_advise": return {"advice": E.advise(self.p)}
        if task.type == "vista_report": return {"report": report.write(E, self.p)[1]}
        V = E.videos(self.p)
        if not V: raise RuntimeError("VISTA has not watched anything in this project yet")
        short = E.unresolved(self.p); bad = sorted({s for u in short for s in json.loads(self._shots(V[-1]["id"], u["measure"]))}); objections = [f for f in E.heard(self.p) if f["good"] == 0 and (f["video"], f["take"]) == (V[-1]["video"], V[-1]["take"])]
        return {"verdict": "needs_correction" if short or objections else "waiting_for_director", "shots": sorted(set(bad) | {f["shot"] for f in objections if f["shot"] is not None}), "why": [u["measure"] for u in short] + [f["words"] for f in objections]}

    def _shots(self, gen, measure): return self.v.memory.rows("SELECT shots FROM Findings WHERE gen=? AND measure=?", (gen, measure))[0]["shots"]


def for_sacarr(sacarr, vista, project): sacarr.register(SacarrAgent(vista, project)); return sacarr


class OmniRender:
    """Only engines OmniRender itself reports as working are used. Jobs, users, Lite and Core stay with OmniRender's manager; this is the local drawing step."""
    def __init__(self, engine="memory_shot", settings=None): self.engine, self.settings, self.name = engine, dict(dict(width=1280, height=720, fps=24, supersample=1), **(settings or {})), "omnirender:" + engine

    def can(self, packet):
        from omnirender import engines
        if self.engine not in engines.ENGINES: return "OmniRender has no engine called " + self.engine
        return engines.ENGINES[self.engine].check() or (None if packet.get("omni_scene") else "no scene for OmniRender in this shot")

    def generate(self, packet, output):
        from omnirender.engines import ENGINES
        s, st = packet["omni_scene"], self.settings; n = int(s["frames"]); got = {}; p = None
        ENGINES[self.engine].render(s, st, packet.get("omni_assets", {}), list(range(n)), lambda i, im: got.__setitem__(i, im), lambda: False)
        if sorted(got) != list(range(n)): raise RuntimeError(f"OmniRender drew {len(got)} of {n} frames")
        h, w = got[0].shape[:2]; p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(st["fps"]), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", output], stdin=subprocess.PIPE)
        for i in range(n): p.stdin.write(got[i].tobytes())
        p.stdin.close()
        if p.wait(): raise RuntimeError("the frames could not be written as a film")
        return {"engine": self.name, "frames": n}


class Studio3D:
    """VISTA hands a shot to 3D Studio and gets the film back. packet["scene3d"] is the scene as studio3d/studio.py describes it."""
    name = "studio3d"

    def can(self, packet):
        from studio3d import studio
        return studio.problem(packet.get("scene3d")) or studio.check()

    def generate(self, packet, output):
        from studio3d import studio
        return studio.draw(packet["scene3d"], output)

    def make_scene(self, picture, world, moves=("drift",), live=None, depth=None, focal=None, detectors=False, anchors=None):
        """A whole scene, step one: the picture becomes a checked 3D world with its life found. -> log"""
        from studio3d import scene
        return scene.make_world(picture, world, moves, live, depth, focal, detectors, anchors)

    def film_scene(self, world, output, moves=("drift",), seconds=30, live=None, must=None, cast=None, width=1920, **kw):
        """A whole scene, step two: the world with its life, people and animals, filmed and judged by VISTA's measures. -> scores (passed at 80)"""
        from studio3d import scene
        return scene.film(world, output, list(moves), seconds, live, must, cast, width, **kw)


def for_cinema(ex, project, clips, folder, fps=24):
    """clips: file name of each shot of the newest video, in order. -> (edl path, notes path)"""
    from creatorone_camera.export import edl
    v = ex.videos(project)[-1]; S = v["observed"]
    if len(clips) != len(S): raise ValueError(f"{len(S)} shots are on record but {len(clips)} clips were given")
    os.makedirs(folder, exist_ok=True); e, t = os.path.join(folder, "cut.edl"), os.path.join(folder, "notes.txt"); why = [x for x in v["intended"] if "start" in x]; shots = [dict(shot_id=f"shot{s['shot']}", beat_kind=why[i]["why"] if i < len(why) and why[i].get("why") else "cut", move={"name": s["size"]}, lens={"focal_mm": 0}, frames=round((s["end"] - s["start"]) * fps)) for i, s in enumerate(S)]
    with open(e, "w") as f: f.write(edl(shots, clips, v["video"], fps))
    short = {k: x for k, x in v["measures"].items() if x < MARK[k.split(":")[0]]}; said = [f for f in ex.heard(project) if (f["video"], f["take"]) == (v["video"], v["take"])]
    with open(t, "w", encoding="utf-8") as f:
        for s, c in zip(S, clips):
            w = [k for k in short if isinstance(s.get(k.split(":")[0]), (int, float)) and s[k.split(":")[0]] < MARK[k.split(":")[0]]]; f.write(f"{c}: {s['who']}, {s['start']:.2f}-{s['end']:.2f} s. " + ("Short on: " + ", ".join(w) + ". " if w else "Nothing measured is short. ") + " ".join(f"Director: \"{q['words']}\"" for q in said if q["shot"] == s["shot"]) + "\n")
    return e, t


NEEDS = (("several scenes cut and heard as one film", "story"), ("same people across the whole film", "people"), ("lips follow new lines in each person's own voice", "voice"), ("people cut out of a new picture without hand work", "cutout"), ("picking up, putting down and passing objects", "objects"),
         ("two people together in one shot", "two"), ("walking and moving through a room", "walk"), ("a 60 second film approved by the director", "minute"), ("15 minutes made, watched and exported in one go", "fifteen"))


def readiness(proof):
    """proof: {key: (passed, where that was shown)}. Anything without proof is not ready; nothing is assumed. -> (ready, rows)"""
    rows = [dict(needs=n, ready=bool(proof.get(k, (False, ""))[0]), shown=proof.get(k, (False, "no test yet"))[1]) for n, k in NEEDS]; return all(r["ready"] for r in rows), rows
