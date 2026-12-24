# CreatorOne RISC-V lab: open simulation and synthesis tools, CPU only.
# Verilator 5.020 (LGPL-3/Artistic-2), Icarus Verilog 12 (GPL-2), Yosys 0.33 (ISC),
# nextpnr-ice40 and IceStorm (ISC), GCC for RISC-V 13 (GPL-3 with runtime exception).
# The tools are run as separate programs; none is linked into CreatorOne code.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        verilator iverilog yosys nextpnr-ice40 fpga-icestorm gcc-riscv64-unknown-elf binutils-riscv64-unknown-elf \
        build-essential git make python3 python3-venv python3-pip libelf-dev zlib1g-dev srecord ca-certificates \
    && rm -rf /var/lib/apt/lists/*
# Python tools that Ibex's build uses (fusesoc and edalize, pinned to the versions Ibex asks for)
RUN python3 -m venv /opt/fusesoc && /opt/fusesoc/bin/pip install --no-cache-dir \
        fusesoc==2.4.3 edalize==0.6.8 pyyaml mako hjson packaging junit-xml
ENV PATH=/opt/fusesoc/bin:$PATH
# Ubuntu images ship a user "ubuntu" with uid 1000; replace it with the lab user
RUN (userdel -r ubuntu 2>/dev/null || true) && useradd -u 1000 -m lab && mkdir -p /work && chown lab /work
COPY worker.py /opt/c1/worker.py
USER 1000
VOLUME /work
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8090/healthz',timeout=4)"
CMD ["python3", "/opt/c1/worker.py"]
