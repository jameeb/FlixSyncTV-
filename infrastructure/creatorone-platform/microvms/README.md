# CreatorOne microVMs (Firecracker)

Small isolated Linux machines inside the CreatorOne platform, managed from the dashboard's
**MicroVMs** tab. Built on Firecracker v1.19.0 and its jailer (Apache-2.0, official release
binaries, hash-checked); the manager (`manager/manager.py`) is our own code.

## How each microVM is isolated

- Firecracker runs under the **jailer**: its own chroot, user id 1500, its own cgroup with hard
  `memory.max`, `cpu.max` and `pids.max`.
- Its own disk file (copy of the base image, sparse) and its own **tap** device on its own `/30`.
- **No route anywhere**: IP forwarding is off, the manager's own ports are closed to microVMs, and
  microVMs cannot reach each other or the internet.
- A **policy** per microVM opens exactly these CreatorOne services on its gateway address:
  `git` (CreatorOne Git, port 3000) and `ai` (local models, port 11434). It can be changed while running.
- RAM is never overbooked: the manager refuses a microVM that does not fit in `C1_FC_MEM_GB`.

## What it does

| Action | How |
|---|---|
| Create, start, stop, restart, delete | dashboard or `POST /api/microvms/...` |
| CPU, RAM, disk per microVM | 1-8 vCPUs, 128 MB-16 GB, 1-64 GB |
| Snapshot and restore | full snapshot (memory + disk), restore brings it back exactly as it was |
| Recovery | a supervisor restarts any microVM that should be running, after a crash or a manager restart |
| Run a command | dashboard "Run", over SSH on the private tap link only |
| RISC-V job | our c1-rv32i reference model on its own tests, code fetched from CreatorOne Git |
| Monitoring | RAM and CPU time from each microVM's cgroup |

Guest: Firecracker's own CI image (Ubuntu 24.04, kernel 6.1.188), pinned and hash-checked.

## Where it runs

Firecracker needs Linux with KVM. It does not run on Windows itself. On a Windows machine it runs
inside the CreatorOne Linux engine (WSL2) when Windows exposes nested virtualization there; the
Windows host tab shows whether `/dev/kvm` is present in the engine.

## Measured (GitHub runner, 4 cores, 16 GB, KVM)

See `tests/microvms_ci.py` and the Claude Doc for the latest run.
