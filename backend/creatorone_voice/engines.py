"""Engines that speak. Each takes a voice spec and text and writes a .wav; each says what it can do.
  UniThroat  CPU, offline, physical speech synthesis (MIT); follows gender, pitch and pace; phone timings for lip sync.
             It cannot clone a recorded voice: a recorded clip is refused with the reason, never silently replaced.
  Command    any local engine behind CREATORONE_TTS_CMD (placeholders {text_file} {out} {voice_json}), e.g. a cloning model."""
import json
import os
import shlex
import subprocess
import tempfile

PITCH = {"very low pitch": .8, "low pitch": .9, "moderate pitch": 1.0, "high pitch": 1.12, "very high pitch": 1.25}


class EngineError(RuntimeError):
    pass


class UniThroat:
    name = "unithroat"
    can = {"designed": True, "clone": False, "languages": ("English", "Chinese", "Japanese"), "phones": True}

    def __init__(self, binary=None): self.bin = binary or os.environ.get("UNITHROAT_BIN", "chimera")

    def speak(self, spec, text, out):
        if spec.get("clip"): raise EngineError("UniThroat cannot clone a recorded voice; choose a cloning engine for %s" % spec.get("name"))
        lang = spec.get("language") or "English"
        if lang not in self.can["languages"]: raise EngineError("UniThroat does not speak %s" % lang)
        f = spec.get("facets") or {}; who = "female" if (f.get("gender") or "female") == "female" else "male"
        cmd = [self.bin, "render", "text", out, text, who, "--phones"]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if p.returncode or not os.path.isfile(out): raise EngineError("UniThroat failed: " + (p.stderr or p.stdout)[-600:])
        r = PITCH.get(f.get("pitch") or "", 1.0) * float(spec.get("pitch_scale", 1.0))
        if abs(r - 1) > 1e-3:                                     # pitch the rendered voice (keeps duration, so the phone timings stay true)
            t = out + ".p.wav"; subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out, "-af", "asetrate=44100*%.4f,aresample=44100,atempo=%.4f" % (r, 1 / r), t], check=True); os.replace(t, out)
        ph = os.path.splitext(out)[0] + ".json"
        return {"audio": out, "phones": ph if os.path.isfile(ph) else None, "engine": self.name}


class Command:
    name = "command"
    can = {"designed": True, "clone": True, "languages": None, "phones": False}

    def __init__(self, cmd=None): self.cmd = cmd or os.environ.get("CREATORONE_TTS_CMD", "")

    def speak(self, spec, text, out):
        if not self.cmd: raise EngineError("CREATORONE_TTS_CMD is not set")
        d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); tf, vj = os.path.join(d, "t.txt"), os.path.join(d, "v.json"); open(tf, "w").write(text); json.dump(spec, open(vj, "w"))
        p = subprocess.run([x.format(text_file=tf, out=out, voice_json=vj) for x in shlex.split(self.cmd)], capture_output=True, text=True, timeout=1800)
        if p.returncode or not os.path.isfile(out): raise EngineError("engine failed: " + (p.stderr or p.stdout)[-600:])
        return {"audio": out, "phones": None, "engine": self.name}


def pick(spec, engines):
    """The first engine that can do this voice, or every reason none can."""
    why = []
    for e in engines:
        if spec.get("clip") and not e.can["clone"]: why.append("%s cannot clone" % e.name); continue
        if e.can["languages"] and (spec.get("language") or "English") not in e.can["languages"]: why.append("%s does not speak %s" % (e.name, spec.get("language"))); continue
        return e, why
    raise EngineError("no engine can speak this voice: " + "; ".join(why))


class EspeakNG:
    """eSpeak NG (GPL-3.0, run as a separate program, never linked): formant speech, CPU, offline, 100+ languages. Robotic, but
    instant - used for previews, drafts and languages the other engines lack. Follows gender, pitch, pace and language."""
    name = "espeak-ng"
    can = {"designed": True, "clone": False, "languages": None, "phones": False}
    LANG = {"english": "en-us", "british": "en-gb", "portuguese": "pt-br", "spanish": "es", "french": "fr", "german": "de", "japanese": "ja", "chinese": "cmn",
            "dutch": "nl", "turkish": "tr", "polish": "pl", "vietnamese": "vi", "indonesian": "id", "swedish": "sv", "greek": "el", "ukrainian": "uk",
            "czech": "cs", "romanian": "ro", "danish": "da", "finnish": "fi", "italian": "it", "hindi": "hi", "korean": "ko", "russian": "ru", "arabic": "ar"}

    def __init__(self, binary="espeak-ng"): self.bin = binary

    def speak(self, spec, text, out):
        if spec.get("clip"): raise EngineError("eSpeak NG cannot clone a recorded voice")
        f = spec.get("facets") or {}; lang = (spec.get("language") or "English").lower(); acc = (f.get("accent") or "")
        v = self.LANG.get("british" if "british" in acc and lang == "english" else lang)
        if not v: raise EngineError("eSpeak NG has no voice for %s here" % spec.get("language"))
        var = {"female": "+f3", "male": "+m3"}.get(f.get("gender") or "", ""); age = f.get("age") or ""
        pitch = {"very low pitch": 20, "low pitch": 35, "moderate pitch": 50, "high pitch": 65, "very high pitch": 80}.get(f.get("pitch") or "", 50) + (10 if "young" in age or "child" in age else -8 if "elder" in age or "old" in age else 0)
        speed = int(165 * float(spec.get("pace", 1.0)))
        p = subprocess.run([self.bin, "-v", v + var, "-p", str(max(0, min(99, int(pitch * float(spec.get("pitch_scale", 1.0)))))), "-s", str(speed), "-w", out, text], capture_output=True, text=True, timeout=300)
        if p.returncode or not os.path.isfile(out): raise EngineError("eSpeak NG failed: " + (p.stderr or "")[-400:])
        return {"audio": out, "phones": None, "engine": self.name}


