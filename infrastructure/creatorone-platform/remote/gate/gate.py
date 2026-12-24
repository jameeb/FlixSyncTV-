"""CreatorOne remote-access gate: the only way into the RustDesk relay.

RustDesk Server OSS (hbbs + hbbr) has no device approval, no per-device revoke
and no session log; those are paid Pro features. This small gate adds them
without changing RustDesk itself:

- hbbs runs with ALWAYS_USE_RELAY=Y, so every remote session goes through the relay.
- Clients are given this gate as their relay; hbbr itself is not reachable from outside.
- A connection is let through only if it comes from the address of a device that an
  administrator has authorized in the CreatorOne dashboard. Devices register their
  ID with hbbs; the gate maps authorized IDs to their current address from hbbs's
  database (read only).
- When a device's authorization is removed, its open sessions are closed at once.
- Every session (allowed or refused) is written to a hash-chained log.

Python standard library only. Environment:
  C1_GATE_LISTEN   0.0.0.0:21117      where clients connect
  C1_GATE_UPSTREAM hbbr:21117         the real relay
  C1_GATE_POLICY   /policy/authorized.json   written by the dashboard
  C1_GATE_HBBS_DB  /hbbs/db_v2.sqlite3       hbbs's device table (read only)
  C1_GATE_LOG      /logs/sessions.jsonl
  C1_GATE_STATUS   0.0.0.0:21120      status API for the dashboard (private network)
  C1_GATE_TOKEN_FILE /run/secrets/remote_gate_token
"""
import asyncio
import hashlib
import hmac
import ipaddress
import json
import os
import sqlite3
import time

ENV = os.environ.get
LISTEN = ENV("C1_GATE_LISTEN", "0.0.0.0:21117")
UPSTREAM = ENV("C1_GATE_UPSTREAM", "hbbr:21117")
POLICY = ENV("C1_GATE_POLICY", "/policy/authorized.json")
HBBS_DB = ENV("C1_GATE_HBBS_DB", "/hbbs/db_v2.sqlite3")
LOG = ENV("C1_GATE_LOG", "/logs/sessions.jsonl")
STATUS = ENV("C1_GATE_STATUS", "0.0.0.0:21120")
TOKEN_FILE = ENV("C1_GATE_TOKEN_FILE", "/run/secrets/remote_gate_token")
HBBS = ENV("C1_GATE_HBBS", "hbbs:21116")


def reachable(hostport):
    import socket
    h, p = hostport.rsplit(":", 1)
    try:
        socket.create_connection((h, int(p)), 2).close()
        return True
    except OSError:
        return False

STATE = {"allowed": {}, "devices": {}, "policy_mtime": None, "refused": 0, "allowed_total": 0, "started": time.time()}
ACTIVE = {}          # conn id -> {"ip", "device", "since", "up", "down", "writer"}
SEQ = [0]
LAST_HASH = ["0" * 64]


def norm(ip):
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
        if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
            a = a.ipv4_mapped
        return str(a)
    except ValueError:
        return ip


def log(event, **kw):
    rec = {"time": round(time.time(), 3), "event": event, **kw, "prev": LAST_HASH[0]}
    line = json.dumps(rec, sort_keys=True)
    LAST_HASH[0] = hashlib.sha256(line.encode()).hexdigest()
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def load_chain():
    if os.path.exists(LOG):
        for line in open(LOG):
            if line.strip():
                LAST_HASH[0] = hashlib.sha256(line.rstrip("\n").encode()).hexdigest()


def registered():
    """ID -> address and first-seen time, from hbbs's own table (read only)."""
    out = {}
    if not os.path.exists(HBBS_DB):
        return out
    # hbbs keeps its table in WAL mode on a volume this gate may only read, so take a
    # consistent copy of the three files and read the copy
    tmp = "/tmp/hbbs-copy"
    os.makedirs(tmp, exist_ok=True)
    for ext in ("", "-wal", "-shm"):
        src = HBBS_DB + ext
        dst = os.path.join(tmp, "db.sqlite3" + ext)
        if os.path.exists(src):
            with open(src, "rb") as a, open(dst, "wb") as b:
                b.write(a.read())
        elif os.path.exists(dst):
            os.remove(dst)
    try:
        con = sqlite3.connect(os.path.join(tmp, "db.sqlite3"), timeout=2)
        for pid, info, created in con.execute("select id, info, created_at from peer"):
            try:
                ip = norm(json.loads(info or "{}").get("ip", ""))
            except Exception:
                ip = ""
            out[pid] = {"ip": ip, "registered": created}
        con.close()
    except sqlite3.Error:
        pass
    return out


