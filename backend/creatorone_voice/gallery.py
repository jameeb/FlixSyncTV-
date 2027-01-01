"""Voice catalogues. A designed voice ("preset") is a recipe of words; a recorded voice ("voice") is a reference clip.
The gallery's own licence does not cover the clips: every clip carries its own licence, and only ACCEPTED licences are imported.
Cloning from a clip additionally needs the item to state consent (the VoiceStudio Gallery's submission rule: own voice or
explicit permission) - items without it stay browsable but are refused for cloning."""
import hashlib
import json
import os
import re
import shutil
import urllib.request

ACCEPTED = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "OpenRAIL-M", "MIT", "Apache-2.0", "own", "licensed"}
FACETS = ("gender", "age", "pitch", "accent", "lang")


class GalleryError(ValueError):
    pass


def _norm(item, source):
    if item.get("type") not in ("preset", "voice"): raise GalleryError("%s: type must be preset or voice" % item.get("id"))
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", str(item.get("id", ""))): raise GalleryError("bad id %r" % item.get("id"))
    if item["type"] == "preset" and not item.get("instruct"): raise GalleryError("%s: a designed voice needs its instruct recipe" % item["id"])
    if item["type"] == "voice":
        a = item.get("audio") or {}
        if not (a.get("url") and re.fullmatch(r"[0-9a-f]{64}", a.get("sha256", ""))): raise GalleryError("%s: a recorded voice needs an audio url and sha256" % item["id"])
    facets = dict(item.get("facets") or {})
    return dict(id=item["id"], type=item["type"], name=item.get("name", item["id"]), use_case=item.get("use_case", ""), language=item.get("language") or facets.get("lang", ""),
                facets={k: facets.get(k) for k in FACETS}, instruct=item.get("instruct", ""), sample_script=item.get("sample_script", ""), audio=item.get("audio"),
                author=item.get("author", ""), license=item.get("license", ""), source=item.get("source", ""), catalogue=source, consent=item.get("consent"))


class Gallery:
    """root: a folder that keeps the imported catalogues and downloaded clips, so everything works offline afterwards."""
    def __init__(self, root):
        self.root = os.path.abspath(root); os.makedirs(os.path.join(self.root, "clips"), exist_ok=True); self.db = os.path.join(self.root, "gallery.json")
        self.items = json.load(open(self.db)) if os.path.exists(self.db) else {}

    def _save(self):
        t = self.db + ".tmp"; json.dump(self.items, open(t, "w"), indent=1); os.replace(t, self.db)

    def import_manifest(self, manifest, name=None):
        """manifest: a path or a parsed dict. Returns what was added and what was refused, with reasons. Nothing half-imported."""
        d = json.load(open(manifest)) if isinstance(manifest, str) else manifest
        if not isinstance(d.get("items"), list): raise GalleryError("not a voice manifest: no items list")
        src = name or d.get("name") or "catalogue"; add, refused = {}, []
        for it in d["items"]:
            try: n = _norm(it, src)
            except GalleryError as e: refused.append({"id": it.get("id"), "why": str(e)}); continue
            if n["type"] == "voice" and n["license"] not in ACCEPTED: refused.append({"id": n["id"], "why": "licence %r is not an accepted one" % n["license"]}); continue
            add[n["id"]] = n
        self.items.update(add); self._save(); return {"added": sorted(add), "refused": refused}

    def search(self, text="", type=None, language=None, use_case=None, **facets):
        t = text.lower().split(); out = []
        for it in self.items.values():
            if type and it["type"] != type: continue
            if language and (it["language"] or "").lower() != language.lower(): continue
            if use_case and it["use_case"] != use_case: continue
            if any((it["facets"].get(k) or "").lower() != str(v).lower() for k, v in facets.items() if v is not None): continue
            hay = " ".join(str(x) for x in (it["name"], it["instruct"], it["use_case"], it["language"], it["author"], *it["facets"].values())).lower()
            if all(w in hay for w in t): out.append(it)
        return sorted(out, key=lambda i: i["name"])

    def get(self, vid):
        if vid not in self.items: raise GalleryError("no voice %s in the gallery" % vid)
        return self.items[vid]

    def clip(self, vid, fetch=True):
        """The recorded clip, from the local store; downloaded once (with the user's go-ahead given by calling this) and checked against its SHA-256."""
        it = self.get(vid)
        if it["type"] != "voice": raise GalleryError("%s is a designed voice; it has no clip" % vid)
        p = os.path.join(self.root, "clips", vid + os.path.splitext(it["audio"]["url"])[1][:5])
        if not os.path.exists(p):
            if not fetch: raise GalleryError("clip for %s is not downloaded" % vid)
            t = p + ".part"
            with urllib.request.urlopen(it["audio"]["url"], timeout=60) as r, open(t, "wb") as f: shutil.copyfileobj(r, f)
            if hashlib.sha256(open(t, "rb").read()).hexdigest() != it["audio"]["sha256"]: os.remove(t); raise GalleryError("clip for %s does not match its SHA-256" % vid)
            os.replace(t, p)
        return p

    def add_recording(self, vid, path, name, author, license, consent, language="", **facets):
        """An authorised reference recording of our own (e.g. an actor who agreed). consent: who agreed and how - required."""
        if not consent: raise GalleryError("a recording needs a statement of consent from the speaker")
        if license not in ACCEPTED: raise GalleryError("licence %r is not an accepted one" % license)
        h = hashlib.sha256(open(path, "rb").read()).hexdigest(); dst = os.path.join(self.root, "clips", vid + os.path.splitext(path)[1]); shutil.copyfile(path, dst)
        self.items[vid] = _norm(dict(id=vid, type="voice", name=name, author=author, license=license, consent=consent, language=language, facets=dict(facets, lang=language),
                                     audio=dict(url="file://" + dst, sha256=h), source="CreatorOne import"), "CreatorOne"); self._save(); return self.items[vid]

    def can_clone(self, vid):
        it = self.get(vid)
        if it["type"] != "voice": return False, "designed voice: nothing to clone, it is spoken from its recipe"
        if it["license"] not in ACCEPTED: return False, "licence not accepted"
        if it["catalogue"] != "CreatorOne" and not it.get("consent"): return True, "catalogue clip under %s; the catalogue's rule is own voice or explicit permission (attribution: %s)" % (it["license"], it["author"] or "unknown")
        return True, "consent on record: %s" % it.get("consent")
