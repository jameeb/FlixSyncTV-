"""VISTA Improvement Engine: turns the director's words into lessons, and keeps count of which corrections really worked.

review()     his words, one structured point per thing he said, each kept with the exact words it came from
correction() a problem, what was changed, and both videos measured the same way. It counts as working only when he says so, or when the measurement improved and he has not said otherwise (and then it is marked 'measured, not confirmed')
best_fix()   what worked before for this kind of problem, his word first
progress()   whether a complaint keeps coming back, newest video last
taste()      learns his likes from his own verdicts, and refuses to pretend while there are too few
"""
import difflib
import json
import re
import subprocess
import time

import numpy as np

AREAS = {
    "sound": "sound audio noise knocking music voice growl roar loud volume footsteps ambience thump", "mouth": "lip lips lipsync mouth jaw talking speech", "eyes": "eye eyes blink blinking stare gaze", "face": "face faces expression expressions emotion emotional",
    "head": "head neck", "hands": "hand hands arm arms finger fingers", "hair": "hair hairs mane fur", "feet": "foot feet paw paws leg legs sliding", "body": "body bodies morph morphing artifact artifacts melt melting shifts stretch skin",
    "movement": "movement movements motion moving run running walk walking gait action jerky stiff", "view": "view angle side camera shot framing zoom", "likeness": "likeness resemble same reference character image picture", "background": "background forest place world scenery ground",
    "light": "light lighting dark bright colour color colors", "realism": "realistic realism real alive breathing natural cinematic", "length": "seconds secs length short longer", "story": "story acting drama scene pacing"}
WORD = {w: a for a, ws in AREAS.items() for w in ws.split()}
SPECIFIC = ("mouth", "eyes", "hair", "hands", "feet", "head", "sound", "face", "background", "light", "length", "likeness", "view", "body", "movement", "story", "realism")     # when a phrase touches several, the first of these is what it is about
MEASURE = {"body": "stay.warp", "movement": "motion.jerk", "light": "light.flicker", "background": "stay.boil", "realism": "motion.repeat"}
GOODW = r"\b(good|great|better|best|perfect|love|nice|clean|amazing|right|pass|passed|improved|natural|realistic|convincing|fire|dope)\b"
BADW = r"\b(bad|horrible|terrible|awful|wrong|weird|werid|fake|fail|failed|failure|issue|issues|problem|worse|ugly|stiff|unnatural|off|morph\w*|artifacts?|knocking|patchy|blurry|too)\b"
NOT = r"\b(no|not|dont|don't|doesnt|doesn't|didnt|didn't|isnt|isn't|aint|never|without|lacks?|missing|needs?|still need)\b"
SOFT = r"\b(little|lil|bit|slightly|almost|alil|some)\b"; HARD = r"\b(horrible|terrible|awful|fail\w*|stop|worst|disgusting|hate)\b"


def _word(w):
    """The area a word belongs to, forgiving typing mistakes in longer words."""
    if w in WORD: return WORD[w]
    if len(w) < 5: return None
    m = difflib.get_close_matches(w, [k for k in WORD if len(k) >= 5], 1, .84); return WORD[m[0]] if m else None


def _good(t):
    neg = re.search(NOT, t); g, b = re.search(GOODW, t), re.search(BADW, t)
    if b and not (neg and re.search(NOT + r"\s+(\w+\s+)?" + BADW, t)): return 0
    if b: return 1                                                               # "no morphing now", "no issues": the bad thing is gone
    if g: return 0 if neg and neg.start() < g.start() else 1
    return 0 if neg else None


def points(words):
    """His words -> [{area, good, words, severity}]. Nothing is guessed: a phrase with no known subject or no clear verdict comes back marked unclear."""
    t = " " + re.sub(r"\s+", " ", words.replace("’", "'").strip()) + " "; t = re.sub(r"(?i)\bonly (?:issue|problem) (?:is|was)\b", " | problem with ", t); t = re.sub(r"(?i)(?:^|\s|,)(?:and\s+)?(?:so\s+)?(?:first(?:ly)?(?! one)|second(?:ly)?|third(?:ly)?|\d(?:st|nd|rd|th)|\d[.)]|also|then|plus|but)\s", " | ", t); t = re.sub(r"[;\n]|(?<=[a-z])[.!?](?=\s)", " | ", t)
    P = []
    for s in t.split("|"):
        s = s.strip(" ,.")
        if not s: continue
        # praise tacked on to the end of a complaint, or the other way round, is its own point
        m = re.search(r"(?i)^(.*?)((?:the |his |its |that )(?:\w+ ){0,3}(?:look|looks|looking|is|are|sound|sounds) (?:really |so |very |much )?(?:good|great|better|perfect|nice|amazing|right|clean))$", s)
        P += [m[1].strip(" ,"), m[2]] if m and m[1].strip() and len(m[1].split()) > 2 else [s]
    out = []
    for s in P:
        l = s.lower(); a = [q for q in (_word(w) for w in re.findall(r"[a-z']+", l)) if q]; g = _good(l); area = min(a, key=SPECIFIC.index) if a else None
        if area is None and g is None: continue
        if area == "movement" and "hair" in a: area = "hair"
        out.append(dict(area=area or "overall", good=g, words=s, severity=3 if re.search(HARD, l) else 1 if re.search(SOFT, l) else 2, unclear=[x for x, no in (("what this is about", area is None), ("whether this is praise or a problem", g is None)) if no]))
    return out


