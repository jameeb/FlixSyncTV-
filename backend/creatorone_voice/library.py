"""A project's voices: recipes, character profiles and casting. Stored with the project (voices.json beside the film),
so every scene of a long production asks the same place and gets the same voice."""
import hashlib
import json
import os
import time

from .engines import pick


class VoiceLibrary:
    def __init__(self, project_dir, gallery):
        self.dir = os.path.abspath(project_dir); os.makedirs(self.dir, exist_ok=True); self.g = gallery; self.db = os.path.join(self.dir, "voices.json")
        self.d = json.load(open(self.db)) if os.path.exists(self.db) else {"recipes": {}, "cast": {}, "lines": []}

    def _save(self):
        t = self.db + ".tmp"; json.dump(self.d, open(t, "w"), indent=1); os.replace(t, self.db)

    def recipe(self, name, base=None, **change):
        """A reusable voice: a gallery voice, optionally changed (pitch_scale, pace, language...)."""
        b = dict(self.g.get(base)) if base else {}; b.update(change); b["recipe"] = name; self.d["recipes"][name] = b; self._save(); return b

    def cast(self, character, voice, engine=None, seed=None, bible=None):
        """Give a character a voice for the whole production. voice: a recipe name or a gallery id. Writes the film bible's
        voice_spec (and voice_ref for a recorded voice) when bible (project.data['bible']) is given."""
        spec = dict(self.d["recipes"].get(voice) or self.g.get(voice)); c = character.upper()
        if spec["type"] == "voice":
            ok, why = self.g.can_clone(spec["id"])
            if not ok: raise PermissionError("%s cannot be used as %s: %s" % (spec["id"], c, why))
            spec["clip"] = self.g.clip(spec["id"]); spec["permission"] = why
        spec["seed"] = seed if seed is not None else int(hashlib.sha256(c.encode()).hexdigest()[:8], 16)
        spec["engine"] = engine; spec["cast_at"] = time.time(); spec["attribution"] = {"author": spec.get("author"), "license": spec.get("license"), "source": spec.get("source"), "catalogue": spec.get("catalogue")}
        self.d["cast"][c] = spec; self._save()
        if bible is not None:
            ch = bible.setdefault("characters", {}).setdefault(c, {}); ch["voice_spec"] = {k: spec[k] for k in ("id", "name", "facets", "instruct", "language", "seed") if k in spec}
            if spec.get("clip"): ch["voice_ref"] = spec["clip"]
        return spec

    def voice_for(self, character):
        c = character.upper()
        if c not in self.d["cast"]: raise KeyError("%s has no voice yet: cast one first" % c)
        return self.d["cast"][c]

    def speak(self, character, text, out, engines, scene=None, line=None):
        """One line of dialogue or narration in the character's cast voice. Every line is recorded with the voice it used."""
        spec = self.voice_for(character); eng, _ = pick(spec, engines)
        key = "%s_voice" % eng.name
        if hasattr(eng, "voice") and not spec.get(key):              # pin the engine's voice for this character once, distinct from the rest of the cast
            taken = [s.get(key) for c, s in self.d["cast"].items() if c != character.upper() and s.get(key)]
            spec[key] = eng.voice(dict(spec, avoid=taken))[0]; self._save()
        r = eng.speak(spec, text, out)
        self.d["lines"].append(dict(character=character.upper(), voice=spec.get("id"), recipe=spec.get("recipe"), engine=r["engine"], scene=scene, line=line, text=text, audio=out)); self._save()
        return r

    def batch(self, script, folder, engines):
        """script: [(character, text, scene), ...] -> one file per line (dialogue, narration, audiobook chapters)."""
        os.makedirs(folder, exist_ok=True)
        return [self.speak(c, t, os.path.join(folder, "%04d_%s.wav" % (i, c.lower())), engines, scene=s, line=i) for i, (c, t, s) in enumerate(script)]

    def consistency(self):
        """Did every line of each character use the same voice? -> {character: set of voices used}"""
        used = {}
        for l in self.d["lines"]: used.setdefault(l["character"], set()).add((l["voice"], l.get("recipe")))
        return {c: sorted(map(str, v)) for c, v in used.items()}
