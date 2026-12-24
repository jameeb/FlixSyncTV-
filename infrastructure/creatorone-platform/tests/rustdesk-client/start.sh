#!/bin/bash
# Test client: a virtual screen plus the RustDesk service process (root, as on a real server).
# RD_HOST = ID server, RD_RELAY = relay (the CreatorOne gate), RD_KEY = server public key (empty = none).
mkdir -p /root/.config/rustdesk
{
  echo "rendezvous_server = '${RD_HOST}:21116'"
  echo "nat_type = 1"
  echo "serial = 0"
  echo
  echo "[options]"
  echo "custom-rendezvous-server = '${RD_HOST}'"
  echo "relay-server = '${RD_RELAY}'"
  [ -n "$RD_KEY" ] && echo "key = '${RD_KEY}'"
  echo "direct-server = 'N'"
} > /root/.config/rustdesk/RustDesk2.toml
Xvfb :0 -screen 0 1280x800x24 >/tmp/xvfb.log 2>&1 &
sleep 1
export DISPLAY=:0
rustdesk --server > /tmp/rd-server.log 2>&1 &
sleep infinity
