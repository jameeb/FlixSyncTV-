# Remote access (RustDesk + CreatorOne gate)

Self-hosted remote desktop for authorized CreatorOne machines, without TeamViewer or AnyDesk.

## Parts
| Part | What it is | Licence |
| --- | --- | --- |
| `remote-hbbs` | RustDesk ID / rendezvous server, built from source (rustdesk-server commit 691a45e, v1.1.17), unmodified | AGPL-3.0 |
| `remote-hbbr` | RustDesk relay, same build; started with `-k _` so it checks the server key (its default is no check) | AGPL-3.0 |
| `remote-gate` | Our own gate in front of the relay: device approval, instant revoke, hash-chained session log | ours |
| Clients | Official RustDesk 1.5.5 clients on each machine, pointed at this server with its public key | AGPL-3.0 |

AGPL-3.0 for this use: CreatorOne runs the programs unchanged and internally, so nothing extra is owed.
If the server code is ever changed and offered to people over a network, its source must be offered to them.
The server's 587 Rust dependencies are all permissive (MIT, Apache-2.0, BSD, ISC, Unicode, CDLA-Permissive, Zlib).

## How a session is allowed
1. A device is set up with the server address and the server's public key (shown in the Remote Access tab).
   Without the key, the server refuses its connections ("invalid key"). Registering an ID alone gives it nothing.
2. hbbs runs with `ALWAYS_USE_RELAY=Y`: no direct or hole-punched connections, every session goes through the relay.
3. Clients are given the gate as their relay; the real relay is not reachable from outside.
4. The gate lets a connection through only from the address of a device an owner approved in the dashboard.
   Revoking a device closes its open sessions at once (measured: 0.54 s) and refuses new ones.
5. Every allowed, refused, revoked and closed session is written to a hash-chained log.
6. Ports are published only on `C1_REMOTE_BIND` (default 127.0.0.1). Set it to the spare PC's LAN or VPN address.
   Do not publish them to the internet. Devices need stable addresses (a LAN or a VPN), because the gate tells devices apart by address.
7. On each target machine: a permanent password for unattended access is set by an administrator only, and WebRTC stays off.

## OSS versus Pro (rustdesk.com/pricing, Dec 24, 2026)
The free server gives ID/rendezvous, relay and online status. Pro (from $11.88/month, 1 user, 20 devices) adds web console,
user accounts, address book, access control, audit log, managed devices, strategies, 2FA and distributed relays; Basic
($23.88/month, 10 users, 100 devices) adds OIDC, LDAP and the custom client generator. CreatorOne covers approval, revoke,
session log, dashboard and sign-in (Gitea accounts) with its own code; it does not have address books, central client settings or a client generator.

## Measured (sandbox, Dec 24)
Real RustDesk 1.5.5 clients in containers, our server build, our gate:
- unapproved devices refused at the gate; after approval the session shows the target's screen, encrypted;
- a device nobody approved and a device without the key are refused;
- revoke closes the open session in 0.54 s;
- hbbs, hbbr or the gate killed hard: sessions work again within 10-20 s (checked every 10 s);
- memory: hbbs 2.5 MB, hbbr 1 MB, gate 13 MB; a Linux client about 125-350 MB.
Screenshots: `results/1-unauthorized-refused.png`, `results/2-authorized-session.png`.