def sound(video):
    """Plain facts about a soundtrack. thump: share of the sound that is a deep thud; knock: how regularly it bangs."""
    r = 8000; p = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", str(r), "-f", "f32le", "-"], capture_output=True); x = np.frombuffer(p.stdout, np.float32)
    if len(x) < r: return None
    S = np.abs(np.fft.rfft(x[:len(x) // 1024 * 1024].reshape(-1, 1024) * np.hanning(1024), axis=1)) ** 2; f = np.fft.rfftfreq(1024, 1 / r); tot = S[:, f > 25].sum() + 1e-9; low = np.sqrt(S[:, (f > 25) & (f < 90)].sum(1)); on = np.maximum(np.diff(low), 0); on = on - on.mean(); ac = np.correlate(on, on, "full")[len(on) - 1:]; lag = slice(max(1, int(.12 * r / 1024)), int(1.5 * r / 1024))
    return {"sound.thump": float(S[:, (f > 25) & (f < 90)].sum() / tot), "sound.knock": float(ac[lag].max() / (ac[0] + 1e-9)) if ac[0] > 0 else 0.}


class Improver:
    def __init__(self, store, lessons=None): self.s, self.lessons = store, lessons            # lessons: vista.lessons.Lessons, the rules every production starts from

    # ------------------------------------------------------------ the director
    def review(self, video, words, score=None, kind="all", clip=None):
        """Keep what he said, exactly, and turn it into lessons. -> what was understood; `unclear` lists what was not."""
        if not words.strip(): raise ValueError("a review needs the director's own words")
        if score is not None and not 0 <= score <= 10: raise ValueError("a score is from 0 to 10")
        P = points(words); bad = [p for p in P if p["good"] == 0]; good = [p for p in P if p["good"] == 1]; verdict = "pass" if (score is not None and score >= 8) or re.search(r"(?i)\bthis is a pass\b|\bapproved?\b", words) else "fail" if (score is not None) or re.search(r"(?i)\bfail\w*\b", words) else "notes"
        with self.s.db() as c:
            if c.execute("SELECT 1 FROM Reviews WHERE video=? AND words=?", (video, words)).fetchone(): raise ValueError("this review is already on record")
            i = c.execute("INSERT INTO Reviews(video, score, words, verdict, at) VALUES(?,?,?,?,?)", (video, score, words, verdict, time.time())).lastrowid
            for p in P: c.execute("INSERT INTO Points(review, video, area, good, words, measure, severity, status) VALUES(?,?,?,?,?,?,?,?)", (i, video, p["area"], p["good"], p["words"], MEASURE.get(p["area"]), p["severity"], "open" if p["good"] == 0 else "keep" if p["good"] else "unclear"))
        made = []
        for p in bad + good:
            rule = f"{'Fix' if p['good'] == 0 else 'Keep'} ({p['area']}): \"{p['words']}\""; made.append(rule)
            if self.lessons: self.lessons.note(kind, rule, video)
        if clip and verdict != "notes": self.s.judge(clip, verdict == "pass", i)
        return dict(id=i, verdict=verdict, problems=[(p["area"], p["words"]) for p in bad], keep=[(p["area"], p["words"]) for p in good], unclear=[(p["words"], p["unclear"]) for p in P if p["unclear"]], lessons=made)

    def open(self, video=None): return self.s.rows("SELECT * FROM Points WHERE good=0 AND status='open'" + (" AND video=?" if video else "") + " ORDER BY severity DESC, id", (video,) if video else ())

    # ------------------------------------------------------------ before and after
    def correction(self, area, problem, correction, before, after, measure=None, was=None, now=None, lower_is_better=True):
        """One change, with the video before it and the video after it."""
        if before == after: raise ValueError("before and after are the same video")
        if (was is None) != (now is None): raise ValueError("measure both videos or neither")
        better = None if was is None else int((now < was * .95 - 1e-9) if lower_is_better else (now > was * 1.05 + 1e-9))
        with self.s.db() as c: return c.execute("INSERT INTO Pairs(area, problem, correction, before, after, measure, was, now, better, director, words, at) VALUES(?,?,?,?,?,?,?,?,?,NULL,'',?)", (area, problem, correction, before, after, measure, was, now, better, time.time())).lastrowid

    def verdict(self, pair, worked, words):
        """His word on a correction. It outranks the measurement."""
        if not words.strip(): raise ValueError("needs the director's own words")
        r = self.s.rows("SELECT * FROM Pairs WHERE id=?", (pair,))
        if not r: raise KeyError(pair)
        with self.s.db() as c:
            c.execute("UPDATE Pairs SET director=?, words=? WHERE id=?", (int(bool(worked)), words, pair))
            if worked: c.execute("UPDATE Points SET status='fixed' WHERE area=? AND video=? AND good=0", (r[0]["area"], r[0]["before"]))

    @staticmethod
    def state(p): return "worked" if p["director"] == 1 else "did not work" if p["director"] == 0 else "measured better, not confirmed" if p["better"] == 1 else "no measured gain" if p["better"] == 0 else "not measured, not confirmed"

    def pairs(self, area=None): return [dict(p, state=self.state(p)) for p in self.s.rows("SELECT * FROM Pairs" + (" WHERE area=?" if area else "") + " ORDER BY id", (area,) if area else ())]

    def best_fix(self, area):
        """-> the correction to try first and why, or None. One he turned down is never offered again."""
        g = {}
        for p in self.pairs(area): g.setdefault(p["correction"], []).append(p)
        L = [(sum(p["director"] == 1 for p in v), sum(p["better"] == 1 for p in v), k, v) for k, v in g.items() if not any(p["director"] == 0 for p in v)]; L = [q for q in L if q[0] or q[1]]
        if not L: return None
        a, b, k, v = max(L, key=lambda q: q[:2]); return dict(correction=k, confirmed_by_director=a, measured_better=b, tried=len(v), proven=bool(a))

    def next(self, report=None):
        """What to change before the next video: his open complaints first, then what VISTA saw itself."""
        out = [dict(area=p["area"], why=p["words"], video=p["video"], from_director=True, try_=self.best_fix(p["area"])) for p in self.open()]
        for f, at in (report or {}).get("faults", {}).items():
            if at: a = {"softening": "detail", "flicker": "light", "stutter": "movement", "shaking": "view", "melting": "body", "shimmer": "background"}[f]; out.append(dict(area=a, why=f"{f} seen at {', '.join('%g s' % x for x in at[:4])}", video=report["video"], from_director=False, try_=self.best_fix(a)))
        return out

    # ------------------------------------------------------------ is it getting better?
    def progress(self, area=None):
        """Video by video, in the order he saw them: how many problems he named, and in which areas."""
        V = []
        for r in self.s.rows("SELECT * FROM Reviews ORDER BY id"):
            p = [x for x in self.s.rows("SELECT * FROM Points WHERE review=?", (r["id"],)) if area is None or x["area"] == area]; V.append(dict(video=r["video"], score=r["score"], verdict=r["verdict"], problems=sorted({x["area"] for x in p if x["good"] == 0}), praised=sorted({x["area"] for x in p if x["good"] == 1})))
        back = {}
        for i, v in enumerate(V):
            for a in v["problems"]: back.setdefault(a, []).append(i)
        return dict(videos=V, keeps_coming_back=sorted([a for a, i in back.items() if len({V[q]["video"] for q in i}) >= 3]), scores=[v["score"] for v in V if v["score"] is not None])

    def taste(self, least=12):
        """Learn from his verdicts which measurements he cares about. Needs enough passes AND fails with a measured video; tested on videos left out one at a time."""
        from .numbers import _x, auc, fit, say
        E = {r["video"]: json.loads(r["report"])["measures"] for r in self.s.rows("SELECT video, report FROM Evaluations ORDER BY id")}; D = [(E[r["video"]], r["verdict"] == "pass") for r in self.s.rows("SELECT video, verdict FROM Reviews WHERE verdict!='notes'") if E.get(r["video"])]; y = np.array([v for _, v in D], bool); n, a = len(D), int(y.sum())
        if n < least or min(a, n - a) < 4: return dict(learned=False, why=f"too few verdicts: {a} passes and {n - a} fails on measured videos; needs {least} with at least 4 of each")
        X = _x([m for m, _ in D]); s = np.array([say(fit(np.delete(X, i, 0), np.delete(y, i), 6., False), X[i:i + 1])[0] for i in range(n)]); q = auc(s, y); ok = q >= .75; i = self.s.run("taste", dict(videos=n, passes=a), dict(auc=round(q, 3)), ok, "it agrees with him on videos it had not seen" if ok else "it does not agree with him well enough", fit(X, y, 6., False)); return dict(learned=ok, run=i, auc=round(q, 3))
