"""Runs every test file under backend/tests from the repository root and writes one JSON summary. Never fails the build by itself:
the numbers are compared between versions. Usage: run_full_suite.py out.json"""
import collections, json, os, re, subprocess, sys, time
SITE, MONGO = "http://127.0.0.1:8080", "mongodb://127.0.0.1:27018"
env = dict(os.environ, REACT_APP_BACKEND_URL=SITE, MONGO_URL=MONGO, DB_NAME="suite", VOD_MEDIA_ROOT="/tmp/vod", EXPORT_OUTPUT_DIR="/tmp/exports", EXPORT_WORKER_TOKEN="ci",
           STUDIO_MEDIA_ROOT="/tmp/studio", LONGFORM_DIR="/tmp/longform", PYTHONPATH=os.path.abspath("backend"), JWT_SECRET_KEY="ci-site-jwt", E2E_MODE="one_site", E2E_STUDIOS=SITE,
           TESTS_SITE_MONGO_URL=MONGO, TESTS_SITE_DB_NAME="flixsync", E2E_VIEWER=SITE, STUDIO_DB="flixsync", VIEWER_DB="flixsync", E2E_WORK="/tmp/e2e")
# TESTS_SITE_*: the CI site's own throwaway database, so backend/tests/conftest.py can make one test account admin.
subprocess.run("sudo mkdir -p /mnt/encrypted_data && sudo chmod 777 /mnt/encrypted_data && sudo mkdir -p /app/backend && sudo chmod -R 777 /app", shell=True)   # the site's media folder; some suites write to it
for d in ("/tmp/vod", "/tmp/exports", "/tmp/studio", "/tmp/longform"): os.makedirs(d, exist_ok=True)
os.chdir("backend"); out = {"_ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split(" Copyright")[0]}
files = sorted(os.path.join(d, f) for d, _, fs in os.walk("tests") for f in fs if re.match(r"test_.*\.py$", f))
for f in files:
    src = open(f, encoding="utf-8").read()
    script = "def test_" not in src
    cmd = [sys.executable] + (["-I"] if f.endswith("test_e2e.py") else []) + [f] if script else [sys.executable, "-m", "pytest", "-q", "-rfEs", "-p", "no:cacheprovider", f]
    if f.endswith("creatorone_camera/test_integration.py"):
        cmd += [os.path.abspath(".."), "/tmp/openshot_edl_importer.py"]
    t = time.time()
    try:
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=1200); txt = p.stdout + p.stderr; rc = p.returncode
    except subprocess.TimeoutExpired as e:
        txt, rc = (e.stdout or b"").decode(errors="replace"), "timeout"
    last = txt.strip().splitlines()[-1] if txt.strip() else ""
    if script:
        ok = len(re.findall(r"^\s*(?:\[PASS\]|PASS\b)", txt, re.M)); bad = re.findall(r"^\s*(?:\[FAIL\]|FAIL\b)\s*(.{0,140})", txt, re.M); sk = 0
        m = re.findall(r"(\d+)/(\d+)[^\n]{0,30}passed", txt)
        if m and not ok: ok = int(m[-1][0]); bad = bad or ["?"] * (int(m[-1][1]) - ok)
        if rc not in (0,) and not bad: bad = ["did not finish: " + last[:160]]
        failed = len(bad)
    else:
        n = lambda w: int((re.findall(r"(\d+) %s" % w, last) or [0])[0])
        ok, failed, sk = n("passed"), n("failed") + n("error"), n("skipped"); bad = re.findall(r"^(?:FAILED|ERROR) (\S+)", txt, re.M)
        if rc not in (0, 1, 5) and not failed: failed, bad = 1, ["did not run: " + last[:160]]
    out[f] = {"passed": ok, "failed": failed, "skipped": sk, "seconds": round(time.time() - t), "failures": sorted(set(b.strip() for b in bad))[:60],
              "why": collections.Counter(re.sub(r"0x[0-9a-f]+", "", m)[:150] for m in re.findall(r"^E  +(\S.*)", txt, re.M)).most_common(6) if failed else []}
    print("%-48s passed %3d  failed %3d  skipped %3d  %4ds" % (f, ok, failed, sk, out[f]["seconds"]), flush=True)
    json.dump(out, open(sys.argv[1], "w"), indent=1)
tot = {k: sum(v[k] for v in out.values() if isinstance(v, dict)) for k in ("passed", "failed", "skipped")}
print("TOTAL", tot)
json.dump(dict(out, TOTAL=tot), open(sys.argv[1], "w"), indent=1)
