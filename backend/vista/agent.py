"""The one agent. It plans, sends shots to video models, has every take reviewed, corrects, remembers and answers questions."""
import json
import os
import re
import time

import cv2
import numpy as np

from creatorone_runtime import continuity, pipeline, project as P, qc
from .judges import Judges
from .learning.whole import Learned
from .experience import Experience
from .lessons import Lessons
from .memory import SAME_PERSON, ProductionMemory
from .reasoning import guard, scatter
from .understanding.configuration.config import Config
from .understanding.embeddings import builtin, models
from .understanding.pipeline import build_memory


def _rgb(p, side=0):
    im = cv2.imread(p)
    if im is None: raise ValueError("cannot read the picture %s" % p)
    if side and min(im.shape[:2]) > side: s = side / min(im.shape[:2]); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


class Vista(Learned):
    def __init__(self, root, engines=(), mode="fast", magnus_dir=None, config=None, tries=3, say=lambda *_: None, private=None, **brain):
        """private: the folder with VISTA's own memory and brain, kept outside the code (or VISTA_PRIVATE). Without it VISTA still produces, but learns nothing beyond this production."""
        self.root = os.path.abspath(root); self.film = os.path.join(self.root, "film"); self.memory = ProductionMemory(self.root); self.lessons = Lessons(self.memory); self.experience = Experience(self.memory); self.tries, self.say = tries, say
        self.cfg = config or Config.for_mode(mode, data_dir=os.path.join(self.root, "understanding"), llm_backend="none"); self.judges = Judges(self.cfg, magnus_dir)
        learned = os.path.join(os.path.dirname(os.path.abspath(__file__)), "learned.json")
        if os.path.exists(learned): self.lessons.load(learned)                              # every production starts from the best approved video
        from .engines import Router
        self.router = Router(engines, self.memory)
        if private or os.environ.get("VISTA_PRIVATE"): self.wake(private, **brain)

    # ------------------------------------------------------------ plan
    @property
    def project(self): return P.Project.load(self.film)

    def plan(self, script, title="Untitled", references=None, **kw):
        from .planning import plan
        proj, rep = plan(self.film, title, script, references, **kw); rep["references"]["read"] = {c: self.learn_person(c, p) for c, p in ((references or {}).get("characters") or {}).items()}
        self.memory.note("plan", **rep); return rep

    # ------------------------------------------------------------ references
    def _person_in(self, im):
        b, s, l = (models if models.on_disk("detector", self.cfg) else builtin).detect([im], self.cfg)[0]; k = [i for i, x in enumerate(l) if x == "person"]; b, s = b[k], s[k]
        if not len(b): return None
        x0, y0, x1, y1 = b[int(np.argmax(s))].astype(int); crop = im[y0:y1, x0:x1]; v = models.dino_images([crop], self.cfg)[0]; return v / max(np.linalg.norm(v), 1e-9)

    def learn_person(self, name, picture):
        """Read a character picture: what it shows, and what this person looks like, so they can be recognised in footage."""
        im = _rgb(picture, 384); v = next((x for x in (self._person_in(_rgb(picture, z)) for z in (384, 540, 720, 300)) if x is not None), None)      # a lowered face is found at one size and missed at another
        if v is not None: self.memory.person(name.upper(), v)
        return {"shows": models.caption([im], self.cfg)[0], "face_found": v is not None}

    # ------------------------------------------------------------ voices (creatorone_voice)
    def voices(self, gallery_root=None):
        """The production's voice library: one place every scene asks for a character's voice."""
        from creatorone_voice import Gallery, VoiceLibrary
        return VoiceLibrary(self.root, Gallery(gallery_root or os.environ.get("CREATORONE_VOICE_GALLERY") or os.path.join(self.root, "voice_gallery")))

    def cast_voice(self, character, voice, **kw):
        """Cast a voice to a character for the whole film; written into the film bible so every shot's packet carries it."""
        lib = self.voices(kw.pop("gallery_root", None)); proj = P.Project.load(self.film) if os.path.isdir(self.film) else None
        spec = lib.cast(character, voice, bible=proj.data["bible"] if proj else None, **kw)
        if proj: proj.save()
        self.memory.note("cast_voice", character=character.upper(), voice=spec.get("id"), license=spec.get("license"), author=spec.get("author")); return spec

    def score(self, scenes, theme=None):
        """Plan and make the film's music: one cue per scene from its emotion, action and length, all in one theme (key, tempo family, instruments)."""
        from creatorone_music.studio import MusicStudio
        ms = MusicStudio(self.root)
        if theme or not ms.d["theme"]: ms.set_theme(**(theme or {}))
        r = ms.score_film(scenes); self.memory.note("score", theme=ms.d["theme"], cues=[(x["scene"], x["status"]) for x in r]); return r

    def perform(self, character_glb, motion_bvh, out_glb, **kw):
        """Put recorded motion on a character (3D Studio mocap). The measured report (proportions kept, foot slide) goes to memory."""
        from studio3d.mocap import retarget
        r = retarget(motion_bvh, character_glb, out_glb, **kw)
        self.memory.note("mocap", character=os.path.basename(character_glb), motion=r["source"]["bvh"], frames=r["frames"], foot_slide_mm=r["planted_foot_slide_mm_per_frame"], length_change=r["bone_length_change_max"])
        return r

    def perform_from_video(self, video, character_glb, out_glb, work, **kw):
        """Motion capture from a video of one person (fixed camera): MediaPipe pose -> Bloodshot body fit -> our retarget with foot lock."""
        from studio3d.video_mocap import from_video
        r = from_video(video, character_glb, out_glb, work, **kw)
        self.memory.note("video_mocap", video=os.path.basename(video), character=os.path.basename(character_glb), found=r["observe"]["found_share"],
                         kept=r["observe"]["kept_pictures"], frames=r["frames"], foot_slide_mm=r["planted_foot_slide_mm_per_frame"])
        return r

    # ------------------------------------------------------------ Bloodshot (code-first films, timeline, sound mastering)
    def film_check(self, film, params=None):
        """Bloodshot's own pre-render check of a film (motion, layout, contrast, sound). Goes to memory."""
        from studio3d import bloodshot as B
        r = B.lint(film, params)
        self.memory.note("bloodshot_check", film=os.path.basename(film), clean=r.get("clean"), frames=r.get("frames"), defects=len(r.get("defects") or []),
                         sound_ok=(r.get("audio_qa") or {}).get("passed")); return r

    def render_film(self, film, out, size=(1920, 1080), params=None, check=True):
        """(Built-in films are laid out for 1920x1080; Bloodshot's own verifier refuses other sizes for whole-film renders.)"""
        """Render a Bloodshot film with its own sound on this machine (CPU works, a GPU is used when there is one).
        Checked first; a film that fails its check is not rendered."""
        from studio3d import bloodshot as B
        if check:
            c = self.film_check(film, params)
            if not c.get("clean"): raise RuntimeError("the film failed its check: %s" % (c.get("first_defect") or c.get("defects"))[:300])
        r = B.render(film, out, size=size, params=params); self.memory.note("bloodshot_render", film=os.path.basename(film), video=out, seconds=r["seconds_to_render"]); return r

    def render_job(self, film, frames=None, width=1280, height=720, fps=30, preset="draft", params=None, chunk=24):
        """The OmniRender job for a Bloodshot film, split across render machines (submit it through /api/omnirender/<mode>/jobs).
        frames: the film's own length at this frame rate unless given."""
        from studio3d import bloodshot as B
        if frames is None: frames = B.lint(film, params, fps=fps)["frames"]
        sc = {"id": "film", "frames": int(frames), "film": film}
        if params: sc["params"] = dict(params)
        return {"title": "Bloodshot " + film, "engine": "bloodshot", "preset": preset, "width": width, "height": height, "fps": fps, "chunk": chunk, "scenes": [sc]}

    def assemble(self, clips, out, master=True, rate="30", target_lufs=-16, engine="ffmpeg"):
        """Put finished shots (movies, with their sound) on one Bloodshot timeline in order, balance the loudness of the
        whole timeline, and export one movie. What was measured goes to memory."""
        import tempfile
        from studio3d import bloodshot as B
        d = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(out)))
        pj = os.path.join(d, "timeline.json"); B.timeline(list(clips), pj, rate=rate)
        if master:
            mj = os.path.join(d, "mastered.json"); B.master(pj, mj, target=target_lufs); pj = mj
        before = B.loudness(pj); r = B.project_render(pj, out, engine=engine)
        lo = B._json(before); r.update(project=pj, predicted_lufs=lo.get("predicted_lufs", lo.get("integrated_lufs")), true_peak_dbtp=lo.get("predicted_project_dbtp", lo.get("true_peak_dbtp")))
        self.memory.note("assemble", clips=[os.path.basename(c) for c in clips], video=out, seconds=r["seconds_to_render"], lufs=r["predicted_lufs"]); return r

    # ------------------------------------------------------------ self-review
    def self_review(self, project, video, film, intent, track, take=1, page=None, **about):
        """Watch a finished film against what was planned, put it on record, and write the progress page. about: script, hear, edit_problems, fps for watch(); scene, settings, models, refs, intended for the record.
        Approves nothing: that needs the director."""
        from . import dashboard, watch
        rec = {k: about.pop(k) for k in ("scene", "settings", "models", "refs", "intended") if k in about}; rec.setdefault("settings", self.experience.settings(project)); seen = watch.watch(film, intent, track, **about); self.experience.record(project, video, seen, take=take, **rec)
        with open(page or os.path.join(self.root, "progress.html"), "w", encoding="utf-8") as f: f.write(dashboard.page(self.experience, project, video))
        return seen

    # ------------------------------------------------------------ footage
    def watch(self, path, label=None, shot=None, take=None):
        """Read a film into memory. Finished steps are kept, so asking twice costs nothing."""
        return self.memory.add(build_memory(path, self.cfg, video_id=None), label or os.path.basename(path), shot, take)

    def ask(self, question):
        """Answers only from memory, with where each answer comes from. Says so when it does not know."""
        known = {r["name"] for r in self.memory.rows("SELECT DISTINCT name FROM People")}; cast = set(self.project.data["bible"]["characters"]) if os.path.isdir(self.film) else set()
        asked = [w for w in re.findall(r"(?<!^)(?<![.?!] )\b[A-Z][a-zA-Z'-]+", question) if w.upper().split("'")[0] not in known]
        for w in asked:                                                                  # a name it cannot recognise is said so, never answered with whoever looks closest
            n = w.upper().split("'")[0]; return {"answer": None, "why": "%s is in the script but VISTA has not learned what they look like (no face could be read in their picture)" % w if n in cast else "nobody called %s is known in this production" % w, "evidence": []}
        q = question.lower(); names = [r["name"] for r in self.memory.rows("SELECT DISTINCT name FROM People")]; who = next((n for n in names if n.lower() in q), None)
        if not self.memory.rows("SELECT 1 FROM Footage LIMIT 1"): return {"answer": None, "why": "no footage has been watched yet", "evidence": []}
        rest = q.replace(who.lower(), "a person") if who else q; hits = self.memory.search(models.clip_texts(["a photo of " + rest.replace("when does", "").replace("where is", "").replace("?", "").strip()], self.cfg)[0], 8)
        if who:
            seen = self.memory.seen(who)
            if not seen: return {"answer": None, "why": "%s has not been recognised in any footage" % who, "evidence": []}
            inside = [h for h in hits if any(s["film"] == h["film"] and s["start"] < h["end"] and s["end"] >= h["start"] for s in seen)]
            if any(w in q for w in ("when", "where", "which", "hold", "writ", "draw", "talk", "walk", "run")) and len(rest.split()) > 5 and inside: return {"answer": "%s, %.0f-%.0f s: %s" % (inside[0]["film"], inside[0]["start"], inside[0]["end"], inside[0]["words"]), "evidence": inside[:3]}
            return {"answer": "; ".join("%s %.0f-%.0f s" % (s["film"], s["start"], s["end"]) for s in seen), "evidence": seen}
        return {"answer": "%s, %.0f-%.0f s: %s" % (hits[0]["film"], hits[0]["start"], hits[0]["end"], hits[0]["words"]), "evidence": hits[:3]}

    # ------------------------------------------------------------ review
    def review(self, video, prompt="", others=(), start=None, seconds=None, people=(), camera=None, lighting="", spec=None, shot=None, take=None, **more):
        q = dict(video=video, prompt=prompt, others=list(others), start=start, seconds=seconds, people=list(people), camera=camera, lighting=lighting, spec=spec, **more)
        g = guard(scatter(q, self.judges.all()), lambda m: self.memory.trust("judge", m))
        if q.get("must_act") and g["verdict"] == "pass" and not any(r["model"] == "acting" and r["choice"] for r in g["rows"]): g.update(verdict="ask", not_checked="the script asks for an action here and nothing has checked that it happens")
        self.memory.review(shot or os.path.basename(video), take, g["verdict"], g); return g

    def decide(self, shot, good):
        """The director's word on the last reviewed take. Judges that agreed gain trust, the others lose it."""
        r = self.memory.reviews(shot)
        if not r: raise KeyError("nothing has been reviewed for %s" % shot)
        for x in r[-1]["detail"]["rows"]:
            if x["choice"] in ("pass", "fail"): self.memory.record("judge", x["model"], (x["choice"] == "pass") == bool(good))
        self.memory.note("director", shot=shot, good=bool(good))

    # ------------------------------------------------------------ produce, review, correct
    def _question(self, proj, seg, sh, take):
        E = proj.data["bible"]["environments"]; env = E.get(sh.get("environment"), {}); say = lambda x: "%s: %s" % (E.get(x.get("environment"), {}).get("name", ""), x["prompt"])       # where it is, then what happens
        plate = proj.abspath(env["plate"]) if env.get("plate") else None
        return dict(video=proj.abspath(take["path"]), prompt=say(sh), others=list(dict.fromkeys(say(x) for _, x in proj.all_shots() if x.get("environment") != sh.get("environment")))[:12], start=plate, seconds=sh["seconds"], people=sh["characters"], camera=None, lighting=sh.get("lighting") or "", spec=proj.spec, draft=True, must_act=bool(sh["characters"]) and sh.get("source") == "action", **(self.extra(sh) if getattr(self, "extra", None) else {}))

    def make_shot(self, proj, seg, sh):
        """Up to `tries` takes. A refused take is never deleted; the next goes to another model if there is one, or the same with a new seed."""
        used, last, first, change, tried, done = [], None, None, None, [], []
        for n in range(self.tries):
            pk = dict(continuity.packet(proj, seg, sh), story_shot=sh.get("story_shot"), camera=sh.get("camera")); order, cannot = self.router.order(pk)
            if not order: raise RuntimeError("no video model can make %s: %s" % (sh["id"], cannot))
            e = change[0] if change else next((e for e in order if e.name not in used), order[0]); used.append(e.name); now = dict(change[1]) if change else self.known_settings(e)
            eng = _Extra(e, story_shot=sh.get("story_shot"), camera=sh.get("camera"), settings=now, direction=sh.get("direction")); t = pipeline.generate_shot(proj, eng, seg, sh, end_anchor=False); proj.save()
            g = self.review(shot=sh["id"], take=t["version"], **self._question(proj, seg, sh, t)); own = self.watched.pop(proj.abspath(t["path"]), None); faults = sorted((own or {}).get("faults", {}))
            last = dict(take=t["version"], engine=e.name, settings=now, verdict=g["verdict"], against=g["against"], faults=faults, why=[r["reason"] for r in g["rows"] if r["choice"] == "fail"])
            if own is not None:                                                          # it saw for itself: what did the change do, and did what it remembered hold?
                where = "%s/%s" % (proj.data.get("title", ""), sh["id"])
                if change: done.append((change[2], change[3], change[4], [f for f in change[5] if f not in faults]))
                if change and not faults:                                                    # clean at last: each change that made a mistake go away gets the credit, even if it first uncovered another one
                    for k, v, o, gone in done: gone and self.outcome(e, where, k, v, o, gone, [])
                    last["change"] = dict(knob=change[2], value=change[3], cured={f: True for *_, g in done for f in g})
                elif change: last["change"] = dict(knob=change[2], value=change[3], cured=self.outcome(e, where, change[2], change[3], change[4], change[5], faults))
                else: self.held(e, where, now, faults)
            first = first or last; self.memory.record("engine", e.name, g["verdict"] == "pass", "people" if sh["characters"] else "place"); self.memory.note("take", shot=sh["id"], **last); self.say("take", dict(shot=sh["id"], **last))
            t["vista"] = {"verdict": g["verdict"], "engine": e.name, "settings": now, "faults": faults}; proj.save()
            if g["verdict"] == "pass" or (own is not None and not faults and g["verdict"] != "fail"): break       # nothing left that it can see: a person decides the rest
            q = self.next_change(e, faults, now, tried) if faults else None; change = None
            if q: tried.append(q); change = (e, {**now, q[0]: q[1]}, q[0], q[1], now.get(q[0], "default"), faults)       # one change at a time, on the same tool, so its effect can be known
        last["first_take"] = first["verdict"]
        if last["verdict"] != "pass":                                                    # nothing passed: keep the least bad take showing and call a person
            sh["needs_person"] = last["why"] or [g.get("not_checked", "too few checks could run")]; proj.save(); self.memory.note("needs_person", shot=sh["id"], why=sh["needs_person"])
        else: sh.pop("needs_person", None); proj.save()
        return last

    def produce(self, only=None):
        """Make every shot that has no reviewed take. Stopping and starting again carries on where it was."""
        proj = self.project; t = time.time(); out = []
        for seg, sh in list(proj.all_shots()):
            cur = proj.current_take(sh)
            if (only and sh["id"] not in only) or (not only and cur and cur.get("vista")): continue
            out.append(dict(shot=sh["id"], **self.make_shot(proj, seg, sh)))
        return {"made": len(out), "takes": sum(len(s["takes"]) for _, s in proj.all_shots()), "passed": sum(o["verdict"] == "pass" for o in out), "needs_person": [s["id"] for _, s in proj.all_shots() if s.get("needs_person")], "seconds": round(time.time() - t, 1), "shots": out}

    def continuity(self):
        """The whole film together: joins, loudness and drift (the production engine's own checks), and whether each character stays the same person."""
        proj = self.project; pipeline.render_all(proj); r = qc.run(proj, identity=False, voice=False, external=False); issues = list(r["issues"]); looks = {}
        for _, sh in proj.all_shots():
            if len(sh["characters"]) != 1: continue
            c, tk = sh["characters"][0], proj.current_take(sh); from .understanding.decoding.decode import frames_at
            v = [x for x in (self._person_in(f) for f in frames_at(proj.abspath(tk["path"]), [sh["seconds"] * a for a in (.1, .5, .9)], 384)) if x is not None]
            if v: m = np.mean(v, 0); looks.setdefault(c, []).append((sh["id"], m / np.linalg.norm(m)))
        same = {}
        for c, l in looks.items():
            ref = [np.frombuffer(x["vec"], np.float32) for x in self.memory.rows("SELECT vec FROM People WHERE name=?", (c,))] or [l[0][1]]
            for i, v in l:
                s = float(max(v @ x for x in ref)); same["%s in %s" % (c, i)] = round(s, 3)
                if s < SAME_PERSON: issues.append({"where": i, "problems": ["%s does not look like the approved %s (%.2f, needs %.2f)" % (c, c, s, SAME_PERSON)]})
        rep = {"status": "PASS" if not issues else "FLAG", "issues": issues, "same_person": same, "joins": r["joins_checked"], "cuts": r["cuts_checked"]}; self.memory.note("continuity", **rep); return rep

    def correct(self, report=None):
        """Send every shot a continuity report points at back for a new take. -> what was redone"""
        report = report or self.continuity(); proj = self.project; ids = {s["id"] for _, s in proj.all_shots()}; bad = []
        for i in report["issues"]:
            w = i["where"].replace("join ", "").split(" -> ")[-1]
            if w in ids and w not in bad: bad.append(w)
        res = self.produce(only=bad) if bad else {"made": 0, "shots": []}; self.memory.note("correction", asked=bad, result=[(s["shot"], s["verdict"]) for s in res["shots"]]); return res

    def export(self):
        """Join the film. Refuses while a shot still needs a person."""
        proj = self.project; open_ = [s["id"] for _, s in proj.all_shots() if s.get("needs_person") or not proj.current_take(s)]
        if open_: raise RuntimeError("not finished: %s" % ", ".join(open_))
        pipeline.render_all(proj); e = pipeline.export(proj); e["path"] = proj.abspath(e["export"]); self.memory.note("export", path=e["path"], status=e["status"], problems=e["problems"]); return e

    def status(self):
        return {"parts": models.status(self.cfg), "engines": [e.name for e in self.router.engines], "footage": len(self.memory.rows("SELECT 1 FROM Footage")), "people": [r["name"] for r in self.memory.rows("SELECT DISTINCT name FROM People")], "film": self.project.summary() if os.path.isdir(self.film) else None}


class _Extra:
    """Adds what the engine needs and the production packet does not carry."""
    def __init__(self, engine, **more): self.e, self.more, self.name = engine, more, engine.name

    def generate(self, packet, output): return self.e.generate(dict(packet, **self.more), output)
