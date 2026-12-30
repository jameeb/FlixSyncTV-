#!/usr/bin/env python3
"""CreatorOne sizing: decides what runs together on this server and sets the limits.

Reads this machine's RAM, CPU cores, virtualization (/dev/kvm) and free disk, then
splits the RAM between: the host itself, the always-on services, the RISC-V lab,
the AI models and Windows workstations. Nothing is ever overbooked: every limit
below is a hard cap that Docker enforces.

  python3 deploy/size.py              # print the plan for this machine
  python3 deploy/size.py --write .env # also put the limits into .env
  python3 deploy/size.py --ram-gb 32 --cpus 8 --kvm yes   # plan for another machine

The numbers come from measured runs (deploy/MEASURED.md): peak memory of every
service over a 15-minute mixed load, model memory and speed per size, and the
memory of a Windows workstation while it installs and while it idles.
"""
import argparse, json, math, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MEASURED = json.load(open(os.path.join(HERE, "measured.json")))
GB = 1024.0


def detect():
    ram = 0
    for line in open("/proc/meminfo"):
        if line.startswith("MemTotal:"):
            ram = int(line.split()[1]) / 1024 / GB
    disk = shutil.disk_usage(os.environ.get("C1_DOCKER_ROOT", "/var/lib/docker") if os.path.exists(
        os.environ.get("C1_DOCKER_ROOT", "/var/lib/docker")) else "/").free / 2**30
    return {"ram_gb": round(ram, 1), "cpus": os.cpu_count() or 1,
            "kvm": os.path.exists("/dev/kvm") and os.access("/dev/kvm", os.R_OK | os.W_OK),
            "disk_free_gb": round(disk)}


