"""CreatorOne RISC-V lab worker: simulation, ISA tests and synthesis estimates.

Runs inside its own container on a private network shared only with Git and the
control dashboard. It cannot reach the model runtime, the vector store, the
database or the internet. It clones code from CreatorOne Git with a read-only
account and runs one fixed kind of job at a time, each with its own CPU-time,
memory and wall-clock limits, so a runaway simulation cannot starve Git or AI.

Simulation only. Synthesis numbers are estimates from open tools for a chip
family; nothing here has been run on an FPGA board or physical silicon.

Environment:
  C1_LAB_PORT         8090
  C1_LAB_GIT          http://gitea:3000
  C1_LAB_ORG          creatorone
  C1_SECRETS          /run/secrets        (riscv_lab_token, riscv_lab_git_token)
  C1_LAB_WORK         /work
  C1_LAB_CPU_S        1800    CPU seconds per job
  C1_LAB_MEM_MB       3072    address-space limit per job process
  C1_LAB_WALL_S       2400    wall-clock limit per job
  C1_LAB_ALLOW_STRESS 0       1 enables the "stress" job used by the isolation tests
"""
import hmac
import json
import os
import queue
import re
import resource
import shutil
import signal
import subprocess
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENV = os.environ.get
GIT = ENV("C1_LAB_GIT", "http://gitea:3000").rstrip("/")
ORG = ENV("C1_LAB_ORG", "creatorone")
SECRETS = ENV("C1_SECRETS", "/run/secrets")
WORK = ENV("C1_LAB_WORK", "/work")
CPU_S = int(ENV("C1_LAB_CPU_S", "1800"))
MEM_MB = int(ENV("C1_LAB_MEM_MB", "3072"))
WALL_S = int(ENV("C1_LAB_WALL_S", "2400"))
STRESS = ENV("C1_LAB_ALLOW_STRESS", "0") == "1"
REF_RE = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
LOCK = threading.Lock()
Q = queue.Queue()
JOBS = {}          # id -> job record (also saved to WORK/jobs/<id>/job.json)
SEQ = [0]


def secret(n):
    p = os.path.join(SECRETS, n)
    return open(p).read().strip() if os.path.exists(p) else ""


def jdir(jid):
    return os.path.join(WORK, "jobs", "%06d" % jid)


def save(job):
    os.makedirs(jdir(job["id"]), exist_ok=True)
    with open(os.path.join(jdir(job["id"]), "job.json"), "w") as f:
        json.dump(job, f, indent=1)


