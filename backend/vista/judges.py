"""The models VISTA asks about one take. Each looks at something different and says pass or fail with its measurement.
question = {video, prompt, others: prompts of other shots, start: start picture (path) or None, seconds, people: names expected, spec, actions, points, loud}
"""
import os
import sys

import cv2
import numpy as np

from .reasoning import LanguageModel, Unavailable
from .understanding.decoding.decode import iter_frames
from .understanding.embeddings import builtin, models

DETAIL, SUBJECT, STILL = .45, .80, .0002     # see docs/vista/TEST_RESULTS.md for how each was set


def _look(path, fps=2, side=256): return [f for _, f in iter_frames(path, fps, side)]


def _detail(im, w=480):
    g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY); g = cv2.resize(g, (w, round(w * g.shape[0] / g.shape[1])), interpolation=cv2.INTER_AREA); return float(np.abs(cv2.Laplacian(g, cv2.CV_32F)).mean())


def _verdict(ok, margin, reason, **e): return dict(choice="pass" if ok else "fail", confidence=float(np.clip(.5 + margin, .5, 1)), reason=reason, evidence=e)


class Judges:
    def __init__(self, cfg, magnus_dir=None): self.cfg, self.magnus_dir, self.extra = cfg, magnus_dir or os.environ.get("CREATORONE_MAGNUS_DIR"), {}      # extra: judges joined on later, such as the trained Evaluator

    def all(self):
        return {"file": self.file, "magnus": self.magnus, "sharpness": self.sharpness, "subject": self.subject, "movement": self.movement, "story": self.story, "people": self.people, "acting": self.acting, "physics": self.physics, "language_model": LanguageModel(self.cfg), **self.extra}

    def file(self, q):
        from creatorone_runtime import continuity
        if not q.get("spec"): raise Unavailable("no project settings to compare with")
        r = continuity.technical(q["video"], q["spec"], q.get("seconds")); p = [x for x in r["problems"] if x != "no audio stream"]        # sound is added when the film is joined
        if q.get("draft"): p = [x for x in p if not x.startswith("size")]
        return _verdict(not p, .5, "; ".join(p) or "opens, right length and speed")

    def magnus(self, q):
        """MAGNUS B.O.C.E.'s own checks and its own verdict rule, unchanged, from the ViMax package."""
        if not self.magnus_dir or not os.path.isdir(os.path.join(self.magnus_dir, "creatorone")): raise Unavailable("MAGNUS is not on this machine (set CREATORONE_MAGNUS_DIR)")
        if self.magnus_dir not in sys.path: sys.path.append(self.magnus_dir)
        from creatorone.qc import verdict
        from creatorone.videoagent_bridge import VideoAgentBridge
        issues = VideoAgentBridge().analyze(q["video"], {"id": "shot", "duration": q.get("seconds"), "lighting": q.get("lighting", ""), "camera_move": q.get("camera")})["issues"]
        v = verdict(issues); return dict(choice=v, confidence=.9 if v == "fail" else .6, reason="; ".join(i["message"] for i in issues) or "no issues", evidence={"issues": issues})

    def sharpness(self, q):
        F = _look(q["video"], side=0)
        if len(F) < 2: raise Unavailable("too short to judge")
        d = np.array([_detail(f) for f in F]); ref = _detail(cv2.cvtColor(cv2.imread(q["start"]), cv2.COLOR_BGR2RGB)) if q.get("start") else d[0]
        k = float(np.median(d[len(d) // 2:]) / max(ref, 1e-6)); return _verdict(k >= DETAIL, abs(k - DETAIL), "keeps %.0f%% of the %s detail in its second half (needs %.0f%%)" % (100 * k, "start picture's" if q.get("start") else "first frame's", 100 * DETAIL), kept=round(k, 3))

    def subject(self, q):
        F = _look(q["video"])
        if len(F) < 2: raise Unavailable("too short to judge")
        first = cv2.cvtColor(cv2.imread(q["start"]), cv2.COLOR_BGR2RGB) if q.get("start") else F[0]; e = models.clip_images([first] + F, self.cfg); s = e[1:] @ e[0]; m = float(np.percentile(s, 10))
        return _verdict(m >= SUBJECT, 2 * abs(m - SUBJECT), "stays %.2f like its start (needs %.2f)" % (m, SUBJECT), likeness=round(m, 3))

    def physics(self, q):
        """Moving subjects stay solid and keep existing: no vanishing mid-picture, no teleport, no 2x size jump (vista/physgeo/judge.py)."""
        from .physgeo.judge import verdict
        return verdict(q)

    def movement(self, q):
        """Only finds frozen or jumping pictures. It says nothing about acting: a whole-frame number cannot tell a good quiet scene from a stiff one."""
        F = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in _look(q["video"], 8, 180)]
        if len(F) < 4: raise Unavailable("too short to judge")
        w = F[0].shape[1]; v = np.array([np.linalg.norm(cv2.calcOpticalFlowFarneback(a, b, None, .5, 3, 15, 3, 5, 1.2, 0), axis=2).mean() / w for a, b in zip(F, F[1:])]); m = float(np.median(v)); jump = float(v.max() / max(m, 1e-6))
        if q.get("camera") == "static": return _verdict(True, 0, "asked to hold still; moves %.2f%% of its width a step" % (100 * m), speed=round(m, 5))
        if m < STILL: return _verdict(False, .4, "barely moves (%.3f%% of its width a step)" % (100 * m), speed=round(m, 5))
        return _verdict(jump < 25, .2, "moves steadily" if jump < 25 else "one jump %.0f times the usual step" % jump, speed=round(m, 5), jump=round(jump, 1))

    def story(self, q):
        """Does this take look more like its own words than like the other shots' words?"""
        o = [p for p in dict.fromkeys(q.get("others") or []) if p and p != q.get("prompt")]
        if not q.get("prompt") or not o: raise Unavailable("nothing to compare the words with")
        T = models.clip_texts([q["prompt"]] + o, self.cfg); s = T @ models.clip_images(_look(q["video"], 1), self.cfg).mean(0); gap = float(s[0] - s[1:].max())
        if s.max() < .20: raise Unavailable("the words describe nothing this test can see")
        return _verdict(gap > -.03, min(.4, 4 * abs(gap + .03)), "fits its own words %.3f, best other shot %.3f" % (s[0], s[1:].max()), gap=round(gap, 3))

    def people(self, q):
        n = len(q.get("people") or [])
        if not n: raise Unavailable("no people are named in this shot")
        F = _look(q["video"], 1, 480); seen = [len(builtin.faces(f)) for f in F]; share = float(np.mean([x >= 1 for x in seen]))
        if share == 0 and q.get("start") and not builtin.faces(cv2.cvtColor(cv2.resize(cv2.imread(q["start"]), (854, 480)), cv2.COLOR_BGR2RGB)): raise Unavailable("no face can be found in the start picture either (turned away or too small)")
        return _verdict(share >= .1, .3 if share >= .3 or share == 0 else .05, "a face is found in %.0f%% of the moments looked at" % (100 * share), share=round(share, 2))

    def acting(self, q):
        if q.get("points") is None or not q.get("actions"): raise Unavailable("no tracked body points or no action list for this shot")
        from creatorone_memory.acting_check import check
        r = check(q["points"], q["points_fps"], q["actions"], q.get("loud")); a = r["actions"]
        return _verdict(not r["issues"], .4, "%d of %d actions done" % (sum(x["done"] for x in a), len(a)) + ("; missing: " + ", ".join(i["message"] for i in r["issues"][:3]) if r["issues"] else ""), **r)