def refresh():
    """Recompute which addresses may use the relay; close sessions that lost authorization."""
    try:
        pol = json.load(open(POLICY)) if os.path.exists(POLICY) else {"devices": {}}
    except Exception:
        pol = {"devices": {}}
    regs = registered()
    allowed = {}
    for did, d in (pol.get("devices") or {}).items():
        if d.get("authorized") and did in regs and regs[did]["ip"]:
            allowed[regs[did]["ip"]] = did
    revoked = set(STATE["allowed"]) - set(allowed)
    STATE.update(allowed=allowed, devices=regs, policy=pol)
    for cid, c in list(ACTIVE.items()):
        if c["ip"] in revoked or c["ip"] not in allowed:
            log("closed-revoked", conn=cid, ip=c["ip"], device=c["device"])
            c["writer"].close()
            if c.get("peer"):
                c["peer"].close()


async def pipe(reader, writer, conn, key):
    try:
        while True:
            b = await reader.read(65536)
            if not b:
                break
            conn[key] += len(b)
            writer.write(b)
            await writer.drain()
    except Exception:
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def handle(reader, writer):
    ip = norm(writer.get_extra_info("peername")[0])
    SEQ[0] += 1
    cid = SEQ[0]
    device = STATE["allowed"].get(ip)
    if not device:
        STATE["refused"] += 1
        log("refused", conn=cid, ip=ip, reason="not an authorized CreatorOne device")
        writer.close()
        return
    host, port = UPSTREAM.rsplit(":", 1)
    try:
        ur, uw = await asyncio.wait_for(asyncio.open_connection(host, int(port)), 10)
    except Exception as e:
        log("relay-unreachable", conn=cid, ip=ip, device=device, error=str(e)[:100])
        writer.close()
        return
    conn = {"ip": ip, "device": device, "since": time.time(), "up": 0, "down": 0, "writer": writer, "peer": uw}
    ACTIVE[cid] = conn
    STATE["allowed_total"] += 1
    log("opened", conn=cid, ip=ip, device=device)
    await asyncio.gather(pipe(reader, uw, conn, "up"), pipe(ur, writer, conn, "down"))
    ACTIVE.pop(cid, None)
    log("closed", conn=cid, ip=ip, device=device, seconds=round(time.time() - conn["since"], 1), bytes_up=conn["up"], bytes_down=conn["down"])


def status():
    return {"ok": True, "uptime_s": round(time.time() - STATE["started"]), "relay_ok": reachable(UPSTREAM), "id_server_ok": reachable(HBBS), "refused": STATE["refused"], "allowed_total": STATE["allowed_total"],
            "authorized_addresses": len(STATE["allowed"]),
            "registered": [{"id": k, "ip": v["ip"], "registered": v["registered"], "authorized": k in STATE["allowed"].values()}
                           for k, v in sorted(STATE["devices"].items())],
            "active": [{"conn": k, "device": c["device"], "ip": c["ip"], "seconds": round(time.time() - c["since"]), "bytes_up": c["up"],
                        "bytes_down": c["down"]} for k, c in ACTIVE.items()],
            "log_tail": [json.loads(l) for l in open(LOG).read().splitlines()[-40:]] if os.path.exists(LOG) else []}


async def status_server(reader, writer):
    """Tiny HTTP status API: GET /status, POST /reload. Token required."""
    try:
        head = (await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)).decode("latin-1")
        tok = open(TOKEN_FILE).read().strip() if os.path.exists(TOKEN_FILE) else ""
        got = next((l.split(":", 1)[1].strip() for l in head.split("\r\n") if l.lower().startswith("x-c1-gate-token:")), "")
        line = head.split("\r\n")[0].split()
        if not tok or not hmac.compare_digest(got, tok):
            code, body = 401, {"error": "token needed"}
        elif line[:2] == ["GET", "/status"]:
            code, body = 200, status()
        elif line[:2] == ["POST", "/reload"]:
            refresh()
            code, body = 200, {"ok": True, "authorized_addresses": len(STATE["allowed"])}
        elif line[:2] == ["GET", "/healthz"]:
            code, body = 200, {"ok": True}
        else:
            code, body = 404, {"error": "not found"}
    except Exception:
        code, body = 400, {"error": "bad request"}
    b = json.dumps(body).encode()
    writer.write(b"HTTP/1.1 %d X\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % (code, len(b)) + b)
    try:
        await writer.drain()
    finally:
        writer.close()


async def refresher():
    while True:
        refresh()
        await asyncio.sleep(3)


async def main():
    load_chain()
    refresh()
    h, p = LISTEN.rsplit(":", 1)
    sh, sp = STATUS.rsplit(":", 1)
    s1 = await asyncio.start_server(handle, h, int(p))
    s2 = await asyncio.start_server(status_server, sh, int(sp))
    log("gate-started", listen=LISTEN, upstream=UPSTREAM)
    print("CreatorOne remote-access gate on", LISTEN, "->", UPSTREAM, flush=True)
    asyncio.get_running_loop().create_task(refresher())
    async with s1, s2:
        await asyncio.gather(s1.serve_forever(), s2.serve_forever())


if __name__ == "__main__":
    asyncio.run(main())
