# CreatorOne on Windows

CreatorOne's own lightweight Linux and container environment for Windows, in the spirit of OrbStack
(OrbStack itself is macOS-only and closed source; its GitHub repository holds only a README).
It is part of the one CreatorOne platform: the dashboard's **Windows host** tab is its interface.

## Architecture

```
Windows 10 2004+ / 11 / Server 2022+
├── CreatorOne host agent (c1host.ps1, PowerShell 5.1, no install)  ← dashboard "Windows host" tab, token
│     ├── WSL2 Linux environments: create from pinned images, start, stop, export, import, delete
│     ├── .wslconfig: RAM and cores for all Linux environments, nested virtualization
│     ├── Hyper-V virtual machines (only where Hyper-V is on): list, start, stop, checkpoint, export
│     └── backups: every environment exported with a SHA-256
└── c1-engine (WSL2, Ubuntu 24.04)
      ├── Docker Engine + Compose (Ubuntu packages, no Docker Desktop)
      ├── the CreatorOne platform (deploy/install.sh): Git, AI, RISC-V lab, remote access, dashboard
      ├── Firecracker microVMs, when /dev/kvm is present in the engine
      └── Windows workstations, same condition
```

| Need | Technology used | Notes |
|---|---|---|
| Linux environments | WSL2 | WSL1 only where WSL2 cannot run (no virtualization) |
| Containers, Compose, volumes, networks | Docker Engine in c1-engine | no Docker Desktop licence needed |
| Virtual machines | Hyper-V | optional; Windows Pro/Enterprise/Server |
| microVMs | Firecracker in c1-engine | needs nested virtualization (Windows 11 or Server 2022+, CPU support) |
| Windows workstations | QEMU/KVM in c1-engine | same condition as Firecracker |
| CPU and RAM | .wslconfig (all of WSL), Docker and cgroup caps inside | |
| Start after restart | Scheduled tasks at sign-in for the agent and the engine; systemd + `creatorone.service` inside | |

## Install

PowerShell as administrator:

    powershell -ExecutionPolicy Bypass -File infrastructure\creatorone-platform\windows\install.ps1

It checks Windows, switches WSL on if needed (one restart, then run again), sets the Linux RAM and
cores leaving Windows 4 GB, creates c1-engine with Docker, installs the platform inside it with the
Linux deployment kit, and connects the agent to the dashboard. Safe to run again.

## Recovery

- Windows restarts: the agent and the engine start at sign-in; inside, systemd starts Docker and the
  platform; the platform's watchdog restarts anything stopped and catches up a missed backup.
- An environment is broken: import its newest backup from the Windows host tab.
- Everything: the platform's own backup and restore (`scripts/restore.sh`) plus the environment exports.

## Benchmark

    powershell -ExecutionPolicy Bypass -File infrastructure\creatorone-platform\windows\bench.ps1

Writes `BENCH-windows.md` with create, start, export and import times and the Linux VM's memory.
