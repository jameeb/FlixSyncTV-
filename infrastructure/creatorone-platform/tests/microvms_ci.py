"""CreatorOne microVMs (Firecracker): end-to-end test on a Linux machine with KVM.

Starts the platform, then through the dashboard creates and runs Firecracker microVMs and
measures them. Checks: boot time and memory, CPU/RAM caps inside the guest, isolation
(no internet, no other microVM, only the ports the policy allows), Git and AI through the
policy, our RISC-V core's reference model run inside a microVM from the Git copy and
compared with the same run on the host, snapshot and restore, crash and restart
recovery, several microVMs at once, the capacity limit, and the dashboard audit log.

    sudo python3 tests/microvms_ci.py
Writes results/RESULTS-microvms.md and results/results-microvms.json.
"""
import hashlib
import json
import os
import ssl
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import platform_ci as P  # noqa: E402

RES, META = P.RESULTS, P.META
check, sh, dc, https, wait = P.check, P.sh, P.dc, P.https, P.wait
H = {"X-C1-Request": "1"}
COOKIE = [""]


def api(method, path, body=None, timeout=900):
    st, r, _ = https(method, "control", path, body, headers=H if method == "POST" else None, cookie=COOKIE[0], timeout=timeout)
    return st, r


def vms():
    st, r = api("GET", "/api/microvms")
    return {v["name"]: v for v in (r or {}).get("microvms", [])}, (r or {})


def run(name, cmd, timeout=120):
    st, r = api("POST", "/api/microvms/%s/exec" % name, {"command": cmd, "timeout": timeout}, timeout + 30)
    return r or {}


def host_reference(n):
    """The same reference-model run as inside the microVM, on this machine, from the same Git copy."""
    code = r'''
import hashlib, json, sys, os
sys.path.insert(0, os.path.join(sys.argv[1], "tools")); import rv32i as r
h = hashlib.sha256(); n = 0
progs = list(r.directed().items()) + [("random-%d" % s, r.random_prog(s)) for s in range(int(sys.argv[2]))]
for name, prog in progs:
    x, sig, steps = r.iss([r.enc(i) for i in r.based(prog)])
    h.update(json.dumps([name, x, sig]).encode()); n += 1
print(json.dumps({"programs": n, "sha256": h.hexdigest()}))
'''
    p = subprocess.run([sys.executable, "-c", code, os.path.join(P.ROOT, "riscv", "cores", "c1-rv32i"), str(n)], capture_output=True, text=True)
    return json.loads(p.stdout.strip().splitlines()[-1])


