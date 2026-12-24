"""The learned half of the one VISTA agent. vista.Vista is this plus the production it drives; there is no second system.

understand what is wanted -> plan -> direct -> make with CreatorOne's tools -> watch -> name the mistakes -> change one thing -> watch again -> keep what worked -> start the next production with it
"""
import hashlib
import json
import os
import re
import time

import numpy as np

from ..reasoning import Unavailable
from . import corpus
from .improver import Improver, sound
from .measures import FPS, KEYS, measure, read
from .mind import Mind
from .numbers import _x
from .store import Store

COMMON = ["a photo", "a scene from a film", "a person", "a room", "a street", "people talking", "a landscape", "an animal", "a city at night", "a face", "a forest", "a man", "a woman", "a car", "a building", "a crowd", "the sky", "a table", "a house", "someone walking"]     # what CLIP makes of words in general, so words and pictures can be compared
BLIND = ["acting and emotion", "faces and body language", "whether the story works", "lip sync"]


def fingerprint(paths):
    out = {}
    for p in paths:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            while b := f.read(1 << 20): h.update(b)
        out[os.path.basename(p)] = h.hexdigest()
    return out


class Learned:
    store = mind = improver = None; protected = (); eyes = None; watched = {}

    def wake(self, private=None, protected=(), eyes=None):
        """Give this VISTA its private memory and brain. eyes / words: how pictures and words become numbers (CLIP unless told otherwise)."""
        self.store = Store(private); self.mind = Mind(self.store); self.improver = Improver(self.store, self.lessons); self.protected = list(protected); self.eyes = eyes; self.watched = {}; self.judges.extra["own_eyes"] = self._as_judge
        for r in self.store.rows("SELECT video, area, good, words FROM Points WHERE good IS NOT NULL ORDER BY id"): self.lessons.note("all", f"{'Keep' if r['good'] else 'Fix'} ({r['area']}): \"{r['words']}\"", r["video"])       # what he said on earlier productions is a rule on this one
        return self

    def _awake(self):
        if not self.store: raise RuntimeError("VISTA has no private memory yet: wake(folder) or VISTA_PRIVATE")

    def see(self, frames):
        if self.eyes: return self.eyes[0](frames)
        from ..understanding.embeddings import models
        return models.clip_images(list(frames), self.cfg)

    def read_words(self, texts):
        if self.eyes: return self.eyes[1](texts)
        from ..understanding.embeddings import models
        return models.clip_texts(list(texts), self.cfg)

    # ------------------------------------------------------------ learn
    def learn(self, say=None, **kw):
        """Train the one brain on all footage on record, and his taste when there is enough of it. Protected files are fingerprinted before and after."""
        self._awake(); a = fingerprint(self.protected); r = self.mind.learn(say, **kw); taste = self.improver.taste()
        if fingerprint(self.protected) != a: raise RuntimeError("a protected file changed while VISTA was learning")
        self.memory.note("learned", run=r["run"], accepted=r["accepted"], why=r["why"]); return dict(r, taste=taste, protected_unchanged=sorted(a))

    def claims(self):
        """The only things VISTA may say it has learned, each with the record that proves it."""
        self._awake(); run = self.store.model("mind")[0]; q = self.store.rows("SELECT COUNT(*) n, COUNT(DISTINCT video) v FROM Reviews")[0]; F = self.fixes(); taste = self.store.model("taste")[0]
        return dict(brain=None if not run else dict(run=run["id"], fingerprint=run["sha"][:12], learned_from=run["data"], examined=run["result"]["holds"], skills=self.mind.levels(run["result"]["skills"])), reviews=q["n"], videos_reviewed=q["v"], corrections_that_worked_more_than_once=[f for f in F if f["state"] == "verified"], corrections_he_confirmed=sum(p["director"] == 1 for p in self.improver.pairs()), not_learned=BLIND + ([] if taste else ["his taste as a model: too few verdicts"]))

    # ------------------------------------------------------------ understand what is wanted
    def imagine(self, words=None, picture=None):
        """How a real film would shoot this, from the words or the picture alone."""
        self._awake(); m = self.mind._load()
        if picture is not None: return self.mind.imagine(self.see([picture]))
        t = self.read_words([words]); t0 = self.read_words(COMMON).mean(0); e = m["sight0"] + (t[0] - t0) * 1.6; e = e / np.linalg.norm(e) * np.linalg.norm(m["sight0"]) ** 0; return self.mind.imagine(e)

    def understand(self, request):
        """What he asked for, in parts, with what he always wants added and marked as such, and what is still unknown. Nothing is made up to fill a gap."""
        l = " ".join(request.split()); w = l.lower(); t = re.search(r"(\d+(?:\.\d+)?)\s*-?\s*(minutes?|mins?|seconds?|secs?|s)\b", w); sec = float(t[1]) * (60 if t[2][0] == "m" else 1) if t else None
        beats = [b.strip(" .") for b in re.split(r"(?<=[.!?])\s+|\s*;\s*|\bthen\b", l) if len(b.split()) > 2]; known = {r["name"] for r in self.memory.rows("SELECT DISTINCT name FROM People")}; who = [n for n in known if n.lower() in w]; sound_ = bool(re.search(r"\b(sound|music|voice|dialogue|says?|talk\w*|roar\w*|growl\w*)\b", w))
        ask = [q for q, no in (("how long it should be", sec is None), ("who or what is in it", not beats)) if no]; rules = [r["rule"] for r in self.lessons.rules("all")]; standing = []
        if self.store:
            for p in self.store.rows("SELECT words FROM Points WHERE area='length' ORDER BY id DESC LIMIT 1"): standing.append(p["words"])
        return dict(beats=beats, seconds=sec, people=who, wants_sound=sound_, his_rules=rules, standing=standing, not_said=ask)

    # ------------------------------------------------------------ direct
    def direct(self, project=None):
        """Go through the planned film and decide, shot by shot, how it is shot: pace, camera speed, light and length, from what real films do with such a scene. Lengths he set himself are never changed; the script's words never are."""
        self._awake(); proj = project or self.project; out = []
        for _, sh in proj.all_shots():
            v = self.imagine(sh["prompt"]); sh["direction"] = v; out.append(dict(shot=sh["id"], words=sh["prompt"][:80], **v))
        proj.save(); self.memory.note("directed", shots=len(out)); return out

    # ------------------------------------------------------------ watch what was made
    def critique(self, video, engine="", keep=True, piece=40):
        """Watch a finished video in pieces of five seconds with the one brain. -> the mistakes, where, how sure, what lies outside real footage, the real shots it is nearest to, and what VISTA cannot judge."""
        self._awake(); F = read(video); C, P = [], []
        for a in range(0, max(1, len(F) - 11), piece):
            f = F[a:a + piece]
            try: m, g = measure(f, True)
            except ValueError as e: P.append(dict(start=a / FPS, end=(a + len(f)) / FPS, not_judged=str(e))); continue
            C.append(dict(measures=m, signal=g, sight=corpus.seen(f, self.see))); P.append(dict(start=a / FPS, end=(a + len(f)) / FPS))
        U = self.mind.understand(C) if C else []; J = [p for p in P if "not_judged" not in p]
        for p, u in zip(J, U): p.update({k: v for k, v in u.items() if k != "z"})
        faults = {f: [round(p["start"], 1) for p in J if any(q["fault"] == f for q in p["faults"])] for f in corpus.FAULTS}; faults = {k: v for k, v in faults.items() if v}; areas = {}
        for p in J:
            for o in p["outside"]: a = areas.setdefault(o["area"], dict(pieces=0, worst=o)); a["pieces"] += 1; a["worst"] = max(a["worst"], o, key=lambda q: abs(q["steps"]))
        rep = dict(video=video, engine=engine, seconds=round(len(F) / FPS, 1), faults=faults, sure={f: max(q["sure"] for p in J for q in p["faults"] if q["fault"] == f) for f in faults}, outside_real_footage=areas, looks_made=round(float(np.mean([p["looks_made"] for p in J])), 2) if J else None, pieces=P, like=self.nearest(U[len(U) // 2]["z"]) if U else [], measures={k: float(np.median([c["measures"][k] for c in C])) for k in KEYS} if C else {}, not_judged=BLIND + [f"{p['start']:.0f}-{p['end']:.0f} s: {p['not_judged']}" for p in P if "not_judged" in p], brain=self.mind._m["run"])
        if keep:
            with self.store.db() as c: rep["id"] = c.execute("INSERT INTO Evaluations(video, model, report, at) VALUES(?,?,?,?)", (video, rep["brain"], json.dumps(rep), time.time())).lastrowid
        return rep

    def nearest(self, z, k=3):
        """The real shots VISTA understands as most like this one."""
        run = self.mind._load()["run"]
        if getattr(self, "_real", (None,))[0] != run: R = [c for c in self.store.clips("reference") if c["signal"] is not None]; self._real = (run, R, np.stack([u["z"] for u in self.mind.understand(R)])) if R else (run, [], np.zeros((0, len(z))))
        _, R, Z = self._real
        if not R: return []
        s = (Z @ z) / (np.linalg.norm(Z, axis=1) * np.linalg.norm(z) + 1e-9); return [dict(film=R[i]["film"], clip=R[i]["id"], likeness=round(float(s[i]), 2)) for i in np.argsort(-s)[:k]]

    def _as_judge(self, q):
        try: r = self.critique(q["video"], keep=False)
        except (RuntimeError, ValueError) as e: raise Unavailable(str(e))
        if not r["measures"]: raise Unavailable("too short to judge")
        f = r["faults"]; self.watched[q["video"]] = r; return dict(choice="fail" if f else "pass", confidence=max(.75, *r["sure"].values()) if f else .6, reason="; ".join(f"{k} at {', '.join('%g s' % x for x in v[:3])}" for k, v in f.items()) or "none of the mistakes it knows", evidence=dict(faults=f, sure=r["sure"], outside=list(r["outside_real_footage"])))

    def finished(self, video, engine, film=None):
        """Every finished video comes through here: stored as something that was made (never as a good example), watched, and the next change suggested."""
        n = corpus.made(self.store, video, engine, film or os.path.basename(video), "other", look=self.see); r = self.critique(video, engine); return dict(pieces=n, report=r, sound=sound(video), next=self.improver.next(r))

    # ------------------------------------------------------------ correct, and remember what worked
    def fixes(self, engine=None):
        """What has been tried on each tool against each mistake. 'verified' needs two different shots, with no failure since."""
        out = []
        for r in self.store.rows("SELECT * FROM Fixes" + (" WHERE engine=?" if engine else "") + " ORDER BY at", (engine,) if engine else ()):
            h, f = json.loads(r["helped"]), json.loads(r["failed"]); out.append(dict(engine=r["engine"], fault=r["fault"], knob=r["knob"], value=json.loads(r["value"]), old=json.loads(r["old"]), helped=h, failed=f, state="verified" if len(h) >= 2 and not f else "worked once" if h and not f else "does not hold" if h else "did not help"))
        return out

    def known_settings(self, engine):
        """What the next shot on this tool starts with."""
        return {f["knob"]: f["value"] for f in self.fixes(engine.name) if f["helped"] and not f["failed"]} if self.store else {}

    def next_change(self, engine, faults, now, tried):
        """One thing to change. What cured this mistake before comes first, then what has not been tried."""
        knobs = getattr(engine, "knobs", {}); F = self.fixes(engine.name); did = {(f["fault"], f["knob"], json.dumps(f["value"])) for f in F if not f["helped"] or f["failed"]}; cured = [(f["knob"], f["value"]) for f in F if f["fault"] in faults and f["helped"] and not f["failed"]]
        for k, v in cured + [(k, v) for k, L in knobs.items() for v in L]:
            if now.get(k) != v and (k, v) not in tried and not all((f, k, json.dumps(v)) in did for f in faults): return k, v
        return None

    def outcome(self, engine, shot, knob, value, old, before, after):
        """Record what one change did to the mistakes that were there. A cure that brings a new mistake is not a cure."""
        new = set(after) - set(before); out = {}
        for f in before:
            r = self.store.rows("SELECT * FROM Fixes WHERE engine=? AND fault=? AND knob=? AND value=?", (engine.name, f, knob, json.dumps(value))); h, x = (json.loads(r[0]["helped"]), json.loads(r[0]["failed"])) if r else ([], []); good = f not in after and not new; L, other = (h, x) if good else (x, h)
            if good and shot in other: other.remove(shot)                              # judged again on the same shot, once everything else was right
            if shot not in L: L.append(shot)
            with self.store.db() as c: c.execute("INSERT OR REPLACE INTO Fixes VALUES(?,?,?,?,?,?,?,?)", (engine.name, f, knob, json.dumps(value), json.dumps(old), json.dumps(h), json.dumps(x), time.time()))
            out[f] = good
        return out

    def held(self, engine, shot, settings, faults):
        """A remembered setting was used from the start on a new shot: did the mistake it cures stay away?"""
        for f in self.fixes(engine.name):
            if settings.get(f["knob"]) == f["value"] and f["helped"] and shot not in f["helped"] + f["failed"]:
                h, x = f["helped"], f["failed"]; (x if f["fault"] in faults else h).append(shot)
                with self.store.db() as c: c.execute("UPDATE Fixes SET helped=?, failed=?, at=? WHERE engine=? AND fault=? AND knob=? AND value=?", (json.dumps(h), json.dumps(x), time.time(), f["engine"], f["fault"], f["knob"], json.dumps(f["value"])))

    # ------------------------------------------------------------ which tools can be reached
    def tools(self):
        from .. import bridges; out = {}
        def t(name, f):
            try: out[name] = f() or "ready"
            except Exception as e: out[name] = f"not ready: {type(e).__name__}: {str(e)[:120]}"
        def va(): from ..understanding.pipeline import build_memory  # noqa: F401
        t("videoagent (reads footage)", va); t("3d studio", lambda: (lambda w: f"not ready: {w}" if w else None)(bridges.Studio3D().can({"scene3d": {"actor": "tiger", "act": "run", "frames": 1}}))); t("omnirender", lambda: bridges.OmniRender() and None); out.update({f"video model: {e.name}": "joined" for e in self.router.engines}); return out