def plan(ram_gb, cpus, kvm, disk_free_gb, ai=None):
    m = MEASURED
    out = {"machine": {"ram_gb": ram_gb, "cpus": cpus, "kvm": kvm, "disk_free_gb": disk_free_gb},
           "parts": [], "does_not_fit": [], "env": {}}
    left = ram_gb

    # 1. the host: kernel, Docker, page cache for Git and the databases
    host = max(m["host_reserve_gb"]["min"], ram_gb * m["host_reserve_gb"]["share"])
    left -= host
    out["parts"].append(("Host system and Docker", round(host, 1), "kept free, never given to a service"))

    # 2. always-on services (Git, database, vectors, dashboard, front door, remote access, workstation manager)
    core_peak = sum(m["service_peak_mb"][s] for s in m["core_services"]) / GB
    core = m["core_budget_gb"]
    left -= core
    out["parts"].append(("Git, database, vectors, dashboard, HTTPS, remote access", core,
                         "measured peak %.2f GB together; the rest is headroom for backups" % core_peak))
    if left < 0.5:
        out["does_not_fit"].append("This machine is below the minimum: the always-on services alone need about %.1f GB." % (host + core))
        return out

    # 3. RISC-V lab (simulation jobs, hard-capped)
    lab_gb = 1 if ram_gb < 12 else 2 if ram_gb < 24 else 4
    lab_cpu = 1 if cpus <= 2 else 2 if cpus < 12 else 4
    if lab_gb > left - 1:
        lab_gb = max(0.5, left - 1)
    left -= lab_gb
    out["parts"].append(("RISC-V lab", lab_gb, "cap for one simulation job at a time; %d cores" % lab_cpu))
    out["env"].update({"C1_LAB_MEM": "%dm" % (lab_gb * 1024), "C1_LAB_MEM_MB": str(int(lab_gb * 1024 * 0.75)),
                       "C1_LAB_CPUS": str(lab_cpu)})
    if lab_gb < m["riscv_need_gb"]["ibex_opentitan"]:
        out["does_not_fit"].append("Ibex OpenTitan builds need about %.1f GB; this lab cap only fits our own core and the small Ibex." %
                                   m["riscv_need_gb"]["ibex_opentitan"])

    # 3b. Firecracker microVMs (need KVM): a fixed share, hard-capped; the manager itself is small
    fc_gb = 0 if not kvm else (1 if ram_gb < 16 else 2 if ram_gb < 32 else 4)
    if fc_gb > left - 1:
        fc_gb = 0
    left -= fc_gb + (m["microvm_manager_gb"] if fc_gb else 0)
    out["env"].update({"C1_FC_MEM_GB": str(fc_gb), "C1_FC_CPUS": str(max(1, lab_cpu)),
                       "C1_FC_LIMIT": "%dm" % (fc_gb * 1024 + m["microvm_manager_gb"] * 1024 if fc_gb else 256)})
    if fc_gb:
        out["parts"].append(("Firecracker microVMs", fc_gb + m["microvm_manager_gb"], "%d GB for microVMs together, e.g. %d of 256 MB" % (fc_gb, fc_gb * 1024 // (256 + 64))))
    else:
        out["does_not_fit"].append("Firecracker microVMs cannot run: no hardware virtualization (/dev/kvm)." if not kvm else "No RAM left for Firecracker microVMs.")

    # 4. AI models: the biggest tier that still leaves room for at least one workstation (when Windows can run)
    ws_each = m["workstation"]["ram_gb"] + m["workstation"]["overhead_gb"]
    keep_for_ws = ws_each if kvm else 0
    tier = None
    for t in m["model_tiers"]:           # ordered small -> large
        if (ai and t["name"] == ai and t["ram_gb"] <= left) or (not ai and t["ram_gb"] <= left - keep_for_ws):
            tier = t
    if tier is None and m["model_tiers"][0]["ram_gb"] <= left:
        tier = m["model_tiers"][0]
    if tier is None:
        out["does_not_fit"].append("Local AI does not fit: the smallest models need %.1f GB." % m["model_tiers"][0]["ram_gb"])
        out["env"]["OLLAMA_MEM"] = "1g"
    else:
        left -= tier["ram_gb"]
        out["parts"].append(("AI models (%s)" % tier["name"], tier["ram_gb"], "%s; %s" % (", ".join(tier["models"]), tier["speed"])))
        out["env"]["OLLAMA_MEM"] = "%dm" % (tier["ram_gb"] * 1024)
        out["env"]["C1_MODELS"] = ",".join(tier["models"])
        bigger = [t for t in m["model_tiers"] if t["ram_gb"] > tier["ram_gb"]]
        if bigger and not ai:
            out["does_not_fit"].append("Bigger models (%s) do not fit next to the rest; they need %.0f GB for the models alone." %
                                       (bigger[0]["name"], bigger[0]["ram_gb"]))

    need = m["disk_gb"]["platform"] + m["disk_gb"].get("moved_code", 0) + tier_disk(tier)
    if disk_free_gb < need:
        out["does_not_fit"].append("Disk: the platform, the moved code and the AI models need about %d GB; this disk has %d GB free." % (need, disk_free_gb))

    # 5. Windows workstations get what is left, in whole workstations
    reserve = ram_gb - left              # everything above stays out of the workstations' reach
    out["env"]["C1_WS_RESERVE_RAM_GB"] = str(round(reserve, 1))
    out["env"]["C1_WS_RESERVE_CPUS"] = str(min(cpus - 1, lab_cpu + 1)) if cpus > 1 else "0"
    if not kvm:
        out["does_not_fit"].append("Windows workstations cannot run: this machine has no hardware virtualization (/dev/kvm). "
                                   "Switch on VT-x or AMD-V in the BIOS, or use a machine that has it.")
        n = 0
    else:
        n = int(left // ws_each)
        cores_ws = max(0, cpus - int(out["env"]["C1_WS_RESERVE_CPUS"]))
        n_cpu = int(cores_ws * m["workstation"]["cpu_overcommit"] // m["workstation"]["cpus"])
        n = min(n, n_cpu)
        disk_n = int(max(0, disk_free_gb - m["disk_gb"]["platform"] - m["disk_gb"].get("moved_code", 0) - tier_disk(tier)) // m["workstation"]["disk_gb"])
        if disk_n < n:
            out["does_not_fit"].append("Disk limits workstations to %d (each installed Windows uses about %d GB)." % (disk_n, m["workstation"]["disk_gb"]))
            n = disk_n
        out["parts"].append(("Windows workstations", round(n * ws_each, 1),
                             "%d at once, %g GB RAM and %d cores each" % (n, m["workstation"]["ram_gb"], m["workstation"]["cpus"])))
        if n == 0:
            out["does_not_fit"].append("No room left for a Windows workstation (each needs %.1f GB)." % ws_each)
    out["workstations"] = n
    out["unused_gb"] = round(left - n * ws_each, 1)
    return out


def tier_disk(tier):
    return tier["disk_gb"] if tier else 0


def write_env(path, env):
    lines = open(path).read().splitlines() if os.path.exists(path) else []
    keys = set(env)
    kept = [l for l in lines if not (re.match(r"^([A-Z0-9_]+)=", l) and l.split("=", 1)[0] in keys)]
    kept.append("# set by deploy/size.py for this machine")
    kept += ["%s=%s" % (k, v) for k, v in sorted(env.items())]
    open(path, "w").write("\n".join(kept) + "\n")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ram-gb", type=float); a.add_argument("--cpus", type=int)
    a.add_argument("--kvm", choices=["yes", "no"]); a.add_argument("--disk-gb", type=float)
    a.add_argument("--ai", choices=[t["name"] for t in MEASURED["model_tiers"]], default=os.environ.get("C1_AI_TIER") or None,
                   help="pick the AI model size yourself; workstations get what is left")
    a.add_argument("--write"); a.add_argument("--json", action="store_true")
    o = a.parse_args()
    d = detect()
    p = plan(o.ram_gb or d["ram_gb"], o.cpus or d["cpus"], (o.kvm == "yes") if o.kvm else d["kvm"],
             o.disk_gb if o.disk_gb is not None else d["disk_free_gb"], o.ai)
    if o.json:
        print(json.dumps(p, indent=1))
    else:
        mm = p["machine"]
        print("Machine: %.1f GB RAM, %d cores, virtualization %s, %d GB free disk" %
              (mm["ram_gb"], mm["cpus"], "yes" if mm["kvm"] else "no", mm["disk_free_gb"]))
        for name, gb, note in p["parts"]:
            print("  %-58s %5.1f GB  %s" % (name, gb, note))
        if "unused_gb" in p:
            print("  %-58s %5.1f GB" % ("Not allocated", p["unused_gb"]))
        for x in p["does_not_fit"]:
            print("Does not fit: " + x)
    if o.write:
        write_env(o.write, p["env"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
