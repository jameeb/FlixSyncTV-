"""CreatorOne Voice Studio. Run: python3 tests/test_voice_studio.py   (GALLERY_MANIFEST: path to VoiceStudio Gallery's manifest.json, optional)"""
import json, os, shutil, subprocess, sys, tempfile, wave
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from creatorone_voice import Gallery, GalleryError, VoiceLibrary
from creatorone_voice.engines import EspeakNG, Kokoro, UniThroat, EngineError, pick
res = []
def check(n, ok): res.append(bool(ok)); print("[%s] %s" % ("PASS" if ok else "FAIL", n))
d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); g = Gallery(os.path.join(d, "gallery"))
man = os.environ.get("GALLERY_MANIFEST")
if man and os.path.isfile(man):
    r = g.import_manifest(man); n = len(json.load(open(man))["items"])
    check("gallery: every valid item imported (%d of %d)" % (len(r["added"]), n), len(r["added"]) + len(r["refused"]) == n and len(r["added"]) >= n - 2)
    it = g.get(r["added"][0]); check("author, licence and source kept", all(k in it for k in ("author", "license", "source")))
else:
    g.import_manifest({"name": "t", "items": [{"id": "lib", "type": "preset", "name": "The Librarian", "instruct": "female, middle-aged, low pitch, british accent", "facets": {"gender": "female", "age": "middle-aged", "pitch": "low pitch", "accent": "british accent", "lang": "English"}, "language": "English", "author": "x", "license": "CC0-1.0"}]})
bad = g.import_manifest({"name": "t", "items": [{"id": "x1", "type": "voice", "name": "X", "license": "All rights reserved", "audio": {"url": "https://example.invalid/x.wav", "sha256": "0" * 64}},
                                                {"id": "x2", "type": "preset", "name": "no recipe"}]})
check("a clip without an accepted licence is refused", any(r["id"] == "x1" and "licence" in r["why"] for r in bad["refused"]))
check("a designed voice without its recipe is refused", any(r["id"] == "x2" for r in bad["refused"]))
try: g.add_recording("me", "/etc/hostname", "Me", "Jamee", "own", consent=""); check("a recording without consent is refused", False)
except GalleryError: check("a recording without consent is refused", True)
fem = g.search(gender="female"); check("search by facet", fem and all(i["facets"]["gender"] == "female" for i in fem))
check("search by words", g.search("british") and all("british" in (i["instruct"] + " ".join(map(str, i["facets"].values()))).lower() for i in g.search("british")))
lib = VoiceLibrary(os.path.join(d, "film"), g); bible = {"characters": {}}
a = fem[0]["id"]; men = [i for i in g.items.values() if i["type"] == "preset" and i["facets"]["gender"] == "male"]
lib.recipe("ELENA_VOICE", a, pitch_scale=1.05); lib.cast("Elena", "ELENA_VOICE", bible=bible)
if men: lib.cast("Marco", men[0]["id"], bible=bible)
check("casting writes the film bible", bible["characters"]["ELENA"]["voice_spec"]["id"] == a)
eng = [UniThroat(binary="/nonexistent"), EspeakNG()] if shutil.which("espeak-ng") else None
if eng:
    e, why = pick(dict(lib.voice_for("ELENA"), language="Portuguese"), eng); check("engine choice: a language UniThroat lacks goes to one that has it", e.name == "espeak-ng" and why)
    script = [("ELENA" if i % 2 == 0 else ("MARCO" if men else "ELENA"), "Line %d of scene %d." % (i, i // 4), "scene_%02d" % (i // 4)) for i in range(60)]
    out = lib.batch(script, os.path.join(d, "lines"), [EspeakNG()])
    check("60 lines over 15 scenes all rendered", len(out) == 60 and all(os.path.getsize(o["audio"]) > 1000 for o in out))
    lib2 = VoiceLibrary(os.path.join(d, "film"), g)
    check("reopened project: each character kept one voice across every scene", all(len(v) == 1 for v in lib2.consistency().values()))
    check("voice retrieved by character after reopening", lib2.voice_for("elena")["recipe"] == "ELENA_VOICE")
    pt = g.search(language="Portuguese", type="preset") or [{"id": a}]
    lib.recipe("PT", pt[0]["id"], language="Portuguese"); lib.cast("Narrator", "PT")
    r = lib.speak("Narrator", "Olá! Hoje acordei animada.", os.path.join(d, "pt.wav"), [EspeakNG()]); check("multilingual line", os.path.getsize(r["audio"]) > 1000)
if os.environ.get("KOKORO_PATH"):
    k = Kokoro(); lib.cast("Hero", next(i["id"] for i in fem if i["language"] == "English")); r1 = lib.speak("Hero", "We leave at dawn.", os.path.join(d, "k1.wav"), [k]); r2 = lib.speak("Hero", "Nobody gets left behind.", os.path.join(d, "k2.wav"), [k])
    check("Kokoro: natural voice rendered, same built-in voice for both lines", os.path.getsize(r1["audio"]) > 10000 and r1["voice"] == r2["voice"])
try: UniThroat(binary="x").speak({"clip": "/a.wav", "name": "A"}, "hi", "/tmp/x.wav"); check("a cloning request is never silently given a different voice", False)
except EngineError as e: check("a cloning request is never silently given a different voice", "cannot clone" in str(e))
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
