# CreatorOne Git: the official Gitea release binary (checksum verified) plus
# git, git-lfs and python3 for the CreatorOne push-policy hook. No GPU, no CUDA.
FROM debian:bookworm-slim
ARG GITEA_VERSION=28.5.0
ARG TARGETARCH=amd64
RUN apt-get update && apt-get install -y --no-install-recommends git git-lfs python3 ca-certificates curl openssh-client \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL -o /usr/local/bin/gitea "https://dl.gitea.com/gitea/${GITEA_VERSION}/gitea-${GITEA_VERSION}-linux-${TARGETARCH}" \
    && curl -fsSL -o /tmp/gitea.sha256 "https://dl.gitea.com/gitea/${GITEA_VERSION}/gitea-${GITEA_VERSION}-linux-${TARGETARCH}.sha256" \
    && echo "$(cut -d' ' -f1 /tmp/gitea.sha256)  /usr/local/bin/gitea" | sha256sum -c - \
    && chmod 755 /usr/local/bin/gitea && rm /tmp/gitea.sha256 \
    && useradd -u 1000 -m -d /home/git -s /bin/bash git && mkdir -p /data && chown git /data
COPY --chown=git hooks/ /opt/c1/hooks/
COPY --chown=git app.ini.tmpl entrypoint.py /opt/c1/
USER git
ENV HOME=/home/git
VOLUME /data
EXPOSE 3000 2222
HEALTHCHECK --interval=20s --timeout=5s --start-period=30s CMD curl -fsS http://127.0.0.1:3000/api/healthz || exit 1
ENTRYPOINT ["python3", "/opt/c1/entrypoint.py"]
