"""CreatorOne Music Studio: a project's soundtrack, kept with the film.

  MusicStudio(project_dir)      library (every track with its prompt, seed, engine, licence, timings), queue, playlists
  .generate(request)            one track through an engine (ACE-Step 1.5 by default, own process)
  .score_film(scenes, theme)    one cue per scene from the screenplay's emotion, action and timing; the film keeps ONE key,
                                tempo family and instrumentation (the theme), so cues belong to the same score
VISTA: Vista.score(scenes) plans cues from its scene list and records them in production memory."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

MOOD = {  # emotion -> (words for the music, tempo change from the theme)
    "tender": ("intimate, warm, soft piano and strings, gentle", -14), "romantic": ("romantic, lush strings, warm, candlelit", -10),
    "tense": ("tense, low pulsing strings, suspense, restrained percussion", 6), "action": ("driving, urgent percussion, brass stabs, fast ostinato", 30),
    "sad": ("melancholic, slow, solo cello, sparse piano", -20), "hopeful": ("hopeful, rising strings, bright, building", 0),
    "triumph": ("triumphant, full orchestra, brass fanfare, epic", 10), "mystery": ("mysterious, ambient, airy pads, distant bells", -8),
    "dread": ("dark, ominous drones, deep brass, horror", -12), "calm": ("calm, peaceful, soft ambient, light woodwinds", -10)}


class MusicStudio:
    def __init__(self, project_dir, engine_cmd=None):
        self.dir = os.path.abspath(os.path.join(project_dir, "music")); os.makedirs(self.dir, exist_ok=True); self.db = os.path.join(self.dir, "music.json")
        self.d = json.load(open(self.db)) if os.path.exists(self.db) else {"tracks": {}, "playlists": {}, "queue": [], "theme": None}
        self.engine = engine_cmd or [sys.executable, "-m", "creatorone_music.acestep_engine"]

    def _save(self):
        t = self.db + ".tmp"; json.dump(self.d, open(t, "w"), indent=1); os.replace(t, self.db)

    def generate(self, req, name=None, playlist=None):
        """req: caption, lyrics or instrumental, bpm, key, time_signature, seconds, seed, reference_audio, src_audio (cover / repaint)."""
        tid = name or hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()[:12]; out = os.path.join(self.dir, tid + ".wav")
        self.d["queue"].append({"id": tid, "state": "running", "at": time.time()}); self._save()
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            a, b = os.path.join(t, "req.json"), os.path.join(t, "rep.json"); json.dump(dict(req, output=out), open(a, "w"))
            p = subprocess.run(self.engine + [a, b], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), capture_output=True, text=True, timeout=7200)
            rep = json.load(open(b)) if os.path.exists(b) else {"status": "error", "error": "engine stopped (exit %s) %s" % (p.returncode, p.stderr[-400:])}
        q = next(x for x in reversed(self.d["queue"]) if x["id"] == tid); q["state"] = rep["status"]
        if rep["status"] == "ok":
            self.d["tracks"][tid] = dict(req=req, file=out, engine=rep.get("engine"), license=rep.get("license"), timings=rep.get("timings"), made=time.time())
            if playlist: self.d["playlists"].setdefault(playlist, []).append(tid)
        self._save(); return rep

    def set_theme(self, key="D minor", bpm=84, instruments="cinematic orchestra, strings, piano, french horn", seed=1234, time_signature="4"):
        self.d["theme"] = dict(key=key, bpm=bpm, instruments=instruments, seed=seed, time_signature=time_signature); self._save(); return self.d["theme"]

    def cue_for(self, scene):
        """scene: {id, emotion, action?, seconds, words?} -> the cue request, in the film's theme."""
        th = self.d["theme"] or self.set_theme(); words, dt = MOOD.get(scene.get("emotion", "calm"), MOOD["calm"])
        if scene.get("action"): dt = max(dt, 20)
        cap = "instrumental film score, %s, %s%s" % (th["instruments"], words, (", " + scene["words"]) if scene.get("words") else "")
        return dict(caption=cap, instrumental=True, bpm=int(th["bpm"] + dt), key=th["key"], time_signature=th["time_signature"], seconds=float(scene.get("seconds", 20)),
                    seed=th["seed"] + int(hashlib.sha256(scene["id"].encode()).hexdigest()[:4], 16) % 1000)

    def score_film(self, scenes, playlist="score"):
        out = []
        for s in scenes:
            r = self.generate(self.cue_for(s), name="cue_" + s["id"], playlist=playlist); out.append(dict(scene=s["id"], **{k: r.get(k) for k in ("status", "audio", "timings", "error")}))
        return out

    def stems(self, tid):
        """Split a library track into vocals / drums / bass / other (Demucs); stored beside it and recorded in the library."""
        from .stems import separate
        t = self.d["tracks"][tid]; t["stems"] = separate(t["file"], os.path.join(self.dir, tid + "_stems")); self._save(); return t["stems"]

    def edit(self, tid, steps, name=None):
        """A new library track made from an edit of another (the source stays)."""
        from .edit import edit
        nid = name or "%s_edit%d" % (tid, sum(1 for k in self.d["tracks"] if k.startswith(tid + "_edit")) + 1); out = os.path.join(self.dir, nid + ".wav")
        edit(self.d["tracks"][tid]["file"], out, steps); self.d["tracks"][nid] = dict(req={"edit_of": tid, "steps": steps}, file=out, engine="ffmpeg edit", made=time.time()); self._save(); return nid

    def join(self, playlist, out, crossfade=1.5):
        fs = [self.d["tracks"][t]["file"] for t in self.d["playlists"][playlist]]
        if len(fs) == 1: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", fs[0], out], check=True); return out
        args = sum([["-i", f] for f in fs], []); chain = "".join("[%d]" % i for i in range(len(fs)))
        flt = "[0][1]acrossfade=d=%s[a1]" % crossfade + "".join(";[a%d][%d]acrossfade=d=%s[a%d]" % (i - 1, i, crossfade, i) for i in range(2, len(fs)))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + args + ["-filter_complex", flt, "-map", "[a%d]" % (len(fs) - 1), out], check=True); return out
