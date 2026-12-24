#!/usr/bin/env python3
"""RV32I tools for CreatorOne's RISC-V section (our own code, standard library only):

- an instruction encoder (enough of an assembler to write tests),
- a golden-model instruction-set simulator (ISS) written from the RISC-V spec,
- directed tests for every RV32I instruction and seeded random programs,
- a runner that simulates each program on the Verilog core (Icarus or
  Verilator) and on the ISS, then compares all 32 registers and the data
  signature (differential verification).

  python3 rv32i.py run --sim iverilog --random 200 --out results/
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time

M = 0xFFFFFFFF
HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.dirname(HERE)   # the c1-rv32i folder (repo root)


# ------------------------------------------------------------------ encoder
def _r(f7, rs2, rs1, f3, rd, op): return (f7 << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op
def _i(imm, rs1, f3, rd, op): return ((imm & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op
def _s(imm, rs2, rs1, f3, op): return (((imm >> 5) & 0x7F) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | ((imm & 0x1F) << 7) | op


def _b(imm, rs2, rs1, f3):
    return (((imm >> 12) & 1) << 31) | (((imm >> 5) & 0x3F) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (((imm >> 1) & 0xF) << 8) | (((imm >> 11) & 1) << 7) | 0x63


def _j(imm, rd):
    return (((imm >> 20) & 1) << 31) | (((imm >> 1) & 0x3FF) << 21) | (((imm >> 11) & 1) << 20) | (((imm >> 12) & 0xFF) << 12) | (rd << 7) | 0x6F


R = {"add": (0, 0), "sub": (0x20, 0), "sll": (0, 1), "slt": (0, 2), "sltu": (0, 3), "xor": (0, 4), "srl": (0, 5), "sra": (0x20, 5), "or": (0, 6), "and": (0, 7)}
I = {"addi": 0, "slti": 2, "sltiu": 3, "xori": 4, "ori": 6, "andi": 7}
SH = {"slli": (0, 1), "srli": (0, 5), "srai": (0x20, 5)}
LD = {"lb": 0, "lh": 1, "lw": 2, "lbu": 4, "lhu": 5}
ST = {"sb": 0, "sh": 1, "sw": 2}
BR = {"beq": 0, "bne": 1, "blt": 4, "bge": 5, "bltu": 6, "bgeu": 7}


def enc(ins):
    m, *a = ins
    if m in R: return _r(R[m][0], a[2], a[1], R[m][1], a[0], 0x33)
    if m in I: return _i(a[2], a[1], I[m], a[0], 0x13)
    if m in SH: return _r(SH[m][0], a[2] & 31, a[1], SH[m][1], a[0], 0x13)
    if m in LD: return _i(a[2], a[1], LD[m], a[0], 0x03)
    if m in ST: return _s(a[2], a[0], a[1], ST[m], 0x23)          # sw rs2, imm(rs1) -> (rs2, rs1, imm)
    if m in BR: return _b(a[2], a[1], a[0], BR[m])
    if m == "lui": return ((a[1] & 0xFFFFF) << 12) | (a[0] << 7) | 0x37
    if m == "auipc": return ((a[1] & 0xFFFFF) << 12) | (a[0] << 7) | 0x17
    if m == "jal": return _j(a[1], a[0])
    if m == "jalr": return _i(a[2], a[1], 0, a[0], 0x67)
    if m == "ecall": return 0x73
    if m == "fence": return 0x0FF0000F
    raise ValueError(m)


# ------------------------------------------------------------------ golden model
def sx(v, bits): v &= (1 << bits) - 1; return v - (1 << bits) if v >> (bits - 1) else v


def iss(words, max_steps=200000):
    mem = bytearray(16384)
    for i, w in enumerate(words): mem[i * 4:i * 4 + 4] = (w & M).to_bytes(4, "little")
    x = [0] * 32
    pc, steps = 0, 0
    def rd32(a): return int.from_bytes(mem[a & 0x3FFC:(a & 0x3FFC) + 4], "little")
    illegal = False
    while steps < max_steps:
        ins = rd32(pc)
        op, rd, f3, rs1, rs2, f7 = ins & 0x7F, (ins >> 7) & 31, (ins >> 12) & 7, (ins >> 15) & 31, (ins >> 20) & 31, ins >> 25
        a, b = x[rs1], x[rs2]
        imm_i = sx(ins >> 20, 12)
        imm_s = sx(((ins >> 25) << 5) | ((ins >> 7) & 31), 12)
        imm_b = sx((((ins >> 31) & 1) << 12) | (((ins >> 7) & 1) << 11) | (((ins >> 25) & 0x3F) << 5) | (((ins >> 8) & 0xF) << 1), 13)
        imm_j = sx((((ins >> 31) & 1) << 20) | (((ins >> 12) & 0xFF) << 12) | (((ins >> 20) & 1) << 11) | (((ins >> 21) & 0x3FF) << 1), 21)
        npc, wv, we = (pc + 4) & M, 0, False
        steps += 1
        if op == 0x73: break
        if op == 0x37: wv, we = ins & 0xFFFFF000, True
        elif op == 0x17: wv, we = (pc + (ins & 0xFFFFF000)) & M, True
        elif op == 0x6F: wv, we, npc = (pc + 4) & M, True, (pc + imm_j) & M
        elif op == 0x67: wv, we, npc = (pc + 4) & M, True, (a + imm_i) & M & ~1
        elif op == 0x63:
            sa, sb = sx(a, 32), sx(b, 32)
            t = {0: a == b, 1: a != b, 4: sa < sb, 5: sa >= sb, 6: a < b, 7: a >= b}.get(f3, False)
            if t: npc = (pc + imm_b) & M
        elif op == 0x03:
            ad = (a + imm_i) & M; w = rd32(ad) >> (8 * (ad & 3))
            if f3 not in (0, 1, 2, 4, 5): illegal = True; break
            wv, we = {0: sx(w, 8) & M, 1: sx(w, 16) & M, 2: rd32(ad), 4: w & 0xFF, 5: w & 0xFFFF}[f3], True
        elif op == 0x23:
            ad = (a + imm_s) & M; n = {0: 1, 1: 2, 2: 4}[f3]
            base = (ad & 0x3FFC) + (ad & 3)
            for k in range(n):
                if (ad & 3) + k < 4: mem[base + k] = (b >> (8 * k)) & 0xFF
        elif op in (0x13, 0x33):
            imm = op == 0x13
            s2 = (imm_i & M) if imm else b
            sh = s2 & 31
            alt = (f7 >> 5) & 1
            if f3 == 0: wv = (a - s2) if (not imm and alt) else (a + s2)
            elif f3 == 1: wv = a << sh
            elif f3 == 2: wv = int(sx(a, 32) < sx(s2, 32))
            elif f3 == 3: wv = int(a < s2)
            elif f3 == 4: wv = a ^ s2
            elif f3 == 5: wv = (sx(a, 32) >> sh) if alt else (a >> sh)
            elif f3 == 6: wv = a | s2
            else: wv = a & s2
            wv, we = wv & M, True
        if we and rd: x[rd] = wv & M
        pc = npc
    sig = [rd32(0x1000 + 4 * i) for i in range(64)]
    return x, sig, steps


# ------------------------------------------------------------------ test programs
def li(rd, v):
    v &= M
    hi, lo = (v + 0x800) >> 12, sx(v, 12)
    return [("lui", rd, hi & 0xFFFFF), ("addi", rd, rd, lo)]


def directed():
    t = {}
    vals = [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 0x1234ABCD, 31, 0xFFFF8000]
    for m in R:
        p = []
        for i, (u, v) in enumerate([(u, v) for u in vals for v in vals][:24]):
            p += li(1, u) + li(2, v) + [(m, 3, 1, 2), ("sw", 3, 0, 0x1000 + 4 * (i % 64))]
        t["op-" + m] = p + [("ecall",)]
    for m in I:
        p = []
        for i, (u, imm) in enumerate([(u, imm) for u in vals for imm in (0, 1, -1, 2047, -2048, 0x555)][:30]):
            p += li(1, u) + [(m, 3, 1, imm), ("sw", 3, 0, 0x1000 + 4 * (i % 64))]
        t["imm-" + m] = p + [("ecall",)]
    for m in SH:
        p = []
        for i, (u, s) in enumerate([(u, s) for u in vals for s in (0, 1, 7, 16, 31)][:30]):
            p += li(1, u) + [(m, 3, 1, s), ("sw", 3, 0, 0x1000 + 4 * (i % 64))]
        t["shift-" + m] = p + [("ecall",)]
    p = li(1, 0x8BADF00D) + [("sw", 1, 0, 0x1100)]
    for k, m in enumerate(LD):
        for o in (0, 1, 2, 3) if m in ("lb", "lbu") else (0, 2) if m in ("lh", "lhu") else (0,):
            p += [(m, 5, 0, 0x1100 + o), ("sw", 5, 0, 0x1000 + 4 * ((k * 4 + o) % 64))]
    t["load-all"] = p + [("ecall",)]
    p = li(1, 0xCAFEBABE)
    for o in range(4): p += [("sb", 1, 0, 0x1000 + o + 4 * o)]
    p += [("sh", 1, 0, 0x1020), ("sh", 1, 0, 0x1026), ("sw", 1, 0, 0x1030)]
    t["store-all"] = p + [("ecall",)]
    for m in BR:
        p = []
        for i, (u, v) in enumerate([(u, v) for u in vals[:6] for v in vals[:6]]):
            p += li(1, u) + li(2, v) + [("addi", 3, 0, 0), (m, 1, 2, 8), ("addi", 3, 0, 1), ("sw", 3, 0, 0x1000 + 4 * (i % 64))]
        t["branch-" + m] = p + [("ecall",)]
    t["jump-link"] = [("jal", 1, 12), ("addi", 5, 0, 99), ("ecall",), ("auipc", 6, 1), ("lui", 7, 0xABCDE),
                      ("sw", 1, 0, 0x1000), ("sw", 6, 0, 0x1004), ("sw", 7, 0, 0x1008), ("jalr", 8, 1, 0)]
    # the "sum 1..9" program from the reference repo's README, rewritten for this core
    t["sum-1-to-9"] = [("addi", 14, 0, 0), ("addi", 12, 0, 10), ("addi", 13, 0, 1), ("add", 14, 13, 14), ("addi", 13, 13, 1),
                       ("blt", 13, 12, -8), ("addi", 30, 14, -44), ("sw", 14, 0, 0x1000), ("ecall",)]
    return t


def based(prog):
    """Loads/stores are written as absolute addresses (rs1 = x0, imm >= 0x1000) for
    readability; a 12-bit offset cannot reach 0x1000, so rewrite them to use x31 as
    the base of the data area (x31 = 0x1000, never touched by the tests)."""
    out = li(31, 0x1000)
    for ins in prog:
        if ins[0] in LD or ins[0] in ST:
            if ins[2] == 0 and ins[3] >= 0x1000:
                ins = (ins[0], ins[1], 31, ins[3] - 0x1000)
            assert -2048 <= ins[3] < 2048, ins
        out.append(ins)
    return out


def random_prog(seed, n=60):
    rng = random.Random(seed)
    p = []
    for r_ in range(1, 8): p += li(r_, rng.getrandbits(32))
    for _ in range(n):
        k = rng.random()
        rd, r1, r2 = rng.randint(1, 15), rng.randint(0, 15), rng.randint(0, 15)
        if k < 0.35: p.append((rng.choice(list(R)), rd, r1, r2))
        elif k < 0.55: p.append((rng.choice(list(I)), rd, r1, rng.randint(-2048, 2047)))
        elif k < 0.65: p.append((rng.choice(list(SH)), rd, r1, rng.randint(0, 31)))
        elif k < 0.72: p.append(("lui", rd, rng.getrandbits(20)))
        elif k < 0.80: p.append((rng.choice(list(ST)), r2, 0, 0x1000 + 4 * rng.randint(0, 60) + (rng.randint(0, 3) if rng.random() < .3 else 0)))
        elif k < 0.88: p.append((rng.choice(list(LD)), rd, 0, 0x1000 + 4 * rng.randint(0, 60) + (rng.choice([0, 1, 2, 3]))))
        else: p.append((rng.choice(list(BR)), r1, r2, 8)); p.append(("addi", rd, rd, 1))
    # fix up misaligned halfword/word accesses to aligned ones (the core does not trap misalignment)
    fixed = []
    for ins in p:
        if ins[0] in ("lh", "lhu", "sh"): ins = (ins[0], ins[1], ins[2], ins[3] & ~1)
        if ins[0] in ("lw", "sw"): ins = (ins[0], ins[1], ins[2], ins[3] & ~3)
        fixed.append(ins)
    fixed += [("sw", r_, 0, 0x1080 + 4 * r_) for r_ in range(1, 16)] + [("ecall",)]
    return fixed


# ------------------------------------------------------------------ simulators
def build_sim(kind, work, rtl=None):
    rtl, tb = rtl or os.path.join(CORE, "rtl", "c1_rv32i.v"), os.path.join(CORE, "tb", "tb.v")
    os.makedirs(work, exist_ok=True)
    t0 = time.time()
    if kind == "iverilog":
        subprocess.run(["iverilog", "-g2012", "-o", os.path.join(work, "sim.vvp"), rtl, tb], check=True)
        cmd = ["vvp", "-n", os.path.join(work, "sim.vvp")]
    else:
        subprocess.run(["verilator", "--binary", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--top-module", "tb", "-j", "0",
                        "--Mdir", os.path.join(work, "obj"), rtl, tb], check=True, capture_output=True)
        cmd = [os.path.join(work, "obj", "Vtb")]
    return cmd, time.time() - t0


def run_one(cmd, words, work):
    with open(os.path.join(work, "program.hex"), "w") as f:
        f.write("\n".join("%08x" % (w & M) for w in words) + "\n")
    subprocess.run(cmd + ["+prog=program.hex"], cwd=work, check=True, capture_output=True, timeout=120)
    lines = open(os.path.join(work, "result.txt")).read().split("\n")
    cyc = int(lines[0].split()[1]); halted = lines[0].split()[3] == "1"
    regs = [int(l.split()[1], 16) for l in lines[1:33]]
    sig = [int(l.split()[1], 16) for l in lines[33:97]]
    return regs, sig, cyc, halted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--sim", choices=["iverilog", "verilator"], default="iverilog")
    ap.add_argument("--random", type=int, default=100)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default="results")
    ap.add_argument("--rtl", help="core source to test (default: our core); used for the mutation check")
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    work = os.path.join(a.out, "work-" + a.sim)
    shutil.rmtree(work, ignore_errors=True)
    cmd, build_s = build_sim(a.sim, work, a.rtl)
    tests = directed()
    for k in range(a.random):
        tests["random-%04d" % k] = random_prog(a.seed + k)
    results, t0 = [], time.time()
    for name, prog in tests.items():
        words = [enc(i) for i in based(prog)]
        gx, gs, gsteps = iss(words)
        hx, hs, cyc, halted = run_one(cmd, words, work)
        ok = halted and gx == hx and gs == hs
        diff = [r for r in range(32) if gx[r] != hx[r]][:5]
        if name == "sum-1-to-9":
            ok = ok and gx[14] == 45 and hx[14] == 45 and gs[0] == 45
        results.append({"test": name, "pass": ok, "instructions": len(words), "cycles": cyc, "iss_steps": gsteps, "reg_diff": diff})
    # a C program built with GCC (rv32i, no C library): sort, checksum, Fibonacci, CRC-32
    hexf = os.path.join(CORE, "sw", "selftest.hex")
    if os.path.exists(hexf):
        import zlib
        words = [int(l, 16) for l in open(hexf).read().split()]
        v = sorted([9, -3, 44, 7, 0, 18, -21, 5, 13, 2, 99, -1, 6, 31, 8, 4]); sm = 0
        for e in v: sm = (sm * 31 + (e & M)) & M
        fa, fb = 0, 1
        for _ in range(30): fa, fb = fb, (fa + fb) & M
        crc = zlib.crc32(b"CreatorOne c1-rv32i")
        exp = [sm ^ fa ^ crc, sm, fa, crc] + [e & M for e in v]
        gx, gs, gsteps = iss(words)
        hx, hs, cyc, halted = run_one(cmd, words, work)
        ok = halted and gx == hx and gs == hs and hs[:20] == exp
        results.append({"test": "c-selftest-gcc", "pass": ok, "instructions": len(words), "cycles": cyc, "iss_steps": gsteps,
                        "reg_diff": [r for r in range(32) if gx[r] != hx[r]][:5], "crc32": "%08x" % hs[3], "fib30": hs[2]})
    sim_s = time.time() - t0
    passed = sum(r["pass"] for r in results)
    summary = {"simulator": a.sim, "tests": len(results), "passed": passed, "directed": len(tests) - a.random, "random": a.random,
               "build_s": round(build_s, 2), "run_s": round(sim_s, 2), "cycles_total": sum(r["cycles"] for r in results),
               "failed": [r for r in results if not r["pass"]][:10]}
    summary["rtl"] = os.path.basename(a.rtl or "c1_rv32i.v")
    json.dump({"summary": summary, "results": results}, open(os.path.join(a.out, "c1-rv32i-%s%s.json" % (a.sim, "-mutant" if a.rtl else "")), "w"), indent=1)
    print(json.dumps(summary))
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
