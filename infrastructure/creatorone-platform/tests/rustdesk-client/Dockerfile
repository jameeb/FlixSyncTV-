# Test-only RustDesk client (official 1.5.5 release, AGPL-3.0) with a virtual screen, used by
# the platform test to make real remote sessions. Not part of the platform.
FROM ubuntu:24.04
ARG RUSTDESK_VERSION=1.5.5
ARG RUSTDESK_SHA256=351ad84e10042e061170287ef5332c9fd8d2c8a41596441ea1fefbc452f4f26f
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSL -o /tmp/rustdesk.deb https://github.com/rustdesk/rustdesk/releases/download/${RUSTDESK_VERSION}/rustdesk-${RUSTDESK_VERSION}-x86_64.deb \
    && if [ -n "$RUSTDESK_SHA256" ]; then echo "$RUSTDESK_SHA256  /tmp/rustdesk.deb" | sha256sum -c -; fi \
    && apt-get install -y --no-install-recommends /tmp/rustdesk.deb libegl1 libgl1 libgles2 libgl1-mesa-dri libayatana-appindicator3-1 \
        xvfb x11-utils imagemagick procps python3 dbus-x11 \
    && rm -rf /var/lib/apt/lists/* /tmp/rustdesk.deb
COPY start.sh /start.sh
CMD ["/start.sh"]
