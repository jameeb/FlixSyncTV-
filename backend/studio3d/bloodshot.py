"""Bloodshot (Anomaly, MIT) as a CreatorOne production tool, driven through its own command line, unmodified.
BLOODSHOT_BIN: the bloodshot executable (its lib/ folder beside it is put on the library path).

Works here without a compiler (the standalone CLI):
  stills(film, frames, out_dir, size)   deterministic frames of a film, any frames in any order (so OmniRender can split them)
  render(film, out, size, fps)          a film to .mp4 with its own sound
  timeline(media, out_json) / project_render(json, out)   one timeline for picture and sound: cuts, audio, grade, export
  loudness(json) / qa(video)            BS.1770-4 loudness and picture / photosensitivity QA
Built-in films: celadon (path-traced 3D), copper_relay (2D + synthesised audio).
New 3D films (characters, cloth, hair, fluids, fire...) are Blood programs that must be COMPILED with the Blood 0.0.30
toolchain; that needs Clang with C23 #embed (Clang 19+) and the Linux dev headers listed in Bloodshot's docs/setup.md."""
import json
import os
import subprocess
import tempfile
import time

BUILTIN = ("celadon", "copper_relay")


def _bin():
    b = os.environ.get("BLOODSHOT_BIN", "bloodshot")
    return b


def _env():
    e = dict(os.environ); b = _bin(); lib = os.path.join(os.path.dirname(os.path.abspath(b)), "lib") if os.sep in b else ""
    if lib and os.path.isdir(lib): e["LD_LIBRARY_PATH"] = lib + (":" + e["LD_LIBRARY_PATH"] if e.get("LD_LIBRARY_PATH") else "")
    ff = os.environ.get("BLOODSHOT_FFMPEG_DIR")                      # timeline export needs FFmpeg 8+ (scale reset_sar)
    if ff: e["PATH"] = ff + os.pathsep + e.get("PATH", "")
    return e


def run(*args, timeout=7200):
    t = time.time(); p = subprocess.run([_bin()] + [str(a) for a in args], capture_output=True, text=True, timeout=timeout, env=_env())
    if p.returncode: raise RuntimeError("bloodshot %s failed: %s" % (args[0], (p.stderr or p.stdout)[-1200:]))
    return p.stdout, round(time.time() - t, 2)


def check():
    try: run("--version", timeout=60); return ""
    except Exception as e: return "Bloodshot CLI not usable here (%s)" % str(e)[:200]


def _film(film):
    if film in BUILTIN: return ["demo", film]
    if os.path.isfile(film) and os.access(film, os.X_OK): return None       # a compiled film binary: run directly
    raise ValueError("film must be a built-in (%s) or a compiled film executable" % ", ".join(BUILTIN))


def _call(film, *args, timeout=7200):
    pre = _film(film)
    if pre is None:
        t = time.time(); p = subprocess.run([film] + [str(a) for a in args], capture_output=True, text=True, timeout=timeout, env=_env())
        if p.returncode: raise RuntimeError("film failed: " + (p.stderr or p.stdout)[-1200:])
        return p.stdout, round(time.time() - t, 2)
    return run(*pre, *args, timeout=timeout)


def _json(out):
    return json.loads(out[out.index("{"):])


def info(film, fps=None):
    """Editable parameters of a film, and how many frames it has at this frame rate (from Bloodshot's CPU verifier)."""
    p, _ = _call(film, "--params", "--json"); l = lint(film, fps=fps)
    return {"params": _json(p)["params"], "frames": l["frames"]}


def lint(film, params=None, fps=None):
    """Bloodshot's own CPU pre-render check: motion, layout, contrast and sound (LUFS, peaks, clicks). 'clean' is the verdict."""
    a = ["--lint", "--json"] + (["--fps", str(int(fps))] if fps else [])
    for k, v in (params or {}).items(): a += ["--set", "%s=%s" % (k, v)]
    p = subprocess.run(([_bin()] + _film(film) if _film(film) else [film]) + a, capture_output=True, text=True, timeout=3600, env=_env())
    return _json(p.stdout or p.stderr)


def stills(film, frames, out_dir, size=None, params=None, fps=None):
    """frames: frame numbers. Returns {frame: png path}, seconds."""
    os.makedirs(out_dir, exist_ok=True); a = ["--stills", out_dir, "--at", ",".join("f%d" % f for f in frames)]
    if size: a += ["--size", "%dx%d" % tuple(size)]
    if fps: a += ["--fps", str(int(fps))]
    for k, v in (params or {}).items(): a += ["--set", "%s=%s" % (k, v)]
    _, s = _call(film, *a)
    out = {f: os.path.join(out_dir, "f%d.png" % f) for f in frames}
    miss = [f for f, p in out.items() if not os.path.isfile(p)]
    if miss: raise RuntimeError("bloodshot wrote no picture for frames %s" % miss[:5])
    return out, s


def render(film, out, size=None, fps=None, params=None, draft=False):
    a = ["-o", out] + (["--size", "%dx%d" % tuple(size)] if size else []) + (["--fps", str(fps)] if fps else []) + (["--draft"] if draft else [])
    for k, v in (params or {}).items(): a += ["--set", "%s=%s" % (k, v)]
    _, s = _call(film, *a); return {"video": out, "seconds_to_render": s}


def timeline(media, out_json, rate="30", size=None):
    """media: movie files / .json compositions in order -> an editable project (picture and sound on one timeline)."""
    a = ["project", "init"] + list(media) + ["--rate", str(rate), "-o", out_json] + (["--size", "%dx%d" % tuple(size)] if size else [])
    run(*a); return json.load(open(out_json))


def project_render(project_json, out, engine="vulkan"):
    _, s = run("project", "render", project_json, "-o", out, "--engine", engine); return {"video": out, "seconds_to_render": s}


def master(project_json, out_json, target=-16, ceiling=-1):
    """Set clip gain so the whole timeline meets the loudness target without passing the true-peak ceiling."""
    o, _ = run("project", "loudness", project_json, "--target", str(target), "--ceiling", str(ceiling), "--emit-ops")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f: f.write(o)
    try: run("project", "apply", project_json, "--ops", f.name, "-o", out_json, "--replace")
    finally: os.remove(f.name)
    return json.load(open(out_json))


def setup_ffmpeg(prefix):
    """FFmpeg 8 from conda-forge via micromamba (the system FFmpeg 6.1 is too old for timeline export). Returns the bin folder."""
    import tarfile, urllib.request
    os.makedirs(prefix + "_mm", exist_ok=True); mm = os.path.join(prefix + "_mm", "bin", "micromamba")
    if not os.path.exists(mm):
        a = os.path.join(prefix + "_mm", "mm.tar.bz2")
        urllib.request.urlretrieve("https://conda.anaconda.org/conda-forge/linux-64/micromamba-2.10.0-1.tar.bz2", a)
        tarfile.open(a).extract("bin/micromamba", prefix + "_mm"); os.remove(a)
    subprocess.run([mm, "create", "-y", "-q", "-p", prefix, "-c", "conda-forge", "--override-channels", "ffmpeg=8.0.1=gpl*"],
                   check=True, env=dict(os.environ, MAMBA_ROOT_PREFIX=prefix + "_mm/root"))
    return os.path.join(prefix, "bin")


def loudness(project_json):
    o, _ = run("project", "loudness", project_json); return o


def qa(video):
    o, _ = run("qa", video); return o
