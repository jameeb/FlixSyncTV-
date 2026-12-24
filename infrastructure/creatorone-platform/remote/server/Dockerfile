# RustDesk Server OSS (hbbs = ID/rendezvous, hbbr = relay), built from source at a pinned
# commit (AGPL-3.0, unmodified). The source stays public upstream; CreatorOne runs it as a
# separate program and changes nothing in it.
FROM rust:1-bookworm AS build
ARG RUSTDESK_SERVER_COMMIT=691a45e851f68fd7144d5936990a7f7eab9278b4
RUN git init /src && cd /src && git remote add origin https://github.com/rustdesk/rustdesk-server.git \
    && git fetch --depth 1 origin ${RUSTDESK_SERVER_COMMIT} && git checkout FETCH_HEAD \
    && git submodule update --init --depth 50 \
    && cargo build --release --locked

FROM ubuntu:24.04
COPY --from=build /src/target/release/hbbs /src/target/release/hbbr /src/target/release/rustdesk-utils /usr/local/bin/
RUN (userdel -r ubuntu 2>/dev/null || true) && useradd -u 1000 -m rd && mkdir -p /data && chown rd /data
USER 1000
WORKDIR /data
VOLUME /data
