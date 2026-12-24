# CreatorOne microVM manager: our own code (Python standard library) around the official
# Firecracker and jailer release binaries (Apache-2.0), pinned and hash-checked.
FROM ubuntu:24.04
ARG FC_VERSION=v1.19.0
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends python3 iproute2 e2fsprogs squashfs-tools \
      openssh-client curl ca-certificates procps iptables && rm -rf /var/lib/apt/lists/*
RUN set -e; cd /tmp; a=x86_64; \
    curl -fsSLO https://github.com/firecracker-microvm/firecracker/releases/download/${FC_VERSION}/firecracker-${FC_VERSION}-$a.tgz; \
    curl -fsSLO https://github.com/firecracker-microvm/firecracker/releases/download/${FC_VERSION}/firecracker-${FC_VERSION}-$a.tgz.sha256.txt; \
    sha256sum -c firecracker-${FC_VERSION}-$a.tgz.sha256.txt; \
    tar xzf firecracker-${FC_VERSION}-$a.tgz; \
    install -m 755 release-${FC_VERSION}-$a/firecracker-${FC_VERSION}-$a /usr/local/bin/firecracker; \
    install -m 755 release-${FC_VERSION}-$a/jailer-${FC_VERSION}-$a /usr/local/bin/jailer; \
    rm -rf /tmp/*; firecracker --version | head -1
COPY manager.py /opt/c1/manager.py
EXPOSE 8096
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8096/healthz',timeout=4)"
CMD ["python3", "/opt/c1/manager.py"]
