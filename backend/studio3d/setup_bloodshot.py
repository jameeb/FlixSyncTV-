"""Install Bloodshot's standalone CLI (MIT, Anomaly) and what it needs on a CPU-only Linux box, into one folder:
  <dir>/bloodshot      the CLI (sha256 checked against the official release manifest)
  <dir>/lib/           libGLU.so.1, libOpenGL.so.0, libGLdispatch.so.0 from Ubuntu packages (no root install)
  <dir>/ffmpeg/bin     FFmpeg 8 from conda-forge (timeline export needs it; distro FFmpeg 6/7 lacks scale reset_sar)
Run: python3 -m studio3d.setup_bloodshot DIR      then set BLOODSHOT_BIN=DIR/bloodshot BLOODSHOT_FFMPEG_DIR=DIR/ffmpeg/bin"""
import glob, hashlib, json, os, shutil, subprocess, sys, tarfile, tempfile, urllib.request

SITE = "https://anoma.ly"


def _get(url, path):
    with urllib.request.urlopen(url, timeout=600) as r, open(path, "wb") as f: shutil.copyfileobj(r, f)


def cli(d):
    if os.path.isfile(os.path.join(d, "bloodshot")): return
    m = json.load(urllib.request.urlopen(SITE + "/release/bloodshot/cli/stable.json", timeout=60))["release"]["targets"]["linux-x64"]
    with tempfile.TemporaryDirectory(dir=d) as t:
        a = os.path.join(t, "cli.tgz"); _get(SITE + m["url"], a)
        if hashlib.sha256(open(a, "rb").read()).hexdigest() != m["sha256"]: raise RuntimeError("Bloodshot download failed its checksum")
        tarfile.open(a).extractall(t, filter="data")
        b = [p for p in glob.glob(os.path.join(t, "**", "bloodshot"), recursive=True) if os.path.isfile(p)][0]
        for x in os.listdir(os.path.dirname(b)):
            if x == "cli.tgz": continue
            dst = os.path.join(d, x)
            if not os.path.exists(dst): shutil.move(os.path.join(os.path.dirname(b), x), dst)
    os.chmod(os.path.join(d, "bloodshot"), 0o755)


def gl_libs(d):
    lib = os.path.join(d, "lib"); os.makedirs(lib, exist_ok=True)
    need = {"libGLU.so.1": "libglu1-mesa", "libOpenGL.so.0": "libopengl0", "libGLdispatch.so.0": "libglvnd0"}
    with tempfile.TemporaryDirectory(dir=d) as t:
        for so, pkg in need.items():
            if os.path.exists(os.path.join(lib, so)): continue
            subprocess.run(["apt-get", "download", pkg], cwd=t, check=True, capture_output=True)
            deb = glob.glob(os.path.join(t, pkg + "_*.deb"))[0]; x = os.path.join(t, pkg); os.makedirs(x)
            subprocess.run(["dpkg-deb", "-x", deb, x], check=True)
            for p in glob.glob(os.path.join(x, "**", so.split(".so")[0] + ".so*"), recursive=True):
                shutil.copy(os.path.realpath(p), os.path.join(lib, os.path.basename(p)))


def ffmpeg(d):
    from studio3d.bloodshot import setup_ffmpeg
    if not os.path.isfile(os.path.join(d, "ffmpeg", "bin", "ffmpeg")): setup_ffmpeg(os.path.join(d, "ffmpeg"))
    shutil.rmtree(os.path.join(d, "ffmpeg_mm", "root", "pkgs"), ignore_errors=True)


if __name__ == "__main__":
    d = os.path.abspath(sys.argv[1]); os.makedirs(d, exist_ok=True)
    cli(d); gl_libs(d); ffmpeg(d)
    print(json.dumps(dict(BLOODSHOT_BIN=os.path.join(d, "bloodshot"), BLOODSHOT_FFMPEG_DIR=os.path.join(d, "ffmpeg", "bin"))))
