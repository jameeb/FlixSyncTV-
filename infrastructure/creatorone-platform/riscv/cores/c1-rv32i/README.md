# c1-rv32i

CreatorOne's own RISC-V CPU core, written from the RISC-V unprivileged spec
(RV32I base set). Single cycle, plain Verilog, for teaching and quick
simulation on a CPU-only PC. Simulation only: it has not been run on an FPGA or
any physical chip.

- `rtl/c1_rv32i.v`: the core (all RV32I instructions; FENCE does nothing;
  ECALL/EBREAK stop the core).
- `tb/tb.v`: test bench for Icarus Verilog and Verilator.
- `tools/rv32i.py`: instruction encoder, a reference model written from the
  spec, directed tests for every instruction, seeded random programs, and a
  runner that compares the core with the reference model register by register.
- `sw/`: a C self-test built with GCC (sort, checksum, Fibonacci, CRC-32).
- `tests-mutants/`: copies of the core with one planted bug each, used to prove
  the tests catch bugs.

    make -C sw
    python3 tools/rv32i.py run --sim verilator --random 1000 --out results
    python3 tools/rv32i.py run --sim iverilog  --random 1000 --out results

Not an AI accelerator: there are no vector or matrix units.