def limits(cpu_s, mem_mb):
    def fn():
        os.setsid()                                   # own process group: the whole job is killed together
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_s, cpu_s + 5))
        resource.setrlimit(resource.RLIMIT_AS, (mem_mb << 20, mem_mb << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        with open("/proc/self/oom_score_adj", "w") as f:  # if memory runs out, the job dies first, not the worker
            f.write("1000")
    return fn


class Run:
    """Runs the steps of one job and keeps a combined log."""

    def __init__(self, job, cpu_s=CPU_S, mem_mb=MEM_MB):
        self.job, self.cpu_s, self.mem_mb = job, cpu_s, mem_mb
        self.log = open(os.path.join(jdir(job["id"]), "log.txt"), "a")
        self.deadline = time.time() + WALL_S

    def sh(self, cmd, cwd, check=True, env=None, mem_mb=None):
        self.log.write("$ %s\n" % (cmd if isinstance(cmd, str) else " ".join(cmd)))
        self.log.flush()
        left = self.deadline - time.time()
        if left <= 0:
            raise RuntimeError("wall-clock limit reached")
        e = dict(os.environ, HOME=WORK, **(env or {}))
        p = subprocess.Popen(cmd, shell=isinstance(cmd, str), cwd=cwd, stdout=self.log, stderr=subprocess.STDOUT, env=e,
                             preexec_fn=limits(self.cpu_s, mem_mb or self.mem_mb))
        try:
            rc = p.wait(timeout=left)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            self.log.write("killed: wall-clock limit (%d s)\n" % WALL_S)
            raise RuntimeError("wall-clock limit reached")
        if rc < 0:
            self.log.write("killed by signal %d (%s)\n" % (-rc, {9: "memory or time limit", 24: "CPU-time limit", 11: "crash"}.get(-rc, "")))
        if check and rc != 0:
            raise RuntimeError("step failed (exit %d): %s" % (rc, cmd if isinstance(cmd, str) else cmd[0]))
        return rc

    def clone(self, repo, ref):
        dst = os.path.join(jdir(self.job["id"]), "src")
        tok = secret("riscv_lab_git_token")
        url = "%s/%s/%s.git" % (GIT, ORG, repo)
        # the token goes through an environment variable, never on the command line or in the log
        env = {"GIT_TERMINAL_PROMPT": "0", "C1_TOK": tok,
               "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "credential.helper",
               "GIT_CONFIG_VALUE_0": "!f() { echo username=riscv-lab; echo password=$C1_TOK; }; f"}
        self.sh(["git", "clone", "-q", "--depth", "1", "--branch", ref, url, dst], WORK, env=env)
        out = subprocess.run(["git", "-C", dst, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.job["commit"] = out
        return dst

    def tail(self, n=60):
        self.log.flush()
        return open(self.log.name, errors="replace").read().splitlines()[-n:]


# ------------------------------------------------------------------ job kinds
def k_c1_tests(r, p):
    src = r.clone(p.get("repo", "c1-rv32i"), p["ref"])
    n = max(0, min(int(p.get("random", 500)), 5000))
    r.sh(["make", "-C", "sw"], src)
    out = {}
    for sim in ("verilator", "iverilog"):
        r.sh(["python3", "tools/rv32i.py", "run", "--sim", sim, "--random", str(n), "--out", "results"], src, check=False)
        f = os.path.join(src, "results", "c1-rv32i-%s.json" % sim)
        out[sim] = json.load(open(f))["summary"] if os.path.exists(f) else {"error": "no result"}
    mut = []
    for m in sorted(os.listdir(os.path.join(src, "tests-mutants"))) if os.path.isdir(os.path.join(src, "tests-mutants")) else []:
        r.sh(["python3", "tools/rv32i.py", "run", "--sim", "verilator", "--random", "50", "--rtl", "tests-mutants/" + m,
              "--out", "results/mut-" + m], src, check=False)
        f = os.path.join(src, "results", "mut-" + m, "c1-rv32i-verilator-mutant.json")
        s = json.load(open(f))["summary"] if os.path.exists(f) else {}
        mut.append({"mutant": m, "caught": bool(s) and s["passed"] < s["tests"], "passed": s.get("passed"), "tests": s.get("tests")})
    ok = all(v.get("passed") == v.get("tests") and v.get("tests") for v in out.values()) and all(m["caught"] for m in mut)
    return ok, {"simulators": out, "mutants": mut}


def k_c1_synth(r, p):
    src = r.clone(p.get("repo", "c1-rv32i"), p["ref"])
    r.sh(["yosys", "-q", "-p", "read_verilog rtl/c1_rv32i.v; synth_ice40 -top c1_rv32i -json c1.json; tee -o yosys-stat.txt stat"], src)
    r.sh(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", "c1.json", "--pcf-allow-unconstrained", "--freq", "12",
          "--seed", "1", "--asc", "c1.asc", "--log", "pnr.txt"], src)
    pnr, st = open(os.path.join(src, "pnr.txt")).read(), open(os.path.join(src, "yosys-stat.txt")).read()
    lc = re.findall(r"ICESTORM_LC:\s+(\d+)/\s*(\d+)", pnr)
    fmax = re.findall(r"Max frequency for clock[^:]*: ([\d.]+) MHz", pnr)
    luts = re.search(r"SB_LUT4\s+(\d+)", st)
    res = {"target": "iCE40 HX8K (estimate, no board)", "logic_cells": int(lc[-1][0]) if lc else None,
           "logic_cells_total": int(lc[-1][1]) if lc else None, "lut4": int(luts.group(1)) if luts else None,
           "fmax_mhz_estimate": float(fmax[-1]) if fmax else None}
    return res["logic_cells"] is not None, res


def k_ibex(r, p):
    src = r.clone(p.get("repo", "ibex"), p["ref"])
    cfg = p.get("config", "small")
    if cfg not in ("small", "opentitan", "maxperf"):
        raise RuntimeError("unknown Ibex config")
    opts = subprocess.run(["python3", "util/ibex_config.py", cfg, "fusesoc_opts"], cwd=src, capture_output=True, text=True).stdout.split()
    r.sh(["fusesoc", "--cores-root=.", "run", "--target=sim", "--setup", "lowrisc:ibex:ibex_simple_system"] + opts, src, mem_mb=6144)
    bdir = os.path.join(src, "build", "lowrisc_ibex_ibex_simple_system_0", "sim-verilator")
    # Verilator 5 is stricter than the 4.210 that Ibex's own CI uses: keep Ibex's options and
    # add two switches so its known combinational-loop warnings are reported, not fatal
    cm = os.path.join(bdir, "config.mk")
    txt = open(cm).read()
    if "-Wno-UNOPTFLAT" not in txt:
        txt = re.sub(r"^(VERILATOR_OPTIONS\s*:=.*)$", r"\1 -Wno-UNOPTFLAT -Wno-fatal", txt, flags=re.M)
        open(cm, "w").write(txt)
    t0 = time.time()
    r.sh(["make", "-j", str(min(os.cpu_count() or 2, 4))], bdir, mem_mb=6144)
    build_s = round(time.time() - t0, 1)
    results = []
    tests = ["hello_test"] + (["pmp_smoke_test", "dit_test", "dummy_instr_test"] if cfg == "opentitan" else [])
    for t in tests:
        sw = os.path.join(src, "examples", "sw", "simple_system", t)
        r.sh(["make", "-C", sw, "CC=riscv64-unknown-elf-gcc", "ARCH=rv32imc_zicsr"], src)
        run = os.path.join(jdir(r.job["id"]), "run-" + t)
        os.makedirs(run, exist_ok=True)
        t1 = time.time()
        r.sh([os.path.join(bdir, "Vibex_simple_system"), "--meminit=ram," + os.path.join(sw, t + ".elf")], run, check=False)
        lg = open(os.path.join(run, "ibex_simple_system.log"), errors="replace").read() if os.path.exists(os.path.join(run, "ibex_simple_system.log")) else ""
        pc = open(os.path.join(run, "ibex_simple_system_pcount.csv")).read() if os.path.exists(os.path.join(run, "ibex_simple_system_pcount.csv")) else ""
        cyc = re.search(r"Cycles,(\d+)", pc)
        if t == "hello_test":
            ok = "Hello simple system" in lg
        elif t == "pmp_smoke_test":   # locks a read-only PMP region, then writes to it: must end in a store access fault
            ok = "MCAUSE: 0x00000007" in lg
        else:
            ok = "PASS: All test sequences behaved as expected" in lg
        results.append({"test": t, "pass": ok, "sim_s": round(time.time() - t1, 2), "cycles": int(cyc.group(1)) if cyc else None,
                        "output": lg[:200]})
    return all(x["pass"] for x in results), {"config": cfg, "verilate_and_compile_s": build_s, "tests": results}


def k_stress(r, p):
    """Only for the isolation tests: a deliberately runaway job."""
    if not STRESS:
        raise RuntimeError("stress jobs are switched off")
    what = p.get("what", "cpu")
    secs = min(int(p.get("seconds", 60)), 600)
    if what == "cpu":    # every core spinning until the CPU-time limit stops each process
        r.cpu_s = secs
        prog = ("import multiprocessing as mp, os, sys\n"
                "def spin():\n    while True: pass\n"
                "ps = [mp.Process(target=spin) for _ in range(os.cpu_count() or 2)]\n"
                "[p.start() for p in ps]; [p.join() for p in ps]\n"
                "codes = [p.exitcode for p in ps]; print('spinners ended with', codes)\n"
                "sys.exit(0 if all(c == -24 for c in codes) else 3)\n")   # -24 = SIGXCPU, the CPU-time limit
        rc = r.sh(["python3", "-c", prog], WORK, check=False)
        return rc == 0, {"what": what, "stopped_by_limit": rc == 0, "exit": rc, "cpu_limit_s": secs}
    else:                # keeps allocating until the memory limit stops it
        rc = r.sh(["python3", "-c", "b=[]\nwhile True: b.append(bytearray(64<<20))"], WORK, check=False, mem_mb=int(p.get("mb", 1024)))
    return rc != 0, {"what": what, "stopped_by_limit": rc != 0, "exit": rc}


KINDS = {
    "c1-rv32i-tests": (k_c1_tests, "Our core: every RV32I instruction, random programs and a C program, checked against the reference model on Verilator and Icarus; planted bugs must be caught"),
    "c1-rv32i-synth": (k_c1_synth, "Our core: size and speed estimate for an iCE40 HX8K chip with Yosys and nextpnr (estimate only, no board)"),
    "ibex-sim": (k_ibex, "lowRISC Ibex: build the simple system with Verilator and run test programs (simulation only)"),
    "stress": (k_stress, "Isolation test only: a runaway job that the limits must stop"),
}


def worker():
    while True:
        jid = Q.get()
        job = JOBS[jid]
        job.update(state="running", started=time.time())
        save(job)
        r = Run(job)
        try:
            ok, res = KINDS[job["kind"]][0](r, job["params"])
            job.update(ok=bool(ok), result=res)
        except Exception as e:
            job.update(ok=False, error=str(e)[:300])
            r.log.write(traceback.format_exc())
        job.update(state="done", finished=time.time(), seconds=round(time.time() - job["started"], 1), log_tail=r.tail(40))
        r.log.close()
        save(job)
        # keep the last 50 jobs on disk
        old = sorted(JOBS)[:-50]
        for k in old:
            shutil.rmtree(jdir(k), ignore_errors=True)
            JOBS.pop(k, None)


def load():
    d = os.path.join(WORK, "jobs")
    os.makedirs(d, exist_ok=True)
    for n in sorted(os.listdir(d)):
        try:
            j = json.load(open(os.path.join(d, n, "job.json")))
        except Exception:
            continue
        if j.get("state") != "done":
            j.update(state="done", ok=False, error="the lab restarted during this job")
        JOBS[j["id"]] = j
        SEQ[0] = max(SEQ[0], j["id"])


class H(BaseHTTPRequestHandler):
    server_version = "CreatorOneRiscvLab"

    def log_message(self, fmt, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def authed(self):
        tok = secret("riscv_lab_token")
        return bool(tok) and hmac.compare_digest(self.headers.get("X-C1-Lab-Token", ""), tok)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/healthz":
            return self.send(200, {"ok": True, "queued": Q.qsize()})
        if not self.authed():
            return self.send(401, {"error": "token needed"})
        if path == "/kinds":
            return self.send(200, {k: v[1] for k, v in KINDS.items() if k != "stress" or STRESS})
        if path == "/jobs":
            return self.send(200, {"jobs": [{k: v for k, v in j.items() if k != "log_tail"} for j in sorted(JOBS.values(), key=lambda j: -j["id"])[:30]]})
        m = re.match(r"^/jobs/(\d+)(/log)?$", path)
        if m and int(m.group(1)) in JOBS:
            j = JOBS[int(m.group(1))]
            if m.group(2):
                p = os.path.join(jdir(j["id"]), "log.txt")
                lines = open(p, errors="replace").read().splitlines()[-400:] if os.path.exists(p) else []
                return self.send(200, {"id": j["id"], "lines": lines})
            return self.send(200, j)
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.authed():
            return self.send(401, {"error": "token needed"})
        if self.path != "/jobs":
            return self.send(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length") or 0)
        b = json.loads(self.rfile.read(min(n, 65536)) or b"{}")
        kind = str(b.get("kind", ""))
        if kind not in KINDS or (kind == "stress" and not STRESS):
            return self.send(400, {"error": "unknown job kind"})
        params = b.get("params") or {}
        params["ref"] = str(params.get("ref") or ("master" if kind == "ibex-sim" else "main"))
        if not REF_RE.match(params["ref"]) or params["ref"].startswith("-"):
            return self.send(400, {"error": "bad branch name"})
        for k in ("repo",):
            if k in params and params[k] not in ("c1-rv32i", "ibex"):
                return self.send(400, {"error": "repo must be c1-rv32i or ibex"})
        with LOCK:
            SEQ[0] += 1
            jid = SEQ[0]
        JOBS[jid] = {"id": jid, "kind": kind, "params": params, "by": str(b.get("by", ""))[:64], "state": "queued", "queued": time.time()}
        save(JOBS[jid])
        Q.put(jid)
        return self.send(202, {"id": jid})


def main():
    load()
    threading.Thread(target=worker, daemon=True).start()
    port = int(ENV("C1_LAB_PORT", "8090"))
    print("CreatorOne RISC-V lab on port", port, flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    main()