class Kokoro:
    """Kokoro-82M (hexgrad, Apache-2.0 weights and code): natural neural speech on CPU, ~0.5 s of compute per second of speech
    (measured Jan 1 on 2 cores). Built-in voices only (no cloning). A designed voice is matched to the closest built-in voice by
    language, accent, gender and age; a character keeps that voice (and its seed) for the whole production.
    KOKORO_PATH: folder holding the kokoro package if it is not installed normally."""
    name = "kokoro"
    LANG = {"english": "a", "english/british": "b", "spanish": "e", "french": "f", "hindi": "h", "italian": "i", "portuguese": "p"}
    can = {"designed": True, "clone": False, "languages": ("English", "Spanish", "French", "Hindi", "Italian", "Portuguese"), "phones": False}
    VOICES = {"a": {"female": ["af_heart", "af_bella", "af_nicole", "af_sarah", "af_sky", "af_nova"], "male": ["am_michael", "am_adam", "am_fenrir", "am_puck", "am_echo", "am_onyx"]},
              "b": {"female": ["bf_emma", "bf_isabella", "bf_alice", "bf_lily"], "male": ["bm_george", "bm_lewis", "bm_fable", "bm_daniel"]},
              "e": {"female": ["ef_dora"], "male": ["em_alex", "em_santa"]}, "f": {"female": ["ff_siwis"], "male": ["ff_siwis"]},
              "h": {"female": ["hf_alpha", "hf_beta"], "male": ["hm_omega", "hm_psi"]}, "i": {"female": ["if_sara"], "male": ["im_nicola"]},
              "p": {"female": ["pf_dora"], "male": ["pm_alex", "pm_santa"]}}
    DEEP = {"am_onyx", "am_fenrir", "bm_george", "am_adam", "bm_daniel", "af_nicole"}

    def __init__(self):
        self.pipes = {}
        if os.environ.get("KOKORO_PATH"):
            import sys
            if os.environ["KOKORO_PATH"] not in sys.path: sys.path.insert(0, os.environ["KOKORO_PATH"])

    def voice(self, spec):
        """The built-in voice for a spec: chosen once by language, accent, gender, pitch; spread over the choices by the character's seed."""
        if spec.get("kokoro_voice"): return spec["kokoro_voice"], spec["kokoro_voice"][0]
        f = spec.get("facets") or {}; lang = (spec.get("language") or "English").lower()
        code = self.LANG.get("english/british" if lang == "english" and "british" in (f.get("accent") or "") else lang)
        if not code: raise EngineError("Kokoro does not speak %s" % spec.get("language"))
        opts = self.VOICES[code]["male" if f.get("gender") == "male" else "female"]
        if "low" in (f.get("pitch") or ""): opts = [v for v in opts if v in self.DEEP] or opts
        taken = set(spec.get("avoid") or ()); free = [v for v in opts if v not in taken] or opts            # two characters never share a voice while a free one exists
        return free[int(spec.get("seed", 0)) % len(free)], code

    def speak(self, spec, text, out):
        if spec.get("clip"): raise EngineError("Kokoro cannot clone a recorded voice")
        v, code = self.voice(spec)
        if code not in self.pipes:
            from kokoro import KPipeline
            self.pipes[code] = KPipeline(lang_code=code)
        import numpy as np, scipy.io.wavfile as W
        a = np.concatenate([x.numpy() for _, _, x in self.pipes[code](text, voice=v, speed=float(spec.get("pace", 1.0)))])
        W.write(out, 24000, (np.clip(a, -1, 1) * 32767).astype(np.int16))
        return {"audio": out, "phones": None, "engine": self.name, "voice": v}