def main():
    os.chdir(P.ROOT)
    kvm = os.path.exists("/dev/kvm")
    META["cpus"], META["ram_gb"] = os.cpu_count(), round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    check("MV0", "This machine has KVM for Firecracker", kvm, "%d CPUs, %.1f GB RAM" % (META["cpus"], META["ram_gb"]))
    if not kvm:
        return finish()
    with open("/etc/hosts", "a") as f:
        f.write("127.0.0.1 git.%s control.%s\n" % (P.DOMAIN, P.DOMAIN))
    sh("bash scripts/setup.sh")
    with open(".env", "a") as f:
        f.write("\nC1_FC_MEM_GB=4\nC1_FC_CPUS=4\nC1_FC_LIMIT=4608m\nOLLAMA_MEM=3g\n")
    t0 = time.time()
    dc("up -d --build postgres gitea ollama qdrant control caddy microvm-manager riscv-lab", timeout=3600)
    sh("bash scripts/bootstrap.sh", timeout=1800)
    META["platform_start_s"] = round(time.time() - t0)
    wait(lambda: dc("exec -T caddy test -f /data/caddy/pki/authorities/local/root.crt", check_=False).returncode == 0, 120)
    ca = os.path.join(P.ROOT, "results", "caddy-root.crt")
    os.makedirs(os.path.dirname(ca), exist_ok=True)
    sh("docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt %s" % ca)
    P.CTX = ssl.create_default_context(cafile=ca)
    wait(lambda: https("GET", "control", "/api/healthz")[0] == 200, 300)
    st, body, hdr = https("POST", "control", "/api/login", {"user": "jamee", "password": P.secret("gitea_admin_password")})
    COOKIE[0] = (hdr.get("Set-Cookie") or "").split(";")[0]
    # our RISC-V core into CreatorOne Git (branch dev), as the platform test does
    import shutil, tempfile
    d = os.path.join(tempfile.mkdtemp(), "c1-rv32i")
    shutil.copytree(os.path.join(P.ROOT, "riscv", "cores", "c1-rv32i"), d, ignore=shutil.ignore_patterns("results", "*.elf", "*.bin", "__pycache__"))
    tok = P.secret("gitea_admin_token")
    gg = lambda *a: subprocess.run(["git", "-c", "http.sslCAInfo=" + ca, "-c", "user.name=c1", "-c", "user.email=c1@c1.lan"] + list(a), cwd=d, capture_output=True, text=True)
    gg("init", "-q", "-b", "dev"); gg("add", "-A"); gg("commit", "-qm", "c1-rv32i")
    META["riscv_push"] = gg("push", "-q", "--force", "https://jamee:%s@git.%s/creatorone/c1-rv32i.git" % (tok, P.DOMAIN), "dev").returncode
    # a small model for the AI policy check
    api("POST", "/api/models/pull", {"name": P.MODELS[0]})
    # guest images are downloaded and checked by the manager on first use
    wait(lambda: vms()[1].get("ok"), 300)

    # MV1 boot
    st, r = api("POST", "/api/microvms/create", {"name": "vm1", "vcpus": 2, "mem_mb": 512, "disk_gb": 4, "policy": ["git"]}, 900)
    v, info = vms()
    first = r or {}
    st2, r2 = api("POST", "/api/microvms/vm1/restart", {})
    boot = (r2 or {}).get("ready_s")
    mem = v.get("vm1", {}).get("stats", {})
    check("MV1", "A microVM is created from the dashboard and boots to a shell (Firecracker under its jailer)",
          st == 200 and first.get("ok") and (r2 or {}).get("ok"),
          "first boot incl. disk %ss; boot to SSH %ss; RAM in use %s MB of 512; %s" % (first.get("ready_s"), boot, mem.get("mem_mb"), info.get("firecracker")))
    META["boot_s"] = boot

    # MV2 caps inside the guest
    g = run("vm1", "nproc; awk '/MemTotal/ {print $2}' /proc/meminfo; df -BG / | awk 'NR==2 {print $2}'; uname -r")
    out = (g.get("stdout") or "").split()
    ok2 = len(out) >= 4 and out[0] == "2" and 400_000 < int(out[1]) < 530_000 and out[2] in ("4G", "3G")
    jail = sh("docker compose exec -T microvm-manager sh -c 'cat /proc/$(pgrep -f \"id c1-vm1\" | head -1)/status | grep -E \"^Uid\" ; "
              "cat /sys/fs/cgroup/c1fc/c1-vm1/memory.max /sys/fs/cgroup/c1fc/c1-vm1/cpu.max'", check_=False).stdout.split()
    check("MV2", "Its CPU, RAM and disk are what was asked, and Firecracker runs as its own user under hard caps",
          ok2 and "1500" in jail, "guest sees %s vCPUs, %s kB RAM, %s disk, kernel %s; host side: %s" % (tuple(out[:4]) + (" ".join(jail),)))

    # MV3 isolation
    st, r = api("POST", "/api/microvms/create", {"name": "vm2", "vcpus": 1, "mem_mb": 256, "policy": []}, 900)
    v, _ = vms()
    ip1, gw1, ip2, gw2 = v["vm1"]["ip"], v["vm1"]["gateway"], v["vm2"]["ip"], v["vm2"]["gateway"]
    probe = "timeout 4 bash -c '</dev/tcp/%s/%d' 2>/dev/null && echo open || echo closed"
    res = {
        "internet": run("vm1", "timeout 5 curl -s -o /dev/null -w %{http_code} https://github.com || echo none").get("stdout", "").strip(),
        "vm2_from_vm1": run("vm1", (probe % (ip2, 22)).replace("open", "reached").replace("closed", "blocked")).get("stdout", "").strip(),
        "git_vm1": run("vm1", probe % (gw1, 3000)).get("stdout", "").strip(),
        "ai_vm1": run("vm1", probe % (gw1, 11434)).get("stdout", "").strip(),
        "git_vm2": run("vm2", probe % (gw2, 3000)).get("stdout", "").strip(),
        "manager_api_vm1": run("vm1", probe % (gw1, 8096)).get("stdout", "").strip(),
    }
    ok3 = res["internet"].replace("000", "").replace("none", "") == "" and res["vm2_from_vm1"] == "blocked" and res["git_vm1"] == "open" and \
        res["ai_vm1"] == "closed" and res["git_vm2"] == "closed" and res["manager_api_vm1"] == "closed"
    check("MV3", "Isolation: no internet, no other microVM, no manager; only the ports its policy allows", ok3, json.dumps(res))

    # MV4 policy change at run time: AI on for vm1, then a real answer from the local model
    api("POST", "/api/microvms/vm1/policy", {"policy": ["git", "ai"]})
    q = run("vm1", "curl -s http://%s:11434/api/generate -d '{\"model\":\"%s\",\"prompt\":\"Say OK.\",\"stream\":false,\"options\":{\"num_predict\":8}}'" % (gw1, P.MODELS[0]), 300)
    try:
        ans = json.loads(q.get("stdout") or "{}").get("response", "")
    except Exception:
        ans = ""
    check("MV4", "Policy changed from the dashboard: the microVM now reaches the local AI and gets an answer", bool(ans.strip()), "answer: %r" % ans[:60])

    # MV5 RISC-V reference model inside the microVM from the Git copy, compared with the host
    t0 = time.time()
    st, r = api("POST", "/api/microvms/vm1/riscv", {"random": 1000, "ref": "dev"}, 1200)
    ref = host_reference(1000)
    r = r or {}
    check("MV5", "Our RISC-V core's reference model runs inside a microVM on code fetched from CreatorOne Git; results match the host's",
          r.get("ok") and r.get("sha256") == ref["sha256"] and r.get("programs") == ref["programs"] and r.get("sum_1_to_9_ok"),
          "%s programs in %ss inside, same result hash as host: %s %s" % (r.get("programs"), r.get("s"), r.get("sha256") == ref["sha256"], r.get("error", "")))

    # MV6 snapshot and restore
    run("vm1", "echo before > /root/mark; sync")
    st, s = api("POST", "/api/microvms/vm1/snapshot", {})
    s = s or {}
    run("vm1", "echo after > /root/mark; sync")
    st, rr = api("POST", "/api/microvms/vm1/restore", {"snapshot": s.get("snapshot")})
    rr = rr or {}
    mark = run("vm1", "cat /root/mark").get("stdout", "").strip()
    check("MV6", "Snapshot and restore: a running microVM is saved and brought back exactly as it was",
          s.get("ok") and rr.get("ok") and mark == "before",
          "snapshot %ss (%s MB on disk), restore %ss, reachable %ss later; file after restore: %r" % (
              s.get("took_s"), s.get("size_mb"), rr.get("restore_s"), rr.get("reachable_after_s"), mark))
    META["snapshot"] = {"take_s": s.get("took_s"), "size_mb": s.get("size_mb"), "restore_s": rr.get("restore_s")}

    # MV7 crash recovery: Firecracker killed, then the manager container restarted
    sh("docker compose exec -T microvm-manager pkill -9 -f 'id c1-vm2'", check_=False)
    back1 = wait(lambda: run("vm2", "true").get("rc") == 0, 120, 2)
    dc("restart microvm-manager", timeout=300)
    back2 = wait(lambda: all(run(n, "true").get("rc") == 0 for n in ("vm1", "vm2")), 300, 3)
    check("MV7", "Recovery: a killed microVM and a restarted manager bring the microVMs back by themselves",
          back1 is not None and back2 is not None, "after kill %ss; after manager restart %ss" % (back1, back2))

    # MV8 several at once, measured
    made = []
    t0 = time.time()
    for i in range(3, 8):
        st, r = api("POST", "/api/microvms/create", {"name": "vm%d" % i, "vcpus": 1, "mem_mb": 256, "policy": []}, 900)
        if st == 200 and (r or {}).get("ok"):
            made.append("vm%d" % i)
    v, info = vms()
    rss = {n: v[n]["stats"].get("mem_mb") for n in v if v[n]["state"] == "running"}
    host_free = round(int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) / 2**20, 2)
    allok = all(run(n, "true").get("rc") == 0 for n in v if v[n]["state"] == "running")
    check("MV8", "Several microVMs at once: each boots and answers; memory measured",
          len(made) == 5 and allok, "%d running together; RAM each (MB) %s; host free %s GB" % (len(rss), rss, host_free))
    META["concurrent"] = {"running": len(rss), "mem_mb": rss, "host_free_gb": host_free}

    # MV9 capacity: RAM is never overbooked
    st, r = api("POST", "/api/microvms/create", {"name": "big", "vcpus": 1, "mem_mb": 4096, "policy": []}, 300)
    check("MV9", "A microVM that would overbook the RAM set aside for microVMs is refused", st == 409, "status %s: %s" % (st, (r or {}).get("error")))

    # MV10 audit
    st, a = api("GET", "/api/audit")
    evs = [e for e in (a or {}).get("recent", []) if str(e.get("action", "")).startswith("microvm-")]
    check("MV10", "Every microVM action from the dashboard is in the platform's tamper-evident audit log, and the chain verifies",
          len(evs) >= 8 and (a or {}).get("chain_ok"), "%d microVM events among the last 50; chain ok %s" % (len(evs), (a or {}).get("chain_ok")))
    for n in list(v):
        api("POST", "/api/microvms/%s/delete" % n, {})
    return finish()


def finish():
    out = os.path.join(P.ROOT, "results")
    os.makedirs(out, exist_ok=True)
    data = {"meta": META, "tests": RES, "passed": sum(r["pass"] for r in RES), "total": len(RES)}
    json.dump(data, open(os.path.join(out, "results-microvms.json"), "w"), indent=1)
    lines = ["# CreatorOne microVMs (Firecracker): results", "", "%d of %d checks passed." % (data["passed"], data["total"]), "",
             "| ID | Check | Result | Detail |", "| --- | --- | --- | --- |"]
    lines += ["| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["pass"] else "FAIL", str(r["detail"]).replace("|", "/")) for r in RES]
    open(os.path.join(out, "RESULTS-microvms.md"), "w").write("\n".join(lines) + "\n")
    dc("logs --no-color --tail 200 microvm-manager > results/microvm-manager.log 2>&1", check_=False)
    sh("docker compose exec -T microvm-manager sh -c 'tail -n 60 /state/vms/*/console.log' > results/microvm-consoles.txt 2>&1", check_=False)
    sh("chmod -R a+rX results", check_=False)
    sys.exit(0 if RES and all(r["pass"] for r in RES) else 1)


if __name__ == "__main__":
    main()
