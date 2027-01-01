"""CreatorOne Music Studio. Run: python3 tests/test_music_studio.py
Without the ACE-Step engine set up (creatorone_music.setup_acestep) only the planning and storage checks run."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import torch
from creatorone_music.studio import MusicStudio
from creatorone_music import quant
res = []
def check(n, ok): res.append(bool(ok)); print("[%s] %s" % ("PASS" if ok else "FAIL", n))
d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); ms = MusicStudio(d); ms.set_theme(key="D minor", bpm=84)
c = [ms.cue_for(dict(id=i, emotion=e, action=a, seconds=20)) for i, e, a in (("a", "calm", False), ("b", "tense", False), ("c", "action", True))]
check("every cue keeps the film's key", {x["key"] for x in c} == {"D minor"})
check("tempo follows the scene (calm < tense < action)", c[0]["bpm"] < c[1]["bpm"] < c[2]["bpm"])
check("a cue is reproducible (same scene, same seed)", ms.cue_for(dict(id="a", emotion="calm"))["seed"] == c[0]["seed"])
lin = torch.nn.Linear(1500, 1000); w = lin.weight.detach().to(torch.bfloat16)
q8 = os.path.join(d, "q8"); os.makedirs(q8)
import numpy as np
s = (w.float().abs().amax(1, keepdim=True) / 127); q = torch.round(w.float() / s).to(torch.int8)
np.save(os.path.join(q8, "l.weight.q8.npy"), q.numpy()); quant._save(q8, "l.weight.scale", s.to(torch.bfloat16)); quant._save(q8, "l.bias", lin.bias.detach().to(torch.bfloat16))
json.dump({"index": {"l.weight": "q8", "l.bias": "plain"}}, open(os.path.join(q8, "index.json"), "w"))
with torch.device("meta"): m = torch.nn.Sequential(); m.add_module("l", torch.nn.Linear(1500, 1000))
quant.load_into(m, q8); x = torch.randn(4, 1500, dtype=torch.bfloat16)
err = (m(x).float() - lin.to(torch.bfloat16)(x).float()).abs().mean() / lin.to(torch.bfloat16)(x).float().abs().mean()
check("int8 layer matches the original within 2%% (got %.3f%%)" % (100 * float(err)), err < .02)
if os.path.isfile(os.path.join(os.environ.get("ACESTEP_ROOT", "/dev/shm/ace15"), "checkpoints/acestep-v15-turbo/q8/index.json")):
    r = ms.generate(dict(caption="short calm piano", instrumental=True, bpm=70, key="C major", seconds=6, seed=3), name="t", playlist="p")
    check("real engine: audio made and stored in the project library", r["status"] == "ok" and os.path.getsize(ms.d["tracks"]["t"]["file"]) > 100000)
    check("library survives reopening", "t" in MusicStudio(d).d["tracks"] and MusicStudio(d).d["playlists"]["p"] == ["t"])
else: print("(real-engine checks skipped: run python3 -m creatorone_music.setup_acestep)")
src = os.environ.get("TEST_MUSIC_FILE")
if src and os.path.isfile(src):
    from creatorone_music.edit import edit, remix
    e = edit(src, os.path.join(d, "e.wav"), [["trim", 2, 12], ["fade_in", 1], ["fade_out", 2], ["gain_db", -3], ["normalize"]])
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", e]).decode())
    check("edit: trim 2-12 s gives 10 s (got %.2f)" % dur, abs(dur - 10) < .1)
    try: edit(src, os.path.join(d, "x.wav"), [["explode"]]); check("an unknown edit is refused", False)
    except ValueError: check("an unknown edit is refused", True)
    if os.environ.get("DEMUCS_PATH"):
        from creatorone_music.stems import separate
        st = separate(src, os.path.join(d, "stems")); check("stems: vocals, drums, bass, other", sorted(st) == ["bass", "drums", "other", "vocals"])
        inst = remix(st, os.path.join(d, "inst.wav"), {"vocals": None}); check("instrumental remix (vocals muted) made", os.path.getsize(inst) > 100000)
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
